"""H3 correlational analysis at CBSA level (Week 1 extension).

Question: across markets, is 2018->2024 branch contraction associated with
growth in checking/savings complaint rates, and does the slope differ by
baseline (2018) branch availability and deposit HHI?  CORRELATIONAL ONLY.

Processing follows team_data_processing_prompt.md: fixed March-2020 CBSA
geography, CT CBSAs excluded, string IDs, same-quarter HUD res_ratio
allocation with mass-conservation check, exclusion ledger.

y = change in complaints per 100k adults (2018 vs 2024), allocated ZIP x
quarter -> county -> CBSA. Denominator: ACS vintage 2021 (2017-2021) adults,
nearest available to the window start (limitation noted).
"""
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore")
plt.rcParams.update({"figure.dpi": 130, "font.size": 10,
                     "axes.spines.top": False, "axes.spines.right": False})

BASE = Path("/Users/tangsirui/Desktop/capstone")
DATA = BASE / "data"
OUT = BASE / "week1"
ledger = []  # exclusion ledger: step, n_records, reason

def log_excl(step, n, reason):
    ledger.append({"step": step, "n_records": int(n), "reason": reason})
    print(f"  [ledger] {step}: {n} ({reason})")

# ---------------------------------------------------------------- geography
delin = pd.read_excel(DATA / "census" / "cbsa_delineation_2020_03.xls",
                      skiprows=2, dtype=str)
delin.columns = [c.strip() for c in delin.columns]
delin = delin.dropna(subset=["CBSA Code"])
delin["county_fips"] = delin["FIPS State Code"].str.zfill(2) + delin["FIPS County Code"].str.zfill(3)
county2cbsa = delin.set_index("county_fips")["CBSA Code"].to_dict()
ct_cbsas = set(delin.loc[delin["FIPS State Code"] == "09", "CBSA Code"])

# ------------------------------------------------------- FDIC branch panel
rows = []
for year in (2018, 2024):
    d = pd.read_csv(DATA / "fdic" / f"fdic_sod_{year}.csv", dtype=str,
                    usecols=["UNINUMBR", "CERT", "STCNTYBR", "BRSERTYP", "DEPSUMBR"])
    d = d[d["BRSERTYP"] == "11"].copy()
    log_excl(f"fdic_{year}_nontype11", (~(pd.read_csv(DATA / "fdic" / f"fdic_sod_{year}.csv", dtype=str, usecols=["BRSERTYP"])["BRSERTYP"] == "11")).sum(), "non-full-service offices excluded")
    d["DEPSUMBR"] = pd.to_numeric(d["DEPSUMBR"], errors="coerce").fillna(0)
    d["cbsa"] = d["STCNTYBR"].map(county2cbsa)
    print(f"{year}: matched {d['cbsa'].notna().sum()}/{len(d)} branches to CBSA "
          f"({d['cbsa'].notna().mean():.1%})")
    log_excl(f"fdic_{year}_noncbsa", d["cbsa"].isna().sum(), "outside CBSA markets (bucketed)")
    d = d[d["cbsa"].notna()]
    n_ct = d["cbsa"].isin(ct_cbsas).sum()
    log_excl(f"fdic_{year}_ct", n_ct, "CT-containing CBSAs excluded")
    d = d[~d["cbsa"].isin(ct_cbsas)]
    d["YEAR"] = year
    rows.append(d)
fdic = pd.concat(rows, ignore_index=True)

br = fdic.groupby(["cbsa", "YEAR"]).size().unstack()
br.columns = [f"branches_{c}" for c in br.columns]
br["branch_chg"] = br["branches_2024"] / br["branches_2018"] - 1

def hhi(g):
    s = g / g.sum()
    return float((s ** 2).sum() * 10000) if g.sum() > 0 else np.nan

hhi18 = (fdic[fdic["YEAR"] == 2018]
         .groupby(["cbsa", "CERT"])["DEPSUMBR"].sum().reset_index()
         .groupby("cbsa")["DEPSUMBR"].apply(hhi).rename("hhi_2018"))

# -------------------------------------------- complaints, HUD-allocated
cf = pd.read_csv(DATA / "cfpb" / "cfpb_checking_savings_2018_2024.csv",
                 dtype=str, usecols=["complaint_id", "state", "zip_code",
                                     "sub_product", "date_received"], low_memory=False)
