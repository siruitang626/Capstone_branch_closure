"""Download HUD USPS ZIP->County crosswalk files, 2018Q1-2024Q4 (28 quarters),
via the HUD Datasets API (token required, stored in data/hud/.token).
Crosswalk type 2 = zip-county. Fields: zip, geoid (county FIPS), city, state,
res_ratio / bus_ratio / oth_ratio / tot_ratio (share of addresses of each type
in that ZIP falling in that county). res_ratio is the allocation weight.
"""
import json, time, subprocess
from pathlib import Path
import pandas as pd

OUT = Path("/Users/tangsirui/Desktop/capstone/data/hud")
OUT.mkdir(parents=True, exist_ok=True)
TOKEN = (OUT / ".token").read_text().strip()
BASE = "https://www.huduser.gov/hudapi/public/usps"

def fetch(year, quarter, retries=5):
    out_csv = OUT / f"hud_zip_county_{year}Q{quarter}.csv"
    if out_csv.exists() and out_csv.stat().st_size > 1000:
        print(f"skip {out_csv.name} (exists)")
        return out_csv
    url = f"{BASE}?type=2&query=All&year={year}&quarter={quarter}"
    for attempt in range(retries):
        p = subprocess.run(
            ["curl", "-s", "--max-time", "300", url,
             "-H", f"Authorization: Bearer {TOKEN}"],
            capture_output=True, text=True)
        try:
            d = json.loads(p.stdout)
            results = d["data"]["results"]
            df = pd.DataFrame(results)
            df["year"], df["quarter"] = year, quarter
            df.to_csv(out_csv, index=False)
            print(f"OK {out_csv.name}: {len(df)} rows "
                  f"(reported {d['data']['year']}Q{d['data']['quarter']})", flush=True)
            return out_csv
        except Exception:
            if attempt == retries - 1:
                raise RuntimeError(f"failed {year}Q{quarter}: {p.stdout[:200]}")
            time.sleep(5 * (attempt + 1))

for year in range(2018, 2025):
    for quarter in range(1, 5):
        fetch(year, quarter)
        time.sleep(1)
print("DONE")
