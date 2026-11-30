"""Product Radar MVP: standard-library-only, transparent opportunity scoring."""
import csv
import json
import sqlite3
from collections import defaultdict
from datetime import date
from pathlib import Path

BASE=Path(__file__).resolve().parents[2]
SAMPLES=BASE/"data"/"samples"
RUNTIME=BASE/"data"/"runtime"
DB=RUNTIME/"radar.db"
WEIGHTS={"demand":.30,"social":.20,"profit":.25,"competition":.15,"fulfillment":.10}

def clamp(x):
    return round(max(0.,min(100.,x)),1)

def load_csv(path):
    with open(path,newline="",encoding="utf-8") as f:
        return list(csv.DictReader(f))

def pct_growth(recent,prior):
    return (recent-prior)/prior*100 if prior>0 else None

def classify(history):
    if len(history)<4 or all(x==0 for x in history): return "insufficient history"
    first,second,third,fourth=history[-4:]
    if fourth<third*.85: return "declining"
    if fourth>=third*1.2 and third>=second*1.1: return "accelerating"
    if fourth>=first*1.4 and fourth>third: return "emerging"
    return "established"

def score(p,weeks):
    search=[float(r["search_interest"]) for r in weeks]
    mentions=[float(r["social_mentions"]) for r in weeks]
    if len(search)<4: raise ValueError("at least four historical weeks required")
    sg=pct_growth(sum(search[-2:]),sum(search[-4:-2]))
    mg=pct_growth(sum(mentions[-2:]),sum(mentions[-4:-2]))
    stage=classify(search)
    demand=clamp(50+sg*.40) if sg is not None else None
    social=clamp(50+mg*.35) if mg is not None else None
    sell=float(p["selling_price"])
    costs=sum(float(p[k]) for k in ("supplier_cost","shipping","fees","return_allowance","estimated_cac"))
    contribution=sell-costs
    margin=contribution/sell*100 if sell>0 else -100
    profit=clamp(margin*2.5) if sell>0 else None
    competition=clamp(float(p["competition_score"])) if p["competition_score"] else None
    fulfillment=clamp(float(p["fulfillment_score"])) if p["fulfillment_score"] else None
    dims={"demand":demand,"social":social,"profit":profit,"competition":competition,"fulfillment":fulfillment}
    coverage=round(sum(v is not None for v in dims.values())/len(dims)*100)
    total=sum(WEIGHTS[k]*v for k,v in dims.items() if v is not None)
    available=sum(WEIGHTS[k] for k,v in dims.items() if v is not None)
    opportunity=round(total/available,1) if available else None
    blockers=[]
    if contribution<=0: blockers.append("nonpositive contribution")
    if margin<20: blockers.append("contribution margin below 20%")
    if int(p["shipping_days"])>14: blockers.append("shipping exceeds 14 days")
    if str(p["restricted_flag"]).strip().lower()=="true": blockers.append("restricted or compliance review")
    if coverage<100: blockers.append("missing evidence")
    status="blocked" if blockers else "shortlist" if opportunity>=75 else "watchlist" if opportunity>=55 else "deprioritize"
    return dict(product_id=p["product_id"],product=p["product_name"],category=p["category"],
       stage=stage,score=opportunity,evidence_coverage=coverage,status=status,blockers=blockers,
       estimated_contribution=round(contribution,2),estimated_margin_pct=round(margin,1),
       demand_growth_pct=round(sg,1) if sg is not None else None,
       social_growth_pct=round(mg,1) if mg is not None else None,dimensions=dims)

def run():
    products=load_csv(SAMPLES/"products.csv")
    observations=load_csv(SAMPLES/"observations.csv")
    by_id=defaultdict(list)
    for obs in observations: by_id[obs["product_id"]].append(obs)
    results=[]
    for product in products:
        history=sorted(by_id[product["product_id"]],key=lambda x:x["week"])
        if len(history)>=4: results.append(score(product,history[-4:]))
    results.sort(key=lambda x:(x["status"]!="shortlist",-(x["score"] or 0)))
    RUNTIME.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(DB) as cx:
        cx.execute("""CREATE TABLE IF NOT EXISTS runs(
          run_date TEXT,product_id TEXT,score REAL,status TEXT,payload TEXT,
          PRIMARY KEY(run_date,product_id))""")
        for r in results:
            cx.execute("INSERT OR REPLACE INTO runs VALUES (?,?,?,?,?)",
              (date.today().isoformat(),r["product_id"],r["score"],r["status"],json.dumps(r)))
    (RUNTIME/"ranked_products.json").write_text(json.dumps(results,indent=2),encoding="utf-8")
    for r in results: print(f'{r["score"]:>5} | {r["status"]:<13} | {r["stage"]:<13} | {r["product"]}')
    print(f"Saved {len(results)} synthetic demo rankings")

if __name__=="__main__": run()
