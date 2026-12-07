"""Build the fixed-geography CBSA x quarter panel, 2018Q1-2024Q4.

Main design choices follow the proposal:
- March 2020 CBSA county membership; six CT-containing CBSAs excluded.
- FDIC service type 11; dated openings, closings and cross-market relocations.
- Annual Q2 SOD anchors with dated intra-year event reconstruction.
- Candidate treatment: first quarterly net loss >=2 and >=5% of prior stock.
- CFPB Checking/Savings sub-products; same-quarter HUD residential weights.
- Fixed 2014-2018 ACS baseline, aggregated from counties to the fixed markets.
"""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = DATA / "final"
OUT.mkdir(parents=True, exist_ok=True)

PANEL_QUARTERS = pd.period_range("2018Q1", "2024Q4", freq="Q")
STOCK_QUARTERS = pd.period_range("2017Q4", "2024Q4", freq="Q")
STATE_FIPS = {
    "01", "02", "04", "05", "06", "08", "09", "10", "11", "12", "13",
    "15", "16", "17", "18", "19", "20", "21", "22", "23", "24", "25",
    "26", "27", "28", "29", "30", "31", "32", "33", "34", "35", "36",
    "37", "38", "39", "40", "41", "42", "44", "45", "46", "47", "48",
    "49", "50", "51", "53", "54", "55", "56",
}
STATE_ABBR = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA",
    "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY",
    "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX",
    "UT", "VT", "VA", "WA", "WV", "WI", "WY",
}
SENTINELS = {-666666666, -888888888, -999999999, -555555555, -333333333, -222222222}


def fips2(x) -> pd.Series:
    return pd.to_numeric(x, errors="coerce").astype("Int64").astype(str).str.zfill(2).replace("<NA>", np.nan)


def fips3(x) -> pd.Series:
    return pd.to_numeric(x, errors="coerce").astype("Int64").astype(str).str.zfill(3).replace("<NA>", np.nan)


