"""Download selected 2018 ACS 5-year estimate sequences for 50 states + DC."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import io
import json
import time
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/acs/legacy/2018/states"
OUT.mkdir(parents=True, exist_ok=True)
BASE = "https://www2.census.gov/programs-surveys/acs/summary_file/2018/data/5_year_seq_by_state"
SEQUENCES = [2, 3, 28, 34, 43, 48, 59, 136]
STATES = {
    "Alabama": "al", "Alaska": "ak", "Arizona": "az", "Arkansas": "ar",
    "California": "ca", "Colorado": "co", "Connecticut": "ct", "Delaware": "de",
    "DistrictOfColumbia": "dc", "Florida": "fl", "Georgia": "ga", "Hawaii": "hi",
    "Idaho": "id", "Illinois": "il", "Indiana": "in", "Iowa": "ia", "Kansas": "ks",
    "Kentucky": "ky", "Louisiana": "la", "Maine": "me", "Maryland": "md",
    "Massachusetts": "ma", "Michigan": "mi", "Minnesota": "mn", "Mississippi": "ms",
    "Missouri": "mo", "Montana": "mt", "Nebraska": "ne", "Nevada": "nv",
    "NewHampshire": "nh", "NewJersey": "nj", "NewMexico": "nm", "NewYork": "ny",
    "NorthCarolina": "nc", "NorthDakota": "nd", "Ohio": "oh", "Oklahoma": "ok",
    "Oregon": "or", "Pennsylvania": "pa", "RhodeIsland": "ri", "SouthCarolina": "sc",
    "SouthDakota": "sd", "Tennessee": "tn", "Texas": "tx", "Utah": "ut",
    "Vermont": "vt", "Virginia": "va", "Washington": "wa", "WestVirginia": "wv",
    "Wisconsin": "wi", "Wyoming": "wy",
}


def fetch(task):
    state_name, abbr, seq = task
    stem = f"20185{abbr}{seq:04d}000"
    url = f"{BASE}/{state_name}/All_Geographies_Not_Tracts_Block_Groups/{stem}.zip"
    target = OUT / f"e{stem}.txt"
    if target.exists() and target.stat().st_size > 0:
        return f"skip {target.name}"
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "NYU-Capstone-Branch-Closures/1.0"})
            with urllib.request.urlopen(req, timeout=120) as r:
                payload = r.read()
            with zipfile.ZipFile(io.BytesIO(payload)) as z:
                member = f"e{stem}.txt"
                data = z.read(member)
            target.write_bytes(data)
            return f"ok {target.name} {len(data)}"
        except Exception:
            if attempt == 3:
                raise
            time.sleep(1 + attempt)


tasks = [(state, abbr, seq) for state, abbr in STATES.items() for seq in SEQUENCES]
with ThreadPoolExecutor(max_workers=8) as pool:
    futures = [pool.submit(fetch, t) for t in tasks]
    for i, future in enumerate(as_completed(futures), 1):
        future.result()
        if i % 25 == 0 or i == len(futures):
            print(f"{i}/{len(futures)}", flush=True)

manifest = {
    "states": len(STATES), "sequences": SEQUENCES,
    "files_expected": len(tasks),
    "files_present": len(list(OUT.glob("e20185*.txt"))),
    "source": BASE,
}
(OUT / "download_manifest.json").write_text(json.dumps(manifest, indent=2))
print(manifest)
