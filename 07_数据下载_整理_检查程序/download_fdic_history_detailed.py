"""Download FDIC history with office-level identifiers and service types."""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/fdic/fdic_history_detailed_2017_2025.csv"
BASE = "https://api.fdic.gov/banks/history"
UA = {"User-Agent": "NYU-Capstone-Branch-Closures/1.0"}
FIELDS = [
    "UNINUM", "CERT", "INSTNAME", "OFF_NAME", "EFFDATE", "EFFYEAR",
    "CHANGECODE", "CHANGECODE_DESC", "TRANSNUM", "OFF_SERVTYPE",
    "FRM_OFF_SERVTYPE", "RELOCATE_FLAG", "STNUM", "CNTYNUM", "PSTALP",
    "OFF_PSTNUM", "OFF_CNTYNUM", "OFF_PSTALP", "FRM_OFF_PSTNUM",
    "FRM_OFF_CNTYNUM", "FRM_OFF_PSTALP", "PADDR", "PCITY", "PZIP5",
    "OFF_PADDR", "OFF_PCITY", "OFF_PZIP5", "LATITUDE", "LONGITUDE",
    "FRM_LATITUDE", "FRM_LONGITUDE", "ACQ_UNINUM", "OUT_UNINUM", "ID",
]

rows = []
offset = 0
while True:
    params = {
        "filters": "EFFYEAR:[2017 TO 2025]",
        "fields": ",".join(FIELDS), "limit": 10000, "offset": offset,
        "format": "json",
    }
    url = BASE + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=180) as r:
        payload = json.load(r)
    batch = [x["data"] for x in payload["data"]]
    rows.extend(batch)
    total = payload["meta"]["total"]
    print(f"{len(rows)}/{total}", flush=True)
    offset += len(batch)
    if offset >= total or not batch:
        break
    time.sleep(0.25)

df = pd.DataFrame(rows)
df.to_csv(OUT, index=False)
print(f"Saved {OUT}: {len(df)} rows")
print(df.groupby(["CHANGECODE", "CHANGECODE_DESC"]).size())
