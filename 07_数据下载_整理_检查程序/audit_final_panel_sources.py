from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

print("=== CBSA delineation ===")
xls = pd.ExcelFile(DATA / "census/cbsa_delineation_2020_03.xls")
print(xls.sheet_names)
for sheet in xls.sheet_names:
    raw = pd.read_excel(xls, sheet_name=sheet, header=None, nrows=8)
    print(sheet)
    print(raw.to_string(index=False, header=False))

print("\n=== FDIC history ===")
h = pd.read_csv(DATA / "fdic/fdic_history_2017_2025.csv", dtype=str)
print("shape", h.shape)
print("change codes")
print(h.groupby(["CHANGECODE", "CHANGECODE_DESC"], dropna=False).size().to_string())
print("effective dates", h.EFFDATE.min(), h.EFFDATE.max())
print("FI_UNINUM missing", h.FI_UNINUM.isna().sum(), "unique", h.FI_UNINUM.nunique())
print("duplicate event rows", h.duplicated(["FI_UNINUM", "EFFDATE", "CHANGECODE"]).sum())

sod = pd.read_csv(DATA / "fdic/fdic_sod_2018.csv", dtype=str)
ids = set(sod.UNINUMBR.dropna())
print("2018 history FI_UNINUM match to SOD ids", h.FI_UNINUM.isin(ids).mean())
print(h[h.FI_UNINUM.isin(ids)].head(10).to_string(index=False))

print("\n=== SOD annual type 11 ===")
for y in range(2018, 2025):
    d = pd.read_csv(DATA / f"fdic/fdic_sod_{y}.csv", dtype=str,
                    usecols=["UNINUMBR", "STCNTYBR", "BRSERTYP", "STALPBR", "CSABR"])
    d11 = d[d.BRSERTYP.eq("11")]
    print(y, "all", len(d), "type11", len(d11), "IDs unique", d11.UNINUMBR.nunique(),
          "county missing", d11.STCNTYBR.isna().sum(), "states", d11.STALPBR.nunique())

print("\n=== CFPB ===")
c = pd.read_csv(DATA / "cfpb/cfpb_checking_savings_2018_2024.csv", dtype=str)
print("shape", c.shape, "unique IDs", c.complaint_id.nunique())
print("subproducts")
print(c.sub_product.value_counts(dropna=False).to_string())
print("states", sorted(c.state.dropna().unique()))
print("ZIP formats")
print(c.zip_code.str.len().value_counts(dropna=False).to_string())

print("\n=== ACS county schema ===")
for table in ["B01003", "B09001", "B01002", "B19013", "B17001", "B15003", "B28002", "B08201"]:
    d = pd.read_csv(DATA / f"acs/csv/acs5_2021_{table}_county.csv", nrows=2, dtype=str)
    print(table, list(d.columns))
