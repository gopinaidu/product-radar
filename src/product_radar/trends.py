"""Google Trends RSS and Explore CSV import. Stdlib-only, source-specific signals."""
import argparse
import csv
import hashlib
import io
import json
import re
import sqlite3
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

BASE=Path(__file__).resolve().parents[2]
RUNTIME=BASE/"data"/"runtime"
DB=RUNTIME/"radar.db"
RSS_URL="https://trends.google.com/trending/rss?geo=US"
HT="{https://trends.google.com/trending/rss}"

def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def connection(path=DB):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    cx=sqlite3.connect(path)
    cx.executescript("""
    CREATE TABLE IF NOT EXISTS trend_ingest_runs(
      run_id INTEGER PRIMARY KEY,source TEXT, imported_at TEXT,record_count INTEGER,detail TEXT);
    CREATE TABLE IF NOT EXISTS trend_signals(
      signal_id TEXT PRIMARY KEY,source TEXT NOT NULL,market TEXT NOT NULL,
      term TEXT NOT NULL,observed_at TEXT NOT NULL,metric TEXT NOT NULL,
      value REAL,unit TEXT NOT NULL,original_value TEXT,source_url TEXT NOT NULL,
      imported_at TEXT NOT NULL,raw_json TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS idx_signal_series ON trend_signals(source,term,observed_at);
    CREATE TABLE IF NOT EXISTS research_keywords(
      keyword TEXT PRIMARY KEY,product_id TEXT NOT NULL,created_at TEXT NOT NULL);
    """)
    return cx

def parse_volume(raw):
    s=(raw or "").replace(",","").strip().upper()
    m=re.fullmatch(r"(\d+(?:\.\d+)?)\s*([KMB]?)\+?",s)
    return float(m.group(1))*{"":1,"K":1_000,"M":1_000_000,"B":1_000_000_000}[m.group(2)] if m else None

def parse_rss(xml_content):
    root=ET.fromstring(xml_content)
    rows=[]
    for item in root.findall("./channel/item"):
        title=(item.findtext("title") or "").strip()
        published=(item.findtext("pubDate") or "").strip()
        if not title or not published: continue
        observed=parsedate_to_datetime(published).astimezone(timezone.utc).isoformat(timespec="seconds")
        traffic=(item.findtext(HT+"approx_traffic") or "").strip()
        rows.append(dict(term=title,observed_at=observed,metric="approx_search_volume_lower_bound",
                         value=parse_volume(traffic),unit="searches_lower_bound",
                         original_value=traffic,raw={"title":title,"pubDate":published,"approx_traffic":traffic}))
    return rows

def parse_explore_csv(csv_content,keyword,market,source_url):
    text=csv_content.decode("utf-8-sig") if isinstance(csv_content,bytes) else csv_content
    records=list(csv.reader(io.StringIO(text)))
    header_idx=next((i for i,r in enumerate(records) if r and r[0].strip().lower() in ("day","week","month","date")),None)
    if header_idx is None: raise ValueError("No date header in Explore export")
    header=records[header_idx]
    cols=[j for j in range(1,len(header)) if header[j].strip()]
    if len(cols)!=1: raise ValueError("Export exactly one search keyword per CSV")
    col=cols[0]
    rows=[]
    for r in records[header_idx+1:]:
        if len(r)<=col or not r[0].strip(): continue
        period=r[0].strip()
        start=period.split(" - ")[0]
        stamp=None
        for fmt in ("%Y-%m-%d","%m/%d/%Y","%Y-%m","%b %Y","%Y"):
            try:
                stamp=datetime.strptime(start,fmt).date().isoformat()
                break
            except ValueError: pass
        if stamp is None: continue
        original=r[col].strip()
        try: value=0.5 if original=="<1" else float(original)
        except ValueError: continue
        if not 0<=value<=100: raise ValueError("Interest index must be 0-100")
        rows.append(dict(term=keyword,observed_at=stamp+"T00:00:00+00:00",
                         metric="relative_search_interest",value=value,unit="index_0_100",
                         original_value=original,raw={"period":period,"market":market,"keyword":keyword}))
    if not rows: raise ValueError("No valid observations found")
    return rows

def insert_signals(cx,rows,source,source_url,market="US"):
    now=utc_now()
    count=0
    for row in rows:
        canonical="\x1f".join((source,market,row["term"].casefold(),row["observed_at"],row["metric"]))
        key=hashlib.sha256(canonical.encode()).hexdigest()[:32]
        cur=cx.execute("""INSERT OR IGNORE INTO trend_signals
          (signal_id,source,market,term,observed_at,metric,value,unit,original_value,source_url,imported_at,raw_json)
          VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
          (key,source,market,row["term"],row["observed_at"],row["metric"],row["value"],
           row["unit"],row.get("original_value"),source_url,now,json.dumps(row.get("raw",{}))))
        count+=cur.rowcount
    cx.execute("INSERT INTO trend_ingest_runs(source,imported_at,record_count,detail) VALUES (?,?,?,?)",
               (source,now,count,source_url))
    cx.commit()
    return count

def fetch_rss():
    req=urllib.request.Request(RSS_URL,headers={"User-Agent":"ProductRadarResearch/0.1","Accept":"application/rss+xml, application/xml"})
    with urllib.request.urlopen(req,timeout=20) as res: return res.read()

def report(cx,limit=30):
    print("Recent US Google trending searches (not product sales):")
    for term,when,raw in cx.execute("""SELECT term,observed_at,original_value FROM trend_signals
        WHERE source='google_trends_rss' ORDER BY observed_at DESC LIMIT ?""",(limit,)):
        print(when[:16],raw or "?",term)
    print("Explore historical series:")
    for keyword,count in cx.execute("""SELECT term,count(*) FROM trend_signals
        WHERE source='google_trends_explore' GROUP BY term"""):
        print(keyword,count)
    print("WARNING: relative Google Explore indices cannot be compared between independently normalized exports.")

def main():
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest="command",required=True)
    sub.add_parser("fetch-rss")
    p=sub.add_parser("import-rss");p.add_argument("file",type=Path)
    p=sub.add_parser("import-explore");p.add_argument("file",type=Path);p.add_argument("--keyword",required=True);p.add_argument("--market",default="US")
    p=sub.add_parser("map-keyword");p.add_argument("--product-id",required=True);p.add_argument("--keyword",required=True)
    p=sub.add_parser("report");p.add_argument("--limit",type=int,default=30)
    args=parser.parse_args()
    with connection() as cx:
        if args.command=="fetch-rss":
            rows=parse_rss(fetch_rss())
            print("Inserted",insert_signals(cx,rows,"google_trends_rss",RSS_URL),"of",len(rows),"RSS signals")
        elif args.command=="import-rss":
            rows=parse_rss(args.file.read_bytes())
            print("Inserted",insert_signals(cx,rows,"google_trends_rss",RSS_URL),"of",len(rows),"RSS signals")
        elif args.command=="import-explore":
            rows=parse_explore_csv(args.file.read_bytes(),args.keyword,args.market,"https://trends.google.com/trends/explore")
            print("Inserted",insert_signals(cx,rows,"google_trends_explore","https://trends.google.com/trends/explore",args.market),"of",len(rows),"Explore signals")
        elif args.command=="map-keyword":
            cx.execute("INSERT OR REPLACE INTO research_keywords VALUES (?,?,?)",(args.keyword.casefold().strip(),args.product_id,utc_now()))
            cx.commit()
        else: report(cx,args.limit)

if __name__=="__main__":
    main()
