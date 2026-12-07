"""Week 1 shallow EDA for Hypothesis H3:
Remaining alternatives and market concentration moderate the complaint
response to branch closures.

Modules
-------
M1  Market branch landscape: type-11 branches per CBSA (fixed March 2020
    delineation), 2018-2024. CT-containing CBSAs excluded per proposal.
M2  Branches per 10k adults (ACS 2024 5-year, CBSA level) + metro/micro split.
M3  Deposit-based HHI per CBSA-year; HHI vs branch density scatter.
M4  State-level signal check: branch stock change 2018->2024 vs growth in
    checking/savings complaints per 100k adults (no HUD allocation; coarse).

Outputs: PNG figures + summary CSVs in this folder.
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
OUT.mkdir(exist_ok=True)

# ---------------------------------------------------------------- geography
delin = pd.read_excel(DATA / "census" / "cbsa_delineation_2020_03.xls",
                      skiprows=2, dtype=str)
delin.columns = [c.strip() for c in delin.columns]
delin = delin.dropna(subset=["CBSA Code"])
delin["county_fips"] = delin["FIPS State Code"].str.zfill(2) + delin["FIPS County Code"].str.zfill(3)
county2cbsa = delin.set_index("county_fips")["CBSA Code"].to_dict()
cbsa_name = delin.groupby("CBSA Code")["CBSA Title"].first().to_dict()
cbsa_type = delin.groupby("CBSA Code")["Metropolitan/Micropolitan Statistical Area"].first().to_dict()
# CBSAs containing a Connecticut county (state FIPS 09) are excluded per proposal
ct_cbsas = set(delin.loc[delin["FIPS State Code"] == "09", "CBSA Code"])
print(f"delineation: {delin['CBSA Code'].nunique()} CBSAs, {len(ct_cbsas)} CT-containing excluded")

# ------------------------------------------------------------------ FDIC
frames = []
for year in range(2018, 2025):
    d = pd.read_csv(DATA / "fdic" / f"fdic_sod_{year}.csv", dtype=str,
                    usecols=["YEAR", "UNINUMBR", "CERT", "STALPBR", "STCNTYBR",
                             "BRSERTYP", "DEPSUMBR"])
    d = d[d["BRSERTYP"] == "11"].copy()
    d["DEPSUMBR"] = pd.to_numeric(d["DEPSUMBR"], errors="coerce").fillna(0)
    d["cbsa"] = d["STCNTYBR"].map(county2cbsa)
    frames.append(d)
    print(f"{year}: type-11 branches={len(d)}, matched to CBSA={d['cbsa'].notna().sum()}")
fdic = pd.concat(frames, ignore_index=True)
fdic_c = fdic[fdic["cbsa"].notna() & ~fdic["cbsa"].isin(ct_cbsas)].copy()

# =================================================== M1: market landscape
br = fdic_c.groupby(["cbsa", "YEAR"]).size().unstack(fill_value=0)
br.columns = br.columns.astype(int)
br["chg_18_24"] = br[2024] / br[2018] - 1
nat = br[[y for y in range(2018, 2025)]].sum()

fig, ax = plt.subplots(figsize=(7, 4))
ax.plot(nat.index, nat.values, marker="o", color="#1F6F8B")
for x, y in zip(nat.index, nat.values):
    ax.annotate(f"{y:,}", (x, y), textcoords="offset points", xytext=(0, 7),
                ha="center", fontsize=8)
ax.set_title("Full-service branches in CBSA markets keep falling (fixed 2020 geography)")
ax.set_ylabel("Type-11 branches")
ax.set_xlabel("Year (June 30 snapshot)")
fig.tight_layout()
fig.savefig(OUT / "m1_national_trend.png")
plt.close(fig)

fig, ax = plt.subplots(figsize=(7, 4))
ax.hist(br["chg_18_24"] * 100, bins=60, color="#1F6F8B", edgecolor="white")
ax.axvline(-5, color="#C05746", ls="--", lw=1.2, label="-5% (screening threshold)")
ax.axvline(-10, color="#8C2F39", ls="--", lw=1.2, label="-10%")
ax.set_title("Most markets shrank; a long left tail had severe retrenchment")
ax.set_xlabel("Branch stock change 2018 → 2024 (%)")
ax.set_ylabel("Number of CBSAs")
ax.legend(frameon=False)
fig.tight_layout()
fig.savefig(OUT / "m1_market_change_hist.png")
plt.close(fig)

top20 = br.nsmallest(20, "chg_18_24")[["chg_18_24", 2018, 2024]].copy()
top20.insert(0, "CBSA", [cbsa_name.get(c, c) for c in top20.index])
top20["chg_18_24"] = (top20["chg_18_24"] * 100).round(1)
top20.to_csv(OUT / "m1_top20_declining_markets.csv")
n_lt5 = (br["chg_18_24"] <= -0.05).sum()
n_lt10 = (br["chg_18_24"] <= -0.10).sum()
print(f"markets with >=5% loss: {n_lt5} | >=10% loss: {n_lt10} | total: {len(br)}")

# ============================== M2: branches per 10k adults (ACS 2024 5yr)
pop = pd.read_csv(DATA / "acs" / "csv" / "acs5_2024_B01003_cbsa.csv", dtype=str)[["cbsa_code", "B01003_E001"]]
u18 = pd.read_csv(DATA / "acs" / "csv" / "acs5_2024_B09001_cbsa.csv", dtype=str)[["cbsa_code", "B09001_E001"]]
acs = pop.merge(u18, on="cbsa_code")
acs["adults"] = pd.to_numeric(acs["B01003_E001"], errors="coerce") - pd.to_numeric(acs["B09001_E001"], errors="coerce")
m2 = br[[2024]].rename(columns={2024: "branches_2024"}).reset_index().merge(
    acs[["cbsa_code", "adults"]], left_on="cbsa", right_on="cbsa_code")
m2["branches_per_10k_adults"] = m2["branches_2024"] / (m2["adults"] / 1e4)
m2["type"] = m2["cbsa"].map(cbsa_type).str.replace(" Statistical Area", "", regex=False)
m2["tercile"] = pd.qcut(m2["branches_per_10k_adults"], 3,
                        labels=["Low (few alternatives)", "Mid", "High (many alternatives)"])
m2.to_csv(OUT / "m2_market_branch_density.csv", index=False)

fig, axes = plt.subplots(1, 2, figsize=(11, 4))
axes[0].hist(m2["branches_per_10k_adults"], bins=50, color="#1F6F8B", edgecolor="white")
axes[0].set_title("Branch availability varies 10-fold across markets")
axes[0].set_xlabel("Type-11 branches per 10k adults (2024)")
axes[0].set_ylabel("Number of CBSAs")
order = ["Low (few alternatives)", "Mid", "High (many alternatives)"]
grp = m2.groupby("tercile", observed=True)["adults"].sum().reindex(order)
axes[1].bar(order, grp / 1e6, color=["#C05746", "#D9A441", "#1F6F8B"])
axes[1].set_title("Low-availability tercile still holds many adults")
axes[1].set_ylabel("Adults in tercile (millions)")
axes[1].tick_params(axis="x", labelsize=8)
fig.tight_layout()
fig.savefig(OUT / "m2_branch_availability.png")
plt.close(fig)

mm = m2.groupby("type")["branches_per_10k_adults"]
fig, ax = plt.subplots(figsize=(6, 4))
ax.boxplot([mm.get_group(t).dropna() for t in ["Metropolitan", "Micropolitan"]],
           labels=["Metropolitan", "Micropolitan"], showfliers=False)
ax.set_title("Micropolitan markets hold MORE branches per adult on average, with wider dispersion")
ax.set_ylabel("Branches per 10k adults (2024)")
fig.tight_layout()
fig.savefig(OUT / "m2_metro_micro_box.png")
plt.close(fig)
print(m2.groupby("type")["branches_per_10k_adults"].describe().round(2).to_string())

# =================================================== M3: deposit HHI
def hhi(g):
    s = g / g.sum()
    return float((s ** 2).sum() * 10000) if g.sum() > 0 else np.nan

hhi_by = (fdic_c.groupby(["cbsa", "YEAR", "CERT"])["DEPSUMBR"].sum().reset_index()
          .groupby(["cbsa", "YEAR"])["DEPSUMBR"].apply(hhi).unstack())
hhi_by.columns = hhi_by.columns.astype(int)
m3 = m2.merge(hhi_by[[2018, 2024]].rename(columns={2018: "hhi_2018", 2024: "hhi_2024"}).reset_index(),
              on="cbsa", how="left")
m3[["cbsa", "branches_per_10k_adults", "hhi_2018", "hhi_2024"]].to_csv(
    OUT / "m3_market_hhi.csv", index=False)

fig, axes = plt.subplots(1, 2, figsize=(11, 4))
axes[0].hist(m3["hhi_2024"].dropna(), bins=50, color="#5B8E7D", edgecolor="white")
axes[0].axvline(2500, color="#C05746", ls="--", lw=1.2, label="2500 (DOJ high-concentration)")
axes[0].set_title("Many small markets are deposit monopolies")
axes[0].set_xlabel("Deposit HHI 2024 (0-10000)")
axes[0].set_ylabel("Number of CBSAs")
axes[0].legend(frameon=False)
sub = m3.dropna(subset=["hhi_2024", "branches_per_10k_adults"])
axes[1].scatter(sub["branches_per_10k_adults"], sub["hhi_2024"], s=12,
                alpha=0.5, color="#1F6F8B")
r = np.corrcoef(sub["branches_per_10k_adults"], sub["hhi_2024"])[0, 1]
axes[1].set_title(f"HHI vs branch availability (r = {r:.2f})")
axes[1].set_xlabel("Branches per 10k adults (2024)")
axes[1].set_ylabel("Deposit HHI 2024")
fig.tight_layout()
fig.savefig(OUT / "m3_hhi.png")
plt.close(fig)
print(f"HHI 2024: median={m3['hhi_2024'].median():.0f}, share>2500: {(m3['hhi_2024'] > 2500).mean():.1%}, r={r:.2f}")

# ====================================== M4: state-level signal check (coarse)
st = fdic[fdic["BRSERTYP"] == "11"].groupby(["STALPBR", "YEAR"]).size().unstack()
st.columns = st.columns.astype(int)
st["branch_chg"] = st[2024] / st[2018] - 1

cf = pd.read_csv(DATA / "cfpb" / "cfpb_checking_savings_2018_2024.csv",
                 dtype=str, usecols=["state", "sub_product", "date_received"], low_memory=False)
cf = cf[cf["sub_product"].isin(["Checking account", "Savings account"])].copy()
cf["year"] = cf["date_received"].str[:4]
cy = cf.groupby(["state", "year"]).size().unstack(fill_value=0)

pop_s = pd.read_csv(DATA / "acs" / "csv" / "acs5_2024_B01003_state.csv", dtype=str)
u18_s = pd.read_csv(DATA / "acs" / "csv" / "acs5_2024_B09001_state.csv", dtype=str)
pop_s["adults"] = pd.to_numeric(pop_s["B01003_E001"], errors="coerce") - pd.to_numeric(u18_s["B09001_E001"], errors="coerce")
pop_s["state_fips"] = pop_s["GEO_ID"].str[-2:]
FIPS2ABBR = {"01":"AL","02":"AK","04":"AZ","05":"AR","06":"CA","08":"CO","09":"CT","10":"DE",
             "11":"DC","12":"FL","13":"GA","15":"HI","16":"ID","17":"IL","18":"IN","19":"IA",
             "20":"KS","21":"KY","22":"LA","23":"ME","24":"MD","25":"MA","26":"MI","27":"MN",
             "28":"MS","29":"MO","30":"MT","31":"NE","32":"NV","33":"NH","34":"NJ","35":"NM",
             "36":"NY","37":"NC","38":"ND","39":"OH","40":"OK","41":"OR","42":"PA","44":"RI",
             "45":"SC","46":"SD","47":"TN","48":"TX","49":"UT","50":"VT","51":"VA","53":"WA",
             "54":"WV","55":"WI","56":"WY","72":"PR"}
adults_s = pop_s.set_index(pop_s["state_fips"].map(FIPS2ABBR))["adults"]

m4 = pd.DataFrame({"branch_chg": st["branch_chg"]})
m4["c2018"] = cy.get("2018", pd.Series(dtype=float)).reindex(m4.index)
m4["c2024"] = cy.get("2024", pd.Series(dtype=float)).reindex(m4.index)
m4["adults"] = adults_s.reindex(m4.index)
m4["rate18"] = m4["c2018"] / m4["adults"] * 1e5
m4["rate24"] = m4["c2024"] / m4["adults"] * 1e5
m4["complaint_growth"] = m4["rate24"] / m4["rate18"] - 1
m4 = m4.dropna()
m4.to_csv(OUT / "m4_state_signal.csv")

# ND (1 checking/savings complaint in 2018) and PR (26) have tiny bases whose
# growth rates are pure artifacts; exclude from the plot, keep in the CSV.
m4p = m4.drop(index=["ND", "PR"], errors="ignore")
fig, ax = plt.subplots(figsize=(7, 5))
ax.scatter(m4p["branch_chg"] * 100, m4p["complaint_growth"] * 100, s=28,
           color="#1F6F8B", alpha=0.75)
for abbr, row in m4p.iterrows():
    ax.annotate(abbr, (row["branch_chg"] * 100, row["complaint_growth"] * 100),
                textcoords="offset points", xytext=(3, 3), fontsize=6, color="#555555")
r4 = np.corrcoef(m4p["branch_chg"], m4p["complaint_growth"])[0, 1]
ax.set_title(f"State-level signal check (r = {r4:.2f}; ND & PR excluded, tiny 2018 bases)\nEcological correlation only — NOT causal evidence")
ax.set_xlabel("Type-11 branch stock change 2018 → 2024 (%)")
ax.set_ylabel("Growth in complaints per 100k adults, 2018 → 2024 (%)")
ax.axhline(0, color="#999999", lw=0.8)
ax.axvline(0, color="#999999", lw=0.8)
fig.tight_layout()
fig.savefig(OUT / "m4_state_signal_scatter.png")
plt.close(fig)
print(f"M4: r = {r4:.2f} over {len(m4p)} states (ND/PR excluded); median complaint growth {m4p['complaint_growth'].median():.0%}")

print("\nDONE -> figures and CSVs in", OUT)