def clean_estimates(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for c in out.columns:
        if c.startswith("B"):
            out[c] = pd.to_numeric(out[c], errors="coerce")
            out[c] = out[c].where(~out[c].isin(SENTINELS))
    return out


def load_geography():
    raw = pd.read_excel(DATA / "census/cbsa_delineation_2020_03.xls", header=2, dtype=str)
    raw = raw[raw["CBSA Code"].notna()].copy()
    raw["cbsa_code"] = raw["CBSA Code"].str.zfill(5)
    raw["state_fips"] = raw["FIPS State Code"].str.zfill(2)
    raw["county_fips"] = raw["state_fips"] + raw["FIPS County Code"].str.zfill(3)
    raw = raw[raw.state_fips.isin(STATE_FIPS)]
    assert not raw.county_fips.duplicated().any()
    ct_cbsas = set(raw.loc[raw.state_fips.eq("09"), "cbsa_code"])
    geo = raw[[
        "cbsa_code", "CBSA Title", "Metropolitan/Micropolitan Statistical Area",
        "county_fips", "state_fips",
    ]].rename(columns={
        "CBSA Title": "cbsa_title",
        "Metropolitan/Micropolitan Statistical Area": "cbsa_type",
    })
    cbsas = geo[["cbsa_code", "cbsa_title", "cbsa_type"]].drop_duplicates()
    cbsas["ct_excluded"] = cbsas.cbsa_code.isin(ct_cbsas)
    main = cbsas[~cbsas.ct_excluded].copy()
    main_map = geo[geo.cbsa_code.isin(main.cbsa_code)].copy()
    return geo, main_map, main, sorted(ct_cbsas)


def load_fdic_events(main_map: pd.DataFrame):
    county_to_cbsa = main_map.set_index("county_fips").cbsa_code
    h = pd.read_csv(DATA / "fdic/fdic_history_detailed_2017_2025.csv", dtype=str)
    h = h[h.CHANGECODE.isin(["520", "711", "721"])].copy()
    h["event_date"] = pd.to_datetime(h.EFFDATE, errors="coerce")
    h["quarter"] = h.event_date.dt.to_period("Q")
    h["current_county"] = fips2(h.OFF_PSTNUM) + fips3(h.OFF_CNTYNUM)
    h["former_county"] = fips2(h.FRM_OFF_PSTNUM) + fips3(h.FRM_OFF_CNTYNUM)
    h["current_cbsa"] = h.current_county.map(county_to_cbsa)
    h["former_cbsa"] = h.former_county.map(county_to_cbsa)
    h["current_11"] = pd.to_numeric(h.OFF_SERVTYPE, errors="coerce").eq(11)
    h["former_11"] = pd.to_numeric(h.FRM_OFF_SERVTYPE, errors="coerce").eq(11)
    h["openings"] = 0
    h["closings"] = 0
    h["relocation_in"] = 0
    h["relocation_out"] = 0

    opening = h.CHANGECODE.eq("711") & h.current_11 & h.current_cbsa.notna()
    closing = h.CHANGECODE.eq("721") & (h.current_11 | h.former_11) & h.current_cbsa.notna()
    h.loc[opening, "openings"] = 1
    h.loc[closing, "closings"] = 1

    # A relocation is one event in the source but can be a loss in one market
    # and a gain in another. Build a separate flow table for its two sides.
    flows = []
    base_cols = ["quarter", "current_cbsa", "openings", "closings", "relocation_in", "relocation_out"]
    direct = h[h.CHANGECODE.isin(["711", "721"])].copy()
    direct = direct.rename(columns={"current_cbsa": "cbsa_code"})
    flows.append(direct[["quarter", "cbsa_code", "openings", "closings", "relocation_in", "relocation_out"]])

    rel = h[h.CHANGECODE.eq("520")].copy()
    old = rel[rel.former_11 & rel.former_cbsa.notna()].copy()
    old["cbsa_code"] = old.former_cbsa
    old["relocation_out"] = 1
    new = rel[rel.current_11 & rel.current_cbsa.notna()].copy()
    new["cbsa_code"] = new.current_cbsa
    new["relocation_in"] = 1
    cols = ["quarter", "cbsa_code", "openings", "closings", "relocation_in", "relocation_out"]
    flows.extend([old[cols], new[cols]])
    flows = pd.concat(flows, ignore_index=True)
    flows = flows[flows.quarter.isin(STOCK_QUARTERS) & flows.cbsa_code.notna()]
    grouped = flows.groupby(["cbsa_code", "quarter"], observed=True)[
        ["openings", "closings", "relocation_in", "relocation_out"]
    ].sum()
    grouped["net_event_change"] = (
        grouped.openings - grouped.closings + grouped.relocation_in - grouped.relocation_out
    )
    return grouped, h


def build_fdic_panel(main_map, cbsas):
    event_flows, event_records = load_fdic_events(main_map)
    county_to_cbsa = main_map.set_index("county_fips").cbsa_code
    anchors = {}
    sod_rows = []
    for year in range(2018, 2025):
        d = pd.read_csv(DATA / f"fdic/fdic_sod_{year}.csv", dtype=str,
                        usecols=["UNINUMBR", "STCNTYBR", "BRSERTYP", "STALPBR"])
        d = d[d.BRSERTYP.eq("11") & d.STALPBR.isin(STATE_ABBR)].copy()
        d["county_fips"] = d.STCNTYBR.str.zfill(5)
        d["cbsa_code"] = d.county_fips.map(county_to_cbsa)
        stock = d.groupby("cbsa_code").size()
        anchors[pd.Period(f"{year}Q2", freq="Q")] = stock
        sod_rows.append(stock.rename("stock").reset_index().assign(year=year))

    grid = pd.MultiIndex.from_product(
        [cbsas.cbsa_code, STOCK_QUARTERS], names=["cbsa_code", "quarter"]
    ).to_frame(index=False)
    grid = grid.join(event_flows, on=["cbsa_code", "quarter"])
    flow_cols = ["openings", "closings", "relocation_in", "relocation_out", "net_event_change"]
    grid[flow_cols] = grid[flow_cols].fillna(0).astype(int)
    grid["branch_stock"] = np.nan
    grid["stock_reconciliation_residual"] = 0
    grid["stock_is_sod_anchor"] = grid.quarter.dt.quarter.eq(2)

    for cbsa, idx in grid.groupby("cbsa_code").groups.items():
        rows = grid.loc[idx].set_index("quarter").sort_index()
        stocks = {}
        residuals = {}
        anchor_q = pd.Period("2018Q2", freq="Q")
        stocks[anchor_q] = int(anchors[anchor_q].get(cbsa, 0))
        # Backcast only with dated flows; the anchor itself remains exact.
        for q in pd.period_range("2017Q4", "2018Q1", freq="Q")[::-1]:
            stocks[q] = stocks[q + 1] - int(rows.loc[q + 1, "net_event_change"])
        for q in pd.period_range("2018Q3", "2024Q4", freq="Q"):
            expected = stocks[q - 1] + int(rows.loc[q, "net_event_change"])
            if q in anchors:
                actual = int(anchors[q].get(cbsa, 0))
                residuals[q] = actual - expected
                stocks[q] = actual
            else:
                stocks[q] = expected
        grid.loc[idx, "branch_stock"] = [stocks[q] for q in rows.index]
        grid.loc[idx, "stock_reconciliation_residual"] = [residuals.get(q, 0) for q in rows.index]

    grid["branch_stock"] = grid.branch_stock.astype(int)
    grid["previous_branch_stock"] = grid.groupby("cbsa_code").branch_stock.shift(1)
    grid["branch_stock_change"] = grid.branch_stock - grid.previous_branch_stock
    grid["event_candidate"] = (
        grid.net_event_change.le(-2)
        & grid.previous_branch_stock.gt(0)
        & ((-grid.net_event_change) / grid.previous_branch_stock).ge(0.05)
    )
    grid["candidate_loss_share"] = np.where(
        grid.previous_branch_stock.gt(0),
        -grid.net_event_change / grid.previous_branch_stock,
        np.nan,
    )
    grid["negative_stock_flag"] = grid.branch_stock.lt(0) | grid.previous_branch_stock.lt(0)

    candidates = grid[grid.event_candidate].copy()
    first = candidates.groupby("cbsa_code").quarter.min().rename("event_quarter")
    counts = candidates.groupby("cbsa_code").size().rename("n_candidate_events")
    grid = grid.join(first, on="cbsa_code").join(counts, on="cbsa_code")
    grid["n_candidate_events"] = grid.n_candidate_events.fillna(0).astype(int)
    grid["treated_ever"] = grid.event_quarter.notna()
    grid["never_treated"] = grid.event_quarter.isna()
    grid["event_time"] = grid.quarter.astype(int) - grid.event_quarter.astype(int)
    grid.loc[grid.event_quarter.isna(), "event_time"] = np.nan
    grid["main_baseline"] = grid.event_time.between(-4, -1)
    grid["omit_q0"] = grid.event_time.eq(0)
    grid["main_post"] = grid.event_time.between(1, 4)
    grid["treated_post"] = grid.event_time.gt(0)
    grid["event_window_eligible"] = grid.event_time.between(-4, 4)
    grid["cohort_temporally_eligible"] = grid.event_quarter.isin(
        pd.period_range("2019Q1", "2023Q4", freq="Q")
    )

    annual_checks = []
    for year in range(2019, 2025):
        q2 = pd.Period(f"{year}Q2", freq="Q")
        prior_q2 = q2 - 4
        for cbsa in cbsas.cbsa_code:
            current = int(anchors[q2].get(cbsa, 0))
            prior = int(anchors[prior_q2].get(cbsa, 0))
            r = grid[(grid.cbsa_code.eq(cbsa)) & grid.quarter.gt(prior_q2) & grid.quarter.le(q2)]
            predicted_flow = int(r.net_event_change.sum())
            annual_checks.append({
                "cbsa_code": cbsa, "year": year, "sod_change": current - prior,
                "event_flow": predicted_flow,
                "residual": current - prior - predicted_flow,
            })
    reconciliation = pd.DataFrame(annual_checks)
    events = grid[grid.event_candidate & grid.cohort_temporally_eligible].copy()
    events = events.sort_values(["cbsa_code", "quarter"]).groupby("cbsa_code").head(1)
    return grid, reconciliation, events, event_records


def read_acs_counties(main_map):
    legacy = DATA / "acs/legacy"
    template_zip = legacy / "2018_5yr_Summary_FileTemplates.zip"
    geo_zip = legacy / "2018_ACS_Geography_Files.zip"
    seq_dir = legacy / "2018/states"
    variables = {"B01001_001", "B01002_001", "B01003_001", "B09001_001",
                 "B19001_001", "B19013_001", "B17001_001", "B17001_002",
                 "B15003_001", "B28002_001", "B28002_002", "B28002_004",
                 "B28002_006", "B28002_007", "B28002_013", "B08201_001", "B08201_002"}
    variables |= {f"B01001_{i:03d}" for i in range(2, 50)}
    variables |= {f"B19001_{i:03d}" for i in range(2, 18)}
    variables |= {f"B15003_{i:03d}" for i in range(22, 26)}

    with zipfile.ZipFile(template_zip) as z:
        geo_header = pd.read_excel(
            io.BytesIO(z.read("2018_SFGeoFileTemplate.xlsx")), header=None, nrows=1
        ).iloc[0].tolist()
        # Reserved BLANK columns repeat in the Census template; make only the
        # geographic header unique while preserving every substantive name.
        counts = {}
        unique_header = []
        for i, name in enumerate(geo_header):
            unique_header.append(f"{name}__{i}" if name in counts else name)
            counts[name] = counts.get(name, 0) + 1
        geo_header = unique_header
        seq_headers = {}
        for seq in [2, 3, 28, 34, 43, 48, 59, 136]:
            seq_headers[seq] = pd.read_excel(
                io.BytesIO(z.read(f"seq{seq}.xlsx")), header=None, nrows=1
            ).iloc[0].tolist()
    geo_columns = ["FILEID", "STUSAB", "SUMLEVEL", "COMPONENT", "LOGRECNO", "STATE", "COUNTY"]
    with zipfile.ZipFile(geo_zip) as z:
        geo_frames = []
        for name in z.namelist():
            if name.startswith("g20185") and name.endswith(".csv") and not name.endswith("us.csv"):
                geo_frames.append(pd.read_csv(
                    z.open(name), header=None, names=geo_header, usecols=geo_columns,
                    dtype=str, encoding="latin1",
                ))
        geo = pd.concat(geo_frames, ignore_index=True)
    counties = geo[geo.SUMLEVEL.eq("050") & geo.COMPONENT.eq("00")].copy()
    counties["county_fips"] = counties.STATE + counties.COUNTY
    counties = counties[counties.county_fips.isin(main_map.county_fips)]
    counties["STUSAB"] = counties.STUSAB.str.lower()
    assert not counties.duplicated(["STUSAB", "LOGRECNO"]).any()
    geo_keys = counties[["STUSAB", "LOGRECNO"]].drop_duplicates()

    frames = []
    for seq, header in seq_headers.items():
        # Legacy e/m files share the same single estimate-name template.
        estimate_positions = list(range(len(header)))
        estimate_names = [header[i] for i in estimate_positions]
        wanted_positions = [2, 5] + [i for i, name in zip(estimate_positions, estimate_names)
                                      if name in variables]
        wanted_names = ["STUSAB", "LOGRECNO"] + [name for name in estimate_names if name in variables]
        state_frames = []
        for path in sorted(seq_dir.glob(f"e20185*{seq:04d}000.txt")):
            d = pd.read_csv(path, header=None, usecols=wanted_positions, dtype=str, encoding="latin1")
            assert d.shape[1] == len(wanted_names), (path, d.shape, len(wanted_names))
            d.columns = wanted_names
            state_frames.append(d)
        d = pd.concat(state_frames, ignore_index=True)
        d["STUSAB"] = d.STUSAB.str.lower()
        d = d.merge(geo_keys, on=["STUSAB", "LOGRECNO"], how="inner")
        frames.append(d)
    merged = counties[["STUSAB", "LOGRECNO", "county_fips"]].copy()
    for d in frames:
        merged = merged.merge(d, on=["STUSAB", "LOGRECNO"], how="left", validate="one_to_one")
    merged = clean_estimates(merged)
    merged = merged.merge(main_map[["county_fips", "cbsa_code"]], on="county_fips", how="left")
    assert merged.cbsa_code.notna().all()
    return merged


def grouped_median(counts: pd.DataFrame, lowers: list[float], uppers: list[float]) -> pd.Series:
    values = counts.to_numpy(dtype=float)
    total = np.nansum(values, axis=1)
    total[total <= 0] = np.nan
    cum = np.cumsum(np.nan_to_num(values), axis=1)
    half = total / 2
    result = np.full(len(counts), np.nan)
    for i in range(len(counts)):
        if not np.isfinite(total[i]):
            continue
        j = int(np.searchsorted(cum[i], half[i], side="left"))
        j = min(j, values.shape[1] - 1)
        previous = cum[i, j - 1] if j else 0.0
        n = values[i, j]
        lower, upper = lowers[j], uppers[j]
        if np.isfinite(n) and n > 0 and np.isfinite(upper):
            result[i] = lower + (half[i] - previous) / n * (upper - lower)
        else:
            result[i] = lower
    return pd.Series(result, index=counts.index)


def build_acs_baseline(main_map, cbsas):
    counties = read_acs_counties(main_map)
    value_cols = [c for c in counties if c.startswith("B")]
    totals = counties.groupby("cbsa_code")[value_cols].sum(min_count=1)
    out = cbsas[["cbsa_code"]].set_index("cbsa_code").join(totals)
    out["baseline_population"] = out.B01003_001
    out["baseline_adult_population"] = out.B01003_001 - out.B09001_001
    out["baseline_poverty_rate"] = out.B17001_002 / out.B17001_001
    out["baseline_bachelors_plus_rate"] = out[[f"B15003_{i:03d}" for i in range(22, 26)]].sum(axis=1) / out.B15003_001
    out["baseline_internet_subscription_rate"] = out.B28002_002 / out.B28002_001
    out["baseline_broadband_any_rate"] = out.B28002_004 / out.B28002_001
    out["baseline_cellular_only_rate"] = out.B28002_006 / out.B28002_001
    out["baseline_cable_fiber_dsl_rate"] = out.B28002_007 / out.B28002_001
    out["baseline_no_internet_rate"] = out.B28002_013 / out.B28002_001
    out["baseline_no_vehicle_rate"] = out.B08201_002 / out.B08201_001

    age_cols = []
    for male_i, female_i in zip(range(3, 26), range(27, 50)):
        male, female = f"B01001_{male_i:03d}", f"B01001_{female_i:03d}"
        name = f"age_bin_{male_i:02d}"
        out[name] = out[[male, female]].sum(axis=1, min_count=1)
        age_cols.append(name)
    age_lowers = [0, 5, 10, 15, 18, 20, 21, 22, 25, 30, 35, 40, 45, 50, 55, 60, 62, 65, 67, 70, 75, 80, 85]
    age_uppers = [5, 10, 15, 18, 20, 21, 22, 25, 30, 35, 40, 45, 50, 55, 60, 62, 65, 67, 70, 75, 80, 85, np.nan]
    out["baseline_median_age_grouped"] = grouped_median(out[age_cols], age_lowers, age_uppers)

    income_cols = [f"B19001_{i:03d}" for i in range(2, 18)]
    income_lowers = [0, 10000, 15000, 20000, 25000, 30000, 35000, 40000,
                     45000, 50000, 60000, 75000, 100000, 125000, 150000, 200000]
    income_uppers = [10000, 15000, 20000, 25000, 30000, 35000, 40000, 45000,
                     50000, 60000, 75000, 100000, 125000, 150000, 200000, np.nan]
    out["baseline_median_household_income_grouped"] = grouped_median(
        out[income_cols], income_lowers, income_uppers
    )
    out["baseline_acs_vintage"] = 2018
    out["baseline_acs_window"] = "2014-2018"
    keep = [c for c in out.columns if c.startswith("baseline_")]
    return out[keep].reset_index()


def allocate_cfpb(main_map, cbsas):
    county_to_cbsa = main_map.set_index("county_fips").cbsa_code
    c = pd.read_csv(DATA / "cfpb/cfpb_checking_savings_2018_2024.csv", dtype=str)
    assert not c.complaint_id.duplicated().any()
    c["date"] = pd.to_datetime(c.date_received, errors="coerce")
    c["quarter"] = c.date.dt.to_period("Q")
    c["narrow"] = c.sub_product.isin(["Checking account", "Savings account"])
    c["zip5"] = c.zip_code.str.fullmatch(r"\d{5}", na=False)
    c["us50dc"] = c.state.isin(STATE_ABBR)
    c = c[c.quarter.isin(PANEL_QUARTERS) & c.us50dc & c.zip5]
    counts = c.groupby(["zip_code", "quarter", "narrow"]).size().rename("complaints").reset_index()
    counts["complaints"] = counts.complaints.astype(float)

    allocations = []
    coverage = []
    for q in PANEL_QUARTERS:
        hud = pd.read_csv(DATA / f"hud/hud_zip_county_{q}.csv", dtype={"zip": str, "geoid": str})
        hud["zip"] = hud.zip.str.zfill(5)
        hud["geoid"] = hud.geoid.str.zfill(5)
        hud["res_ratio"] = pd.to_numeric(hud.res_ratio, errors="coerce").fillna(0)
        assert not hud.duplicated(["zip", "geoid"]).any()
        hud["cbsa_code"] = hud.geoid.map(county_to_cbsa)
        zip_weights = hud.groupby("zip").res_ratio.sum().rename("all_county_weight")
        main_weights = hud[hud.cbsa_code.notna()].groupby(["zip", "cbsa_code"]).res_ratio.sum().reset_index()
        qc = counts[counts.quarter.eq(q)].copy()
        qc = qc.merge(zip_weights, left_on="zip_code", right_index=True, how="left")
        qc["hud_matched"] = qc.all_county_weight.notna()
        qc["all_county_weight"] = qc.all_county_weight.fillna(0)
        joined = qc.merge(main_weights, left_on="zip_code", right_on="zip", how="left")
        joined["allocated"] = joined.complaints * joined.res_ratio.fillna(0)
        joined["cbsa_code"] = joined.cbsa_code.fillna("__UNALLOCATED__")
        alloc = joined.groupby(["cbsa_code", "narrow"]).allocated.sum().unstack(fill_value=0)
        alloc.columns = [f"allocated_{x}" for x in alloc.columns]
        allocations.append(alloc.reset_index().assign(quarter=q))

        main_by_zip = joined.groupby(["zip_code", "narrow"]).allocated.sum().rename("main_mass")
        diag = qc.join(main_by_zip, on=["zip_code", "narrow"])
        diag["main_mass"] = diag.main_mass.fillna(0)
        diag["all_mass"] = diag.complaints * diag.all_county_weight
        for narrow, label in [(True, "narrow"), (False, "parent_other")]:
            d = diag[diag.narrow.eq(narrow)]
            coverage.append({
                "quarter": str(q), "product_group": label,
                "zip5_complaints": d.complaints.sum(),
                "hud_matched_complaints": d.loc[d.hud_matched, "complaints"].sum(),
                "hud_unmatched_complaints": d.loc[~d.hud_matched, "complaints"].sum(),
                "zero_residential_weight_complaints": d.loc[d.hud_matched & d.all_county_weight.eq(0), "complaints"].sum(),
                "allocated_all_county_mass": d.all_mass.sum(),
                "allocated_main_cbsa_mass": d.main_mass.sum(),
                "non_main_or_partial_weight_mass": d.all_mass.sum() - d.main_mass.sum(),
            })
    alloc = pd.concat(allocations, ignore_index=True)
    alloc = alloc[alloc.cbsa_code.ne("__UNALLOCATED__")]
    for col in ["allocated_True", "allocated_False"]:
        if col not in alloc:
            alloc[col] = 0.0
    alloc["allocated_complaints"] = alloc.allocated_True
    alloc["allocated_complaints_parent"] = alloc.allocated_True + alloc.allocated_False
    grid = pd.MultiIndex.from_product([cbsas.cbsa_code, PANEL_QUARTERS], names=["cbsa_code", "quarter"]).to_frame(index=False)
    grid = grid.merge(alloc[["cbsa_code", "quarter", "allocated_complaints", "allocated_complaints_parent"]],
                      on=["cbsa_code", "quarter"], how="left")
    grid[["allocated_complaints", "allocated_complaints_parent"]] = grid[[
        "allocated_complaints", "allocated_complaints_parent"
    ]].fillna(0.0)
    return grid, pd.DataFrame(coverage), c


def main():
    all_geo, main_map, cbsas, ct_cbsas = load_geography()
    print(f"Geography: {len(all_geo)} county rows, {len(cbsas)} main CBSAs; CT exclusions {ct_cbsas}", flush=True)
    fdic, reconciliation, events, event_records = build_fdic_panel(main_map, cbsas)
    print(f"FDIC candidate cohorts: {len(events)}", flush=True)
    acs = build_acs_baseline(main_map, cbsas)
    print("ACS baseline complete", flush=True)
    complaints, coverage, complaint_records = allocate_cfpb(main_map, cbsas)
    print("CFPB allocation complete", flush=True)

    panel = pd.MultiIndex.from_product(
        [cbsas.cbsa_code, PANEL_QUARTERS], names=["cbsa_code", "quarter"]
    ).to_frame(index=False)
    panel = panel.merge(cbsas, on="cbsa_code", how="left", validate="many_to_one")
    panel = panel.merge(fdic.drop(columns=["event_quarter"]), on=["cbsa_code", "quarter"], how="left", validate="one_to_one")
    # Reattach the market-level event date after restricting the FDIC stock grid.
    event_dates = fdic[["cbsa_code", "event_quarter"]].drop_duplicates()
    panel = panel.merge(event_dates, on="cbsa_code", how="left", validate="many_to_one")
    panel = panel.merge(complaints, on=["cbsa_code", "quarter"], how="left", validate="one_to_one")
    coverage_narrow = coverage[coverage.product_group.eq("narrow")].copy()
    coverage_narrow["quarter"] = pd.PeriodIndex(coverage_narrow.quarter, freq="Q")
    coverage_narrow["cfpb_hud_match_rate"] = (
        coverage_narrow.hud_matched_complaints / coverage_narrow.zip5_complaints
    )
    coverage_narrow["cfpb_main_allocation_rate"] = (
        coverage_narrow.allocated_main_cbsa_mass / coverage_narrow.zip5_complaints
    )
    coverage_fields = [
        "quarter", "zip5_complaints", "hud_unmatched_complaints",
        "zero_residential_weight_complaints", "non_main_or_partial_weight_mass",
        "cfpb_hud_match_rate", "cfpb_main_allocation_rate",
    ]
    panel = panel.merge(
        coverage_narrow[coverage_fields].rename(columns={
            "zip5_complaints": "cfpb_zip5_complaints",
            "hud_unmatched_complaints": "cfpb_hud_unmatched_complaints",
            "zero_residential_weight_complaints": "cfpb_zero_residential_weight_complaints",
            "non_main_or_partial_weight_mass": "cfpb_non_main_or_partial_weight_mass",
        }), on="quarter", how="left", validate="many_to_one",
    )
    panel = panel.merge(acs, on="cbsa_code", how="left", validate="many_to_one")
    panel["complaint_rate_per_100k_baseline_adults"] = (
        panel.allocated_complaints / panel.baseline_adult_population * 100000
    )
    panel["complaint_rate_parent_per_100k_baseline_adults"] = (
        panel.allocated_complaints_parent / panel.baseline_adult_population * 100000
    )
    panel["baseline_2018Q2_branch_stock"] = panel.cbsa_code.map(
        fdic[fdic.quarter.eq(pd.Period("2018Q2"))].set_index("cbsa_code").branch_stock
    )
    panel["baseline_branches_per_100k_adults"] = (
        panel.baseline_2018Q2_branch_stock / panel.baseline_adult_population * 100000
    )
    baseline_required = [
        "baseline_adult_population", "baseline_poverty_rate", "baseline_bachelors_plus_rate",
        "baseline_no_internet_rate", "baseline_no_vehicle_rate",
        "baseline_median_age_grouped", "baseline_median_household_income_grouped",
    ]
    panel["acs_baseline_complete"] = panel[baseline_required].notna().all(axis=1) & panel.baseline_adult_population.gt(0)
    panel["cohort_eligible"] = panel.cohort_temporally_eligible & panel.acs_baseline_complete
    panel["zero_complaint_cell"] = panel.allocated_complaints.eq(0)
    panel["outcome_observed"] = panel.baseline_adult_population.gt(0)
    panel["year"] = panel.quarter.dt.year
    panel["quarter_of_year"] = panel.quarter.dt.quarter

    panel = panel.sort_values(["cbsa_code", "quarter"]).reset_index(drop=True)
    assert len(panel) == len(cbsas) * len(PANEL_QUARTERS)
    assert not panel.duplicated(["cbsa_code", "quarter"]).any()
    assert panel.branch_stock.notna().all()
    assert panel.allocated_complaints.notna().all()
    assert (panel.allocated_complaints >= 0).all()
    assert (panel.allocated_complaints_parent >= panel.allocated_complaints).all()

    # Convert Periods only at the serialization boundary.
    events_out = events.copy()
    events_out["quarter"] = events_out.quarter.astype(str)
    events_out["event_quarter"] = events_out.event_quarter.astype(str)
    panel_out = panel.copy()
    panel_out["quarter"] = panel_out.quarter.astype(str)
    panel_out["event_quarter"] = panel_out.event_quarter.astype("string")
    panel_out.to_csv(OUT / "cbsa_quarterly_panel.csv", index=False)
    events_out.to_csv(OUT / "cbsa_candidate_events.csv", index=False)
    reconciliation.to_csv(OUT / "fdic_annual_reconciliation.csv", index=False)
    coverage.to_csv(OUT / "cfpb_quarterly_coverage.csv", index=False)
    try:
        panel_out.to_parquet(OUT / "cbsa_quarterly_panel.parquet", index=False)
    except ImportError:
        pass

    eligible_events = panel_out[panel_out.cohort_eligible].groupby("cbsa_code").size()
    validation = {
        "panel": {
            "rows": len(panel_out), "cbsas": panel_out.cbsa_code.nunique(),
            "quarters": panel_out.quarter.nunique(), "start": panel_out.quarter.min(),
            "end": panel_out.quarter.max(), "duplicate_keys": int(panel_out.duplicated(["cbsa_code", "quarter"]).sum()),
            "columns": list(panel_out.columns),
        },
        "geography": {
            "fixed_delineation": "March 2020", "ct_excluded_cbsas": ct_cbsas,
            "main_cbsa_counties": len(main_map),
        },
        "fdic": {
            "candidate_markets_all": int(panel_out.loc[panel_out.treated_ever, "cbsa_code"].nunique()),
            "temporally_eligible_event_markets": len(events),
            "cohort_eligible_event_markets": int(len(eligible_events)),
            "annual_reconciliation_rows": len(reconciliation),
            "annual_exact_match_rate": float(reconciliation.residual.eq(0).mean()),
            "annual_mismatch_rate": float(reconciliation.residual.ne(0).mean()),
            "annual_absolute_residual": int(reconciliation.residual.abs().sum()),
            "negative_stock_rows": int(panel_out.negative_stock_flag.sum()),
            "sod_anchor_rows": int(panel_out.stock_is_sod_anchor.sum()),
        },
        "acs": {
            "window": "2014-2018", "complete_cbsas": int(acs.filter(like="baseline_").notna().all(axis=1).sum()),
            "outcome_denominator_complete_cbsas": int(acs.baseline_adult_population.gt(0).sum()),
            "median_method": "linear interpolation within the median bin of county-summed B01001/B19001 distributions; grouped approximation, not an exact published median",
        },
        "cfpb": {
            "main_definition": "Checking account and Savings account sub-products",
            "outcome_scale": "per 100,000 baseline adults",
            "allocated_complaints_total": float(panel_out.allocated_complaints.sum()),
            "allocated_parent_complaints_total": float(panel_out.allocated_complaints_parent.sum()),
            "zero_complaint_rows": int(panel_out.allocated_complaints.eq(0).sum()),
            "coverage_by_quarter": coverage[coverage.product_group.eq("narrow")].to_dict("records"),
        },
        "design": {
            "candidate_treatment": "first dated quarterly net event loss >=2 offices and >=5% of previous reconstructed stock",
            "main_baseline": "q-4 through q-1", "q0": "omitted from main contrast",
            "main_post": "q+1 through q+4", "cohort_window": "2019Q1 through 2023Q4",
            "warning": "Candidate events and reconstructed non-anchor stocks require stratified source validation before causal estimation.",
        },
    }
    (OUT / "panel_validation.json").write_text(json.dumps(validation, indent=2))
    print(json.dumps({k: v for k, v in validation.items() if k not in ["cfpb", "geography"]}, indent=2), flush=True)


if __name__ == "__main__":
    main()
