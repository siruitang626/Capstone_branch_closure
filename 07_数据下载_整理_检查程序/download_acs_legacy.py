"""Download only the required sequences from the 2018 ACS 5-year legacy SF.

The national ZIP is >6 GB. HTTP Range requests let zipfile read its central
(directory) and retrieve only selected sequence members.
"""
from __future__ import annotations

import io
import json
import shutil
import urllib.request
import zipfile
from collections import OrderedDict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/acs/legacy/2018"
OUT.mkdir(parents=True, exist_ok=True)
BASE = "https://www2.census.gov/programs-surveys/acs/summary_file/2018/data"
ZIP_URL = f"{BASE}/5_year_entire_sf/All_Geographies_Not_Tracts_Block_Groups.zip"
UA = {"User-Agent": "NYU-Capstone-Branch-Closures/1.0"}
TABLES = ["B01001", "B01002", "B01003", "B09001", "B19001", "B19013",
          "B17001", "B15003", "B28002", "B08201"]


class HTTPRangeReader(io.RawIOBase):
    """Small seekable HTTP range reader with a bounded block cache."""
    def __init__(self, url: str, block_size: int = 1024 * 1024):
        self.url = url
        self.block_size = block_size
        self.pos = 0
        self.cache: OrderedDict[int, bytes] = OrderedDict()
        req = urllib.request.Request(url, headers={**UA, "Range": "bytes=0-0"})
        with urllib.request.urlopen(req, timeout=120) as r:
            content_range = r.headers.get("Content-Range")
            if r.status != 206 or not content_range:
                raise RuntimeError("Server does not provide a usable byte range")
            self.size = int(content_range.rsplit("/", 1)[1])

    def seekable(self): return True
    def readable(self): return True
    def tell(self): return self.pos

    def seek(self, offset: int, whence: int = io.SEEK_SET):
        if whence == io.SEEK_SET: self.pos = offset
        elif whence == io.SEEK_CUR: self.pos += offset
        elif whence == io.SEEK_END: self.pos = self.size + offset
        return self.pos

    def _block(self, index: int) -> bytes:
        if index in self.cache:
            self.cache.move_to_end(index)
            return self.cache[index]
        start = index * self.block_size
        end = min(start + self.block_size, self.size) - 1
        req = urllib.request.Request(self.url, headers={**UA, "Range": f"bytes={start}-{end}"})
        with urllib.request.urlopen(req, timeout=300) as r:
            if r.status != 206:
                raise RuntimeError(f"Server ignored Range request: HTTP {r.status}")
            data = r.read()
        self.cache[index] = data
        if len(self.cache) > 12:
            self.cache.popitem(last=False)
        return data

    def read(self, size: int = -1) -> bytes:
        if self.pos >= self.size: return b""
        if size is None or size < 0: size = self.size - self.pos
        size = min(size, self.size - self.pos)
        chunks = []
        remaining = size
        while remaining:
            index, offset = divmod(self.pos, self.block_size)
            block = self._block(index)
            take = min(remaining, len(block) - offset)
            chunks.append(block[offset:offset + take])
            self.pos += take
            remaining -= take
        return b"".join(chunks)


def download(url: str, path: Path):
    if path.exists() and path.stat().st_size > 0:
        return
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=300) as r, path.open("wb") as f:
        shutil.copyfileobj(r, f)


def find_sequences(template_zip: Path) -> dict[str, int]:
    wanted = set(TABLES)
    found: dict[str, int] = {}
    with zipfile.ZipFile(template_zip) as z:
        for name in z.namelist():
            if not name.startswith("seq") or not name.endswith(".xlsx"):
                continue
            seq = int(name.removeprefix("seq").removesuffix(".xlsx"))
            header = pd.read_excel(io.BytesIO(z.read(name)), header=None, nrows=1).iloc[0]
            for table in wanted:
                if header.astype(str).str.fullmatch(table + r"_\d{3}").any():
                    found[table] = seq
    missing = wanted - found.keys()
    if missing:
        raise RuntimeError(f"Tables not found in templates: {sorted(missing)}")
    return found


def main():
    template = OUT.parent / "2018_5yr_Summary_FileTemplates.zip"
    geography = OUT.parent / "2018_ACS_Geography_Files.zip"
    download(f"{BASE}/2018_5yr_Summary_FileTemplates.zip", template)
    download(f"{BASE}/5_year_entire_sf/2018_ACS_Geography_Files.zip", geography)
    sequences = find_sequences(template)
    print("Sequences:", sequences, flush=True)

    sequence_base = f"{BASE}/5_year_seq_by_state/UnitedStates/All_Geographies_Not_Tracts_Block_Groups"
    manifest = []
    for seq in sorted(set(sequences.values())):
        archive = OUT / f"20185us{seq:04d}000.zip"
        source = f"{sequence_base}/20185us{seq:04d}000.zip"
        download(source, archive)
        with zipfile.ZipFile(archive) as z:
            names = set(z.namelist())
            expected = f"e20185us{seq:04d}000.txt"
            matches = [n for n in names if n.lower() == expected]
            if len(matches) != 1:
                raise RuntimeError(f"Sequence {seq}: expected {expected}, got {matches}")
            member = matches[0]
            target = OUT / member
            info = z.getinfo(member)
            if not target.exists() or target.stat().st_size != info.file_size:
                print(f"Extracting {member}: {info.file_size / 1e6:.1f} MB", flush=True)
                with z.open(member) as src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst, length=1024 * 1024)
            manifest.append({"sequence": seq, "member": member, "bytes": info.file_size})
    (OUT / "download_manifest.json").write_text(json.dumps({
        "source": sequence_base, "tables": TABLES, "sequences": sequences,
        "files": manifest}, indent=2))
    print("Done", flush=True)


if __name__ == "__main__":
    main()
