"""Independent contract and mass-conservation checks for the final panel."""
from pathlib import Path
import json

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = DATA / "final"
CT = {"14860", "25540", "35300", "35980", "45860", "49340"}
STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA",
    "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY",
    "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX",
    "UT", "VT", "VA", "WA", "WV", "WI", "WY",
}

p = pd.read_csv(OUT / "cbsa_quarterly_panel.csv", dtype={"cbsa_code": str})
c = pd.read_csv(OUT / "cfpb_quarterly_coverage.csv")
r = pd.read_csv(OUT / "fdic_annual_reconciliation.csv", dtype={"cbsa_code": str})
e = pd.read_csv(OUT / "cbsa_candidate_events.csv", dtype={"cbsa_code": str})

assert p.shape[0] == 921 * 28
assert p.cbsa_code.nunique() == 921 and p.quarter.nunique() == 28
assert not p.duplicated(["cbsa_code", "quarter"]).any()
assert p.groupby("cbsa_code").quarter.nunique().eq(28).all()
assert not p.cbsa_code.isin(CT).any()
assert p.branch_stock.ge(0).all() and not p.negative_stock_flag.any()
assert p.allocated_complaints.ge(0).all()
assert p.allocated_complaints_parent.ge(p.allocated_complaints).all()
assert p.baseline_adult_population.gt(0).all()
assert p.baseline_acs_vintage.eq(2018).all()
assert p.groupby("cbsa_code").baseline_adult_population.nunique().eq(1).all()
assert p.omit_q0.equals(p.event_time.eq(0))
assert p.main_baseline.equals(p.event_time.between(-4, -1))
assert p.main_post.equals(p.event_time.between(1, 4))
assert not e.cbsa_code.duplicated().any()
assert e.quarter.between("2019Q1", "2023Q4").all()

# Recompute SOD anchors independently from source files and fixed delineation.
g = pd.read_excel(DATA / "census/cbsa_delineation_2020_03.xls", header=2, dtype=str)
g = g[g["CBSA Code"].notna() & g["FIPS State Code"].str.fullmatch(r"\d{2}", na=False)].copy()
g["cbsa_code"] = g["CBSA Code"].str.zfill(5)
g["county_fips"] = g["FIPS State Code"].str.zfill(2) + g["FIPS County Code"].str.zfill(3)
ct_cbsas = set(g.loc[g["FIPS State Code"].eq("09"), "cbsa_code"])
g = g[~g.cbsa_code.isin(ct_cbsas) & g["FIPS State Code"].ne("72")]
assert not g.county_fips.duplicated().any()
county_map = g.set_index("county_fips").cbsa_code
anchor_mismatches = []
for year in range(2018, 2025):
    s = pd.read_csv(DATA / f"fdic/fdic_sod_{year}.csv", dtype=str,
                    usecols=["STCNTYBR", "BRSERTYP", "STALPBR"])
    s = s[s.BRSERTYP.eq("11") & s.STALPBR.isin(STATES)].copy()
    s["cbsa_code"] = s.STCNTYBR.str.zfill(5).map(county_map)
    expected = s.groupby("cbsa_code").size()
    observed = p[p.quarter.eq(f"{year}Q2")].set_index("cbsa_code").branch_stock
    for cbsa in p.cbsa_code.unique():
        if int(expected.get(cbsa, 0)) != int(observed.loc[cbsa]):
            anchor_mismatches.append({"year": year, "cbsa_code": cbsa})
assert not anchor_mismatches

# Allocated outcome mass must equal the independent quarterly coverage ledger.
quarter_mass = p.groupby("quarter")[["allocated_complaints", "allocated_complaints_parent"]].sum()
narrow = c[c.product_group.eq("narrow")].set_index("quarter")
other = c[c.product_group.eq("parent_other")].set_index("quarter")
expected_narrow = narrow.allocated_main_cbsa_mass
expected_parent = expected_narrow + other.allocated_main_cbsa_mass
narrow_error = (quarter_mass.allocated_complaints - expected_narrow).abs().max()
parent_error = (quarter_mass.allocated_complaints_parent - expected_parent).abs().max()
assert narrow_error < 1e-6 and parent_error < 1e-6

expected_rate = p.allocated_complaints / p.baseline_adult_population * 100000
rate_error = (p.complaint_rate_per_100k_baseline_adults - expected_rate).abs().max()
assert rate_error < 1e-8

baseline_cols = [c for c in p if c.startswith("baseline_")]
missing_baseline = p[p[["baseline_poverty_rate", "baseline_no_vehicle_rate",
                         "baseline_median_household_income_grouped"]].isna().any(axis=1)]
report = {
    "status": "PASS",
    "rows": len(p),
    "unique_cbsa_quarter_keys": len(p.drop_duplicates(["cbsa_code", "quarter"])),
    "sod_anchor_mismatches": len(anchor_mismatches),
    "negative_stock_rows": int(p.negative_stock_flag.sum()),
    "narrow_mass_max_error": float(narrow_error),
    "parent_mass_max_error": float(parent_error),
    "outcome_formula_max_error": float(rate_error),
    "candidate_markets_all": int(p.loc[p.treated_ever, "cbsa_code"].nunique()),
    "cohort_eligible_markets": int(p.loc[p.cohort_eligible, "cbsa_code"].nunique()),
    "events_by_cohort_year": e.quarter.str[:4].value_counts().sort_index().to_dict(),
    "annual_fdic_exact_match_rate": float(r.residual.eq(0).mean()),
    "annual_fdic_absolute_residual": int(r.residual.abs().sum()),
    "zero_complaint_cell_share": float(p.allocated_complaints.eq(0).mean()),
    "hud_match_rate_range": [float(p.cfpb_hud_match_rate.min()), float(p.cfpb_hud_match_rate.max())],
    "main_allocation_rate_range": [float(p.cfpb_main_allocation_rate.min()), float(p.cfpb_main_allocation_rate.max())],
    "cbsas_with_any_missing_core_acs": missing_baseline.cbsa_code.unique().tolist(),
    "complaint_rate_quantiles": p.complaint_rate_per_100k_baseline_adults.quantile(
        [0, .25, .5, .75, .9, .95, .99, 1]
    ).to_dict(),
}
(OUT / "independent_checks.json").write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
