"""Download FDIC Summary of Deposits (SOD) annual snapshots 2018-2024
and BankFind structural history records via the public BankFind Suite API.
Source: https://api.fdic.gov/banks/  (BankFind Suite API, no key required)
"""
import json, time, urllib.request, urllib.parse
from pathlib import Path
import pandas as pd

OUT = Path("/Users/tangsirui/Desktop/capstone/data/fdic")
OUT.mkdir(parents=True, exist_ok=True)
BASE = "https://api.fdic.gov/banks"
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
LIMIT = 10000

def fetch(endpoint, filters, fields, out_csv):
    all_rows, offset = [], 0
    while True:
        params = {"filters": filters, "fields": ",".join(fields),
                  "limit": LIMIT, "offset": offset, "format": "json"}
        url = f"{BASE}/{endpoint}?{urllib.parse.urlencode(params)}"
        for attempt in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                    d = json.load(r)
                break
            except Exception as e:
                if attempt == 3:
                    raise
                time.sleep(3 * (attempt + 1))
        rows = [rec["data"] for rec in d["data"]]
        all_rows.extend(rows)
        total = d["meta"]["total"]
        offset += LIMIT
        print(f"  {endpoint} {filters[:30]}... offset={offset} got={len(all_rows)}/{total}", flush=True)
        if offset >= total or not rows:
            break
        time.sleep(0.3)
    df = pd.DataFrame(all_rows)
    df.to_csv(out_csv, index=False)
    print(f"SAVED {out_csv.name}: {len(df)} rows")
    return len(df)

SOD_FIELDS = ["YEAR", "UNINUMBR", "RSSDID", "CERT", "NAMEBR", "NAMEFULL",
              "ADDRESBR", "CITYBR", "STALPBR", "STNAMEBR", "ZIPBR",
              "CNTYNAMB", "STCNTYBR", "BRSERTYP", "SPECDESC", "SPECGRP",
              "DEPSUMBR", "SIMS_LATITUDE", "SIMS_LONGITUDE",
              "CSABR", "MSABR", "BKCLASS", "UNIT", "CHRTAGNT"]

sod_summary = {}
for year in range(2018, 2025):
    sod_summary[year] = fetch("sod", f"YEAR:{year}", SOD_FIELDS,
                              OUT / f"fdic_sod_{year}.csv")
    time.sleep(1)

# Structural history events, effective years 2017-2025 (covers panel + lead-in)
HIST_FIELDS = ["UNINUMBR", "CERT", "RSSDID", "NAME", "EFFDATE", "EFFYEAR",
               "ENDDATE", "CHANGECODE", "CHANGECODE_DESC", "OLDNAME", "NEWNAME",
               "STNAME", "CNTYNAME", "CNTYNUM", "CLASS_TYPE_DESC", "CLCODE",
               "FI_UNINUM", "FI_EFFDATE", "ACQ_UNINUM", "ACQDATE"]
n_hist = fetch("history", "EFFYEAR:[2017 TO 2025]", HIST_FIELDS,
               OUT / "fdic_history_2017_2025.csv")

print(json.dumps({"sod_rows_by_year": sod_summary, "history_rows": n_hist}))
(OUT / "download_summary.json").write_text(json.dumps(
    {"source": "FDIC BankFind Suite API", "base": BASE,
     "sod_rows_by_year": sod_summary, "history_rows_2017_2025": n_hist}, indent=2))
print("DONE")