n0 = len(cf)
cf = cf.drop_duplicates(subset=["complaint_id"])
log_excl("cfpb_dedup", n0 - len(cf), "duplicate complaint_id removed")
cf = cf[cf["sub_product"].isin(["Checking account", "Savings account"])]
cf["year"] = cf["date_received"].str[:4]
cf = cf[cf["year"].isin(["2018", "2024"])]
valid_zip = cf["zip_code"].str.match(r"^\d{5}$", na=False)
log_excl("cfpb_zip_buckets", (~valid_zip).sum(),
         "non-5-digit or missing ZIP (truncated/suppressed; counted, never imputed)")
cf = cf[valid_zip].copy()
cf["q"] = ((cf["date_received"].str[5:7].astype(int) - 1) // 3 + 1).astype(str)
cf["yq"] = cf["year"] + "Q" + cf["q"]
zc = cf.groupby(["yq", "zip_code"]).size().rename("n").reset_index()

hud_frames = []
for yq in zc["yq"].unique():
    h = pd.read_csv(DATA / "hud" / f"hud_zip_county_{yq}.csv", dtype=str,
                    usecols=["zip", "geoid", "res_ratio"])
    h["yq"] = yq
    hud_frames.append(h)
hud = pd.concat(hud_frames, ignore_index=True)
hud["res_ratio"] = pd.to_numeric(hud["res_ratio"], errors="coerce").fillna(0)

alloc = zc.merge(hud, left_on=["yq", "zip_code"], right_on=["yq", "zip"], how="left")
unresolved = alloc.loc[alloc["geoid"].isna(), "n"].sum()
log_excl("hud_unresolved", unresolved, "complaint ZIP not found in same-quarter crosswalk")
alloc["alloc_n"] = alloc["n"] * alloc["res_ratio"]
in_tot = zc["n"].sum()
out_tot = alloc["alloc_n"].sum() + unresolved
print(f"mass conservation: in={in_tot}, allocated={alloc['alloc_n'].sum():.0f}, "
      f"unresolved={unresolved}, diff={in_tot - out_tot:.1f} ({(in_tot - out_tot) / in_tot:.3%})")

alloc["year"] = alloc["yq"].str[:4]
cty = alloc.dropna(subset=["geoid"]).groupby(["year", "geoid"])["alloc_n"].sum().reset_index()
cty["cbsa"] = cty["geoid"].map(county2cbsa)
log_excl("county_noncbsa", cty.loc[cty["cbsa"].isna(), "alloc_n"].sum(),
         "allocated complaints outside CBSA markets (bucketed)")
cty = cty[cty["cbsa"].notna() & ~cty["cbsa"].isin(ct_cbsas)]
comp = cty.groupby(["cbsa", "year"])["alloc_n"].sum().unstack()
comp.columns = [f"complaints_{c}" for c in comp.columns]

# ---------------------------------------------- adults (ACS vintage 2021)
pop = pd.read_csv(DATA / "acs" / "csv" / "acs5_2021_B01003_cbsa.csv", dtype=str)[["cbsa_code", "B01003_E001"]]
u18 = pd.read_csv(DATA / "acs" / "csv" / "acs5_2021_B09001_cbsa.csv", dtype=str)[["cbsa_code", "B09001_E001"]]
acs = pop.merge(u18, on="cbsa_code")
acs["adults"] = pd.to_numeric(acs["B01003_E001"], errors="coerce") - pd.to_numeric(acs["B09001_E001"], errors="coerce")

# ------------------------------------------------------------ analysis set
m = (br.reset_index().merge(comp.reset_index(), on="cbsa", how="left")
       .merge(hhi18.reset_index(), on="cbsa", how="left")
       .merge(acs[["cbsa_code", "adults"]], left_on="cbsa", right_on="cbsa_code", how="left"))
m[["complaints_2018", "complaints_2024"]] = m[["complaints_2018", "complaints_2024"]].fillna(0)
m = m.dropna(subset=["adults", "branch_chg", "hhi_2018"])
m["rate18"] = m["complaints_2018"] / m["adults"] * 1e5
m["rate24"] = m["complaints_2024"] / m["adults"] * 1e5
m["delta_rate"] = m["rate24"] - m["rate18"]
m["density18"] = m["branches_2018"] / (m["adults"] / 1e4)
m["tercile"] = pd.qcut(m["density18"], 3, labels=["Low availability", "Mid", "High availability"])
m["hhi_group"] = np.where(m["hhi_2018"] > m["hhi_2018"].median(), "High HHI", "Low HHI")
m.to_csv(OUT / "h3_correlation_dataset.csv", index=False)
pd.DataFrame(ledger).to_csv(OUT / "h3_exclusion_ledger.csv", index=False)
print(f"analysis set: {len(m)} markets")

def ols_slope(x, y):
    X = np.column_stack([np.ones(len(x)), x])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    se = np.sqrt((resid @ resid) / (len(x) - 2) * np.linalg.inv(X.T @ X)[1, 1])
    return beta[1], se

print("\n=== overall ===")
b_all, se_all = ols_slope(m["branch_chg"].values, m["delta_rate"].values)
r = np.corrcoef(m["branch_chg"], m["delta_rate"])[0, 1]
print(f"r = {r:.3f}; slope = {b_all:.1f} (se {se_all:.1f}) complaints/100k per 100% branch decline")

print("\n=== by baseline availability tercile ===")
for t, g in m.groupby("tercile", observed=True):
    b, se = ols_slope(g["branch_chg"].values, g["delta_rate"].values)
    print(f"  {t:18s} n={len(g):3d}  slope={b:7.1f} (se {se:.1f})  mean Δrate={g['delta_rate'].mean():.1f}")

print("\n=== by baseline HHI group ===")
for t, g in m.groupby("hhi_group"):
    b, se = ols_slope(g["branch_chg"].values, g["delta_rate"].values)
    print(f"  {t:10s} n={len(g):3d}  slope={b:7.1f} (se {se:.1f})  mean Δrate={g['delta_rate'].mean():.1f}")

# ---------------------------------------------------------------- figures
fig, ax = plt.subplots(figsize=(7, 5))
ax.scatter(m["branch_chg"] * 100, m["delta_rate"], s=12, alpha=0.5, color="#1F6F8B")
xs = np.linspace(m["branch_chg"].min(), m["branch_chg"].max(), 50)
b0 = m["delta_rate"].mean() - b_all * m["branch_chg"].mean()
ax.plot(xs * 100, b0 + b_all * xs, color="#C05746", lw=1.8, label=f"OLS slope, r = {r:.2f}")
ax.axhline(0, color="#999999", lw=0.8)
ax.axvline(0, color="#999999", lw=0.8)
ax.set_title("Market-level: contraction vs complaint-rate growth\nCorrelational only — no controls, no events defined")
ax.set_xlabel("Type-11 branch stock change 2018 → 2024 (%)")
ax.set_ylabel("Δ complaints per 100k adults (2024 − 2018)")
ax.legend(frameon=False)
fig.tight_layout()
fig.savefig(OUT / "h3_c1_overall_scatter.png")
plt.close(fig)

fig, axes = plt.subplots(1, 2, figsize=(12, 5))
for t, color in zip(["Low availability", "Mid", "High availability"], ["#C05746", "#D9A441", "#1F6F8B"]):
    g = m[m["tercile"] == t]
    bb, _ = ols_slope(g["branch_chg"].values, g["delta_rate"].values)
    axes[0].scatter(g["branch_chg"] * 100, g["delta_rate"], s=10, alpha=0.4, color=color)
    b0g = g["delta_rate"].mean() - bb * g["branch_chg"].mean()
    axes[0].plot(xs * 100, b0g + bb * xs, color=color, lw=1.8, label=f"{t} (slope {bb:.0f})")
axes[0].axhline(0, color="#999999", lw=0.8); axes[0].axvline(0, color="#999999", lw=0.8)
axes[0].set_title("Slope by BASELINE branch availability (H3)")
axes[0].set_xlabel("Branch stock change 2018 → 2024 (%)")
axes[0].set_ylabel("Δ complaints per 100k adults")
axes[0].legend(frameon=False, fontsize=8)
for t, color in zip(["High HHI", "Low HHI"], ["#8C2F39", "#5B8E7D"]):
    g = m[m["hhi_group"] == t]
    bb, _ = ols_slope(g["branch_chg"].values, g["delta_rate"].values)
    axes[1].scatter(g["branch_chg"] * 100, g["delta_rate"], s=10, alpha=0.4, color=color)
    b0g = g["delta_rate"].mean() - bb * g["branch_chg"].mean()
    axes[1].plot(xs * 100, b0g + bb * xs, color=color, lw=1.8, label=f"{t} (slope {bb:.0f})")
axes[1].axhline(0, color="#999999", lw=0.8); axes[1].axvline(0, color="#999999", lw=0.8)
axes[1].set_title("Slope by BASELINE deposit HHI (H3)")
axes[1].set_xlabel("Branch stock change 2018 → 2024 (%)")
axes[1].legend(frameon=False, fontsize=8)
fig.tight_layout()
fig.savefig(OUT / "h3_c2_moderated_slopes.png")
plt.close(fig)

print("\nDONE")
