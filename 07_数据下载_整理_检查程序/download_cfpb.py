"""Download CFPB Consumer Complaint Database records for the parent product
'Checking or savings account', received 2018-01-01 through 2024-12-31,
via the public complaint search API (monthly windows, JSON).
Source: https://www.consumerfinance.gov/data-research/consumer-complaints/
"""
import json, time, subprocess, urllib.parse
from pathlib import Path
import pandas as pd

OUT = Path("/Users/tangsirui/Desktop/capstone/data/cfpb")
OUT.mkdir(parents=True, exist_ok=True)
BASE = "https://www.consumerfinance.gov/data-research/consumer-complaints/search/api/v1/"

def get(params, retries=6):
    url = BASE + "?" + urllib.parse.urlencode(params)
    for attempt in range(retries):
        p = subprocess.run(
            ["curl", "-s", "--max-time", "180", "-H", "User-Agent: Mozilla/5.0",
             "-H", "Accept: application/json", url],
            capture_output=True, text=True)
        try:
            d = json.loads(p.stdout)
            if "hits" in d:
                return d
        except Exception:
            pass
        if attempt == retries - 1:
            raise RuntimeError(f"failed: {url[:120]} -> {p.stdout[:200]}")
        time.sleep(5 * (attempt + 1))

rows = []
for year in range(2018, 2025):
    for month in range(1, 13):
        dmin = f"{year}-{month:02d}-01"
        dmax = (f"{year}-{month+1:02d}-01" if month < 12 else f"{year+1}-01-01")
        params = {"date_received_min": dmin, "date_received_max": dmax,
                  "product": "Checking or savings account", "size": 10000,
                  "no_aggs": "true"}
        d = get(params)
        hits = d["hits"]["hits"]
        total = d["hits"]["total"]["value"]
        if total > 10000:
            raise RuntimeError(f"{dmin}: {total} hits exceed window size; split further")
        for h in hits:
            s = h.get("_source", {})
            s["_id"] = h.get("_id")
            rows.append(s)
        print(f"{dmin[:7]}: {len(hits)}/{total} (cum {len(rows)})", flush=True)
        time.sleep(0.4)

df = pd.DataFrame(rows)
if "_id" in df.columns:
    df = df.drop(columns=["_index", "_type", "_score"], errors="ignore")
df.to_csv(OUT / "cfpb_checking_savings_2018_2024.csv", index=False)
print("SAVED rows:", len(df))
print(df["date_received"].str[:4].value_counts().sort_index())
