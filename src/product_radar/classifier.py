"""Conservative, explainable product relevance classification for Google Trends RSS.

This is a candidate triage tool, not proof of demand or permission to resell.
"""
import argparse
import json
import re
import sqlite3
from pathlib import Path

from .trends import connection, utc_now

VERSION = "rules-v1"
PRODUCT_TERMS = {
    "organizer": "home", "dividers": "home", "storage": "home",
    "cup": "drinkware", "mug": "drinkware", "tumbler": "drinkware",
    "bottle": "drinkware", "thermos": "drinkware",
    "lamp": "home", "desk": "home", "chair": "home",
    "headphones": "electronics", "earbuds": "electronics",
    "charger": "electronics", "cable": "electronics", "stand": "accessories",
    "case": "accessories", "holder": "accessories", "hook": "accessories",
    "backpack": "travel", "luggage": "travel", "suitcase": "travel",
    "brush": "personal-care", "vacuum": "home",
    "toy": "toys", "plush": "toys", "figurine": "collectibles",
    "sneakers": "fashion", "shoes": "fashion", "jacket": "fashion",
    "helmet": "motorcycle", "gloves": "accessories",
}
INTENT_TERMS = {"buy", "shop", "price", "review", "release", "preorder", "where to buy"}
NEWS_TERMS = {"score", "scores", "highlights", "election", "weather",
              "earthquake", "arrested", "died", "obituary", "injury",
              "game", "match", "vs", "versus"}
LICENSED_TERMS = {"star wars", "disney", "marvel", "pokemon", "nintendo", "lego"}
# This intentionally favors precision over recall; false negatives remain available for review.


def tokenize(term):
    return set(re.findall(r"[a-z0-9]+", term.casefold()))


def classify(term):
    """Return a decision with reason and matched evidence (never a sales claim)."""
    cleaned = " ".join(term.casefold().split())
    tokens = tokenize(cleaned)
    product_hits = sorted(tokens.intersection(PRODUCT_TERMS))
    news_hits = sorted(tokens.intersection(NEWS_TERMS))
    license_hits = sorted(x for x in LICENSED_TERMS if x in cleaned)
    intent_hits = sorted(x for x in INTENT_TERMS if x in cleaned)

    if news_hits and not product_hits:
        label, category, reason = "non_product", None, "event/news search without an identifiable product"
    elif news_hits and product_hits:
        label, category, reason = "uncertain", None, "product term overlaps event/news context"
    elif license_hits and product_hits:
        label, category, reason = "possible_product", PRODUCT_TERMS[product_hits[0]], "product-related but possible licensing or trademark constraints"
    elif product_hits:
        label = "product" if len(product_hits) >= 2 or intent_hits else "possible_product"
        category = PRODUCT_TERMS[product_hits[0]]
        reason = "recognized product terminology" if not intent_hits else "product terminology plus shopping intent"
    else:
        label, category, reason = "uncertain", None, "not enough evidence to identify a physical product"
    # Confidence is a heuristic label-confidence indicator, NOT model probability.
    confidence = {"product": 0.80, "possible_product": 0.60, "non_product": 0.85, "uncertain": 0.20}[label]
    return {
        "label": label, "category": category, "confidence": confidence,
        "reason": reason, "evidence": {
            "product_tokens": product_hits, "news_tokens": news_hits,
            "licensed_terms": license_hits, "shopping_terms": intent_hits,
        },
        "classifier_version": VERSION,
    }


def setup(cx):
    cx.executescript("""
    CREATE TABLE IF NOT EXISTS rss_classifications(
        signal_id TEXT PRIMARY KEY REFERENCES trend_signals(signal_id),
        label TEXT NOT NULL, category TEXT, confidence REAL NOT NULL,
        reason TEXT NOT NULL, evidence_json TEXT NOT NULL,
        classifier_version TEXT NOT NULL, classified_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS classification_overrides(
        signal_id TEXT PRIMARY KEY REFERENCES trend_signals(signal_id),
        label TEXT NOT NULL, note TEXT NOT NULL, updated_at TEXT NOT NULL
    );
    """)


