"""Download Census CBSA delineation files (March 2020, July 2023) and
ACS 5-year table-based summary files (vintages 2020-2024) for covariates.
Sources:
  https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/
  https://www2.census.gov/programs-surveys/acs/summary_file/
Pre-2020 ACS vintages use the legacy sequence-based summary file and are NOT
downloaded here (documented remaining work; a free Census API key is an
alternative acquisition route).
"""
import time, urllib.request
from pathlib import Path

CENSUS = Path("/Users/tangsirui/Desktop/capstone/data/census")
ACS = Path("/Users/tangsirui/Desktop/capstone/data/acs")
for d in (CENSUS, ACS):
    d.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0"}

def dl(url, out, retries=4):
    if out.exists() and out.stat().st_size > 0:
        print(f"skip {out.name} (exists)")
        return
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=300) as r, open(out, "wb") as f:
                f.write(r.read())
            print(f"OK {out.name} {out.stat().st_size/1e6:.1f}MB", flush=True)
            return
        except Exception as e:
            print(f"retry {out.name}: {e}", flush=True)
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"failed {url}")

# CBSA delineations
dl("https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2020/delineation-files/list1_2020.xls",
   CENSUS / "cbsa_delineation_2020_03.xls")
dl("https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2023/delineation-files/list1_2023.xlsx",
   CENSUS / "cbsa_delineation_2023_07.xlsx")

# ACS 5-year table-based summary files
TABLES = ["B01003",  # total population
          "B09001",  # population under 18 (for adult population)
          "B28002",  # presence/types of internet subscriptions
          "B19013",  # median household income
          "B01002",  # median age
          "B17001",  # poverty status
          "B08201",  # household size by vehicles available
          "B15003"]  # educational attainment 25+
for year in range(2021, 2025):
    for t in TABLES:
        url = (f"https://www2.census.gov/programs-surveys/acs/summary_file/{year}/"
               f"table-based-SF/data/5YRData/acsdt5y{year}-{t.lower()}.dat")
        dl(url, ACS / f"acs5_{year}_{t}.dat")
        time.sleep(0.5)
print("DONE")
