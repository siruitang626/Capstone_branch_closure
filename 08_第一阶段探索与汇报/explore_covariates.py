"""Covariate landscape exploration (Week 1 extension):
- ACS (vintage 2021, CBSA level): median household income (B19013) and
  poverty rate (B17001_E002 / B17001_E001) distributions across markets.
- FDIC 2018 (baseline): initial branch density (type-11 branches per 10k
  adults) and deposit HHI per market.
- Relationships among the four: income, poverty, density, HHI (+metro/micro).

Processing follows team_data_processing_prompt.md: fixed 2020 CBSA geography,
CT CBSAs excluded, string IDs. ACS 2021 = 2017-2021 pooled surveys (nearest
available to the 2018 baseline; NOT a strict pre-treatment vintage).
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
C1, C2, C3, C4 = "#1F6F8B", "#C05746", "#D9A441", "#5B8E7D"

# ---------------------------------------------------------------- geography
delin = pd.read_excel(DATA / "census" / "cbsa_delineation_2020_03.xls",
                      skiprows=2, dtype=str)
delin.columns = [c.strip() for c in delin.columns]
delin = delin.dropna(subset=["CBSA Code"])
delin["county_fips"] = delin["FIPS State Code"].str.zfill(2) + delin["FIPS County Code"].str.zfill(3)
county2cbsa = delin.set_index("county_fips")["CBSA Code"].to_dict()
cbsa_name = delin.groupby("CBSA Code")["CBSA Title"].first().to_dict()
cbsa_type = (delin.groupby("CBSA Code")["Metropolitan/Micropolitan Statistical Area"]
             .first().str.replace(" Statistical Area", "", regex=False).to_dict())
ct_cbsas = set(delin.loc[delin["FIPS State Code"] == "09", "CBSA Code"])

# ------------------------------------------------- ACS 2021 (2017-2021)
def acs_cbsa(table, cols):
    d = pd.read_csv(DATA / "acs" / "csv" / f"acs5_2021_{table}_cbsa.csv", dtype=str)
    d = d[["cbsa_code"] + cols]
    for c in cols:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    return d

inc = acs_cbsa("B19013", ["B19013_E001"]).rename(columns={"B19013_E001": "median_hh_income"})
pov = acs_cbsa("B17001", ["B17001_E001", "B17001_E002"])
pov["poverty_rate"] = pov["B17001_E002"] / pov["B17001_E001"] * 100
pop = acs_cbsa("B01003", ["B01003_E001"])
u18 = acs_cbsa("B09001", ["B09001_E001"])
pop["adults"] = pop["B01003_E001"] - u18["B09001_E001"]

acs = (inc.merge(pov[["cbsa_code", "poverty_rate"]], on="cbsa_code")
          .merge(pop[["cbsa_code", "adults"]], on="cbsa_code"))
acs = acs[~acs["cbsa_code"].isin(ct_cbsas)]
print(f"ACS markets: {len(acs)} | income missing: {acs['median_hh_income'].isna().sum()}")

# ------------------------------------------------- FDIC 2018 baseline
d = pd.read_csv(DATA / "fdic" / "fdic_sod_2018.csv", dtype=str,
                usecols=["CERT", "STCNTYBR", "BRSERTYP", "DEPSUMBR"])
d = d[d["BRSERTYP"] == "11"].copy()
d["DEPSUMBR"] = pd.to_numeric(d["DEPSUMBR"], errors="coerce").fillna(0)
d["cbsa"] = d["STCNTYBR"].map(county2cbsa)
d = d[d["cbsa"].notna() & ~d["cbsa"].isin(ct_cbsas)]
n_br = d.groupby("cbsa").size().rename("branches_2018")

def hhi(g):
    s = g / g.sum()
    return float((s ** 2).sum() * 10000) if g.sum() > 0 else np.nan

hhi18 = (d.groupby(["cbsa", "CERT"])["DEPSUMBR"].sum().reset_index()
          .groupby("cbsa")["DEPSUMBR"].apply(hhi).rename("hhi_2018"))

m = (acs.merge(n_br.reset_index(), left_on="cbsa_code", right_on="cbsa")
        .merge(hhi18.reset_index(), left_on="cbsa_code", right_on="cbsa"))
m = m.drop(columns=["cbsa_x", "cbsa_y"], errors="ignore")
m["density18"] = m["branches_2018"] / (m["adults"] / 1e4)
m["type"] = m["cbsa_code"].map(cbsa_type)
m["name"] = m["cbsa_code"].map(cbsa_name)
m = m.dropna(subset=["median_hh_income", "poverty_rate", "density18", "hhi_2018"])
m.to_csv(OUT / "covariate_landscape.csv", index=False)
print(f"analysis markets: {len(m)}")

# ------------------------------------------------------------ summaries
def summ(s, name):
    print(f"{name:28s} mean={s.mean():9.1f}  p10={s.quantile(.1):9.1f}  "
          f"median={s.median():9.1f}  p90={s.quantile(.9):9.1f}")

print("\n--- distributions across markets ---")
summ(m["median_hh_income"], "Median HH income ($)")
summ(m["poverty_rate"], "Poverty rate (%)")
summ(m["density18"], "Branches per 10k adults")
summ(m["hhi_2018"], "Deposit HHI")
print("\n--- metro vs micro ---")
print(m.groupby("type")[["median_hh_income", "poverty_rate", "density18", "hhi_2018"]]
        .median().round(1).to_string())
print("\n--- correlations ---")
print(m[["median_hh_income", "poverty_rate", "density18", "hhi_2018"]].corr().round(2).to_string())

# ------------------------------------------------------------ figures
fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))
axes[0].hist(m["median_hh_income"] / 1000, bins=45, color=C1, edgecolor="white")
axes[0].axvline(m["median_hh_income"].median() / 1000, color=C2, ls="--", lw=1.2,
                label=f"median ${m['median_hh_income'].median()/1000:.0f}k")
axes[0].set_title("Market median household income (ACS 2017-2021)")
axes[0].set_xlabel("Median household income ($ thousands)")
axes[0].set_ylabel("Number of CBSAs")
axes[0].legend(frameon=False)
axes[1].hist(m["poverty_rate"], bins=45, color=C4, edgecolor="white")
axes[1].axvline(m["poverty_rate"].median(), color=C2, ls="--", lw=1.2,
                label=f"median {m['poverty_rate'].median():.1f}%")
axes[1].set_title("Market poverty rate (ACS 2017-2021)")
axes[1].set_xlabel("Population below poverty line (%)")
axes[1].set_ylabel("Number of CBSAs")
axes[1].legend(frameon=False)
fig.tight_layout()
fig.savefig(OUT / "cov_f1_income_poverty_dist.png")
plt.close(fig)

fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
colors = m["type"].map({"Metropolitan": C1, "Micropolitan": C3})
axes[0].scatter(m["median_hh_income"] / 1000, m["poverty_rate"], s=12,
                alpha=0.5, c=colors)
r = np.corrcoef(m["median_hh_income"], m["poverty_rate"])[0, 1]
axes[0].set_title(f"Income vs poverty (r = {r:.2f})\nblue = metro, gold = micro")
axes[0].set_xlabel("Median household income ($ thousands)")
axes[0].set_ylabel("Poverty rate (%)")
axes[1].scatter(m["density18"], m["hhi_2018"], s=12, alpha=0.5, c=colors)
r2 = np.corrcoef(m["density18"], m["hhi_2018"])[0, 1]
axes[1].set_title(f"Initial density vs HHI (r = {r2:.2f})")
axes[1].set_xlabel("Branches per 10k adults (2018)")
axes[1].set_ylabel("Deposit HHI (2018)")
fig.tight_layout()
fig.savefig(OUT / "cov_f2_income_poverty_hhi_density.png")
plt.close(fig)

fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
axes[0].scatter(m["median_hh_income"] / 1000, m["density18"], s=12, alpha=0.5, c=colors)
r3 = np.corrcoef(m["median_hh_income"], m["density18"])[0, 1]
axes[0].set_title(f"Income vs branch density (r = {r3:.2f})")
axes[0].set_xlabel("Median household income ($ thousands)")
axes[0].set_ylabel("Branches per 10k adults (2018)")
axes[1].scatter(m["poverty_rate"], m["hhi_2018"], s=12, alpha=0.5, c=colors)
r4 = np.corrcoef(m["poverty_rate"], m["hhi_2018"])[0, 1]
axes[1].set_title(f"Poverty vs HHI (r = {r4:.2f})")
axes[1].set_xlabel("Poverty rate (%)")
axes[1].set_ylabel("Deposit HHI (2018)")
fig.tight_layout()
fig.savefig(OUT / "cov_f3_moderator_cross.png")
plt.close(fig)

# extreme markets table
ext = pd.DataFrame({
    "poorest_10": m.nsmallest(10, "median_hh_income")["name"].values,
    "highest_HHI_10": m.nlargest(10, "hhi_2018")["name"].values,
    "sparsest_10": m.nsmallest(10, "density18")["name"].values,
})
ext.to_csv(OUT / "cov_extreme_markets.csv", index=False)
print("\nDONE")