def classify_pending(cx, reclassify=False):
    """Classify RSS rows, retaining source rows, and optional human overrides."""
    setup(cx)
    query = """SELECT s.signal_id, s.term FROM trend_signals s
        LEFT JOIN rss_classifications c ON c.signal_id=s.signal_id
        WHERE s.source='google_trends_rss'"""
    if not reclassify:
        query += " AND (c.signal_id IS NULL OR c.classifier_version != ?)"
        records = cx.execute(query, (VERSION,)).fetchall()
    else:
        records = cx.execute(query).fetchall()
    count = 0
    for signal_id, term in records:
        result = classify(term)
        cx.execute("""INSERT INTO rss_classifications(
            signal_id,label,category,confidence,reason,evidence_json,
            classifier_version,classified_at) VALUES(?,?,?,?,?,?,?,?)
            ON CONFLICT(signal_id) DO UPDATE SET
            label=excluded.label,category=excluded.category,
            confidence=excluded.confidence,reason=excluded.reason,
            evidence_json=excluded.evidence_json,
            classifier_version=excluded.classifier_version,
            classified_at=excluded.classified_at""",
            (signal_id, result["label"], result["category"], result["confidence"],
             result["reason"], json.dumps(result["evidence"]), VERSION, utc_now()))
        count += 1
    cx.commit()
    return count


def override(cx, signal_id, label, note):
    if label not in {"product","possible_product","non_product","uncertain"}:
        raise ValueError("invalid classification")
    if not note.strip():
        raise ValueError("review note is required")
    setup(cx)
    exists = cx.execute("""SELECT 1 FROM trend_signals
        WHERE signal_id=? AND source='google_trends_rss'""", (signal_id,)).fetchone()
    if not exists:
        raise ValueError("unknown RSS signal ID")
    cx.execute("""INSERT INTO classification_overrides(signal_id,label,note,updated_at)
        VALUES(?,?,?,?) ON CONFLICT(signal_id) DO UPDATE SET
        label=excluded.label,note=excluded.note,updated_at=excluded.updated_at""",
        (signal_id,label,note,utc_now()))
    cx.commit()


def get_candidates(cx, labels=None, limit=50):
    setup(cx)
    if labels is None:
        labels = ["product", "possible_product"]
    allowed = {"product", "possible_product", "non_product", "uncertain"}
    if not set(labels).issubset(allowed) or not labels:
        raise ValueError("invalid labels")
    placeholders = ",".join("?" for _ in labels)
    query = f"""SELECT s.signal_id,s.term,s.observed_at,s.original_value,
        s.source_url,COALESCE(o.label,c.label),c.category,c.confidence,c.reason,
        o.note FROM trend_signals s
        JOIN rss_classifications c ON c.signal_id=s.signal_id
        LEFT JOIN classification_overrides o ON o.signal_id=s.signal_id
        WHERE COALESCE(o.label,c.label) IN ({placeholders})
        ORDER BY s.observed_at DESC,s.signal_id DESC LIMIT ?"""
    return [
        dict(signal_id=r[0],term=r[1],observed_at=r[2],approx_traffic=r[3],
             source_url=r[4],label=r[5],category=r[6],confidence=r[7],
             reason=r[8],review_note=r[9])
        for r in cx.execute(query, (*labels,limit))
    ]


def main():
    p = argparse.ArgumentParser(description="Classify Google Trends RSS search terms")
    sub = p.add_subparsers(dest="command",required=True)
    cmd = sub.add_parser("classify")
    cmd.add_argument("--all",action="store_true",help="recompute all RSS classifications")
    cmd = sub.add_parser("candidates")
    cmd.add_argument("--label",choices=["product","possible_product","non_product","uncertain","all"],default="all")
    cmd.add_argument("--limit",type=int,default=50)
    cmd = sub.add_parser("review")
    cmd.add_argument("signal_id")
    cmd.add_argument("--label",required=True,choices=["product","possible_product","non_product","uncertain"])
    cmd.add_argument("--note",required=True)
    args=p.parse_args()
    with connection() as cx:
        setup(cx)
        if args.command == "classify":
            print("Classified",classify_pending(cx,reclassify=args.all),"RSS terms")
        elif args.command == "review":
            override(cx,args.signal_id,args.label,args.note)
            print("Saved human override for",args.signal_id)
        else:
            labels = (["product","possible_product","non_product","uncertain"]
                      if args.label=="all" else [args.label])
            for r in get_candidates(cx,labels,args.limit):
                print(f'{r["signal_id"]} | {r["label"]:<16} | {r["approx_traffic"] or "?":>8} | {r["term"]} | {r["reason"]}')
            print("NOTE: relevance is not demand, margin, product availability or resale authorization.")


if __name__ == "__main__":
    main()
