"""Cross-group correlation check (Week 1 extension):
Does the complaint-rate change differ across INCOME x BRANCH-LOSS cells?
E.g., low-income + high branch loss  vs  high-income + high branch loss.

- Outcome: delta_rate = change in allocated complaints per 100k adults, 2024-2018
  (from h3_correlation.py; HUD same-quarter res_ratio allocation).
- Income: ACS vintage 2021 median household income (B19013), terciles computed
  AFTER excluding PR CBSAs (team standard: PR out of main analysis; CT already out).
- Branch loss: high loss = branch stock decline >= 5% (2018 -> 2024, fixed 2020 CBSA).
- Pre-causal, ecological: same caveats as Modules 4-6.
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
C_LOW, C_MID, C_HIGH = "#C05746", "#D9A441", "#1F6F8B"

# ------------------------------------------------------------------ load
d = pd.read_csv(OUT / "h3_correlation_dataset.csv", dtype={"cbsa_code": str})
cov = pd.read_csv(OUT / "covariate_landscape.csv", dtype={"cbsa_code": str},
                  usecols=["cbsa_code", "median_hh_income", "poverty_rate"])
d = d.merge(cov, on="cbsa_code", how="left")
assert d["median_hh_income"].notna().all(), "income merge failed"

# PR exclusion (team standard) — cbsa_code comes through as str; PR state FIPS = 72
delin = pd.read_excel(DATA / "census" / "cbsa_delineation_2020_03.xls",
                      skiprows=2, dtype=str)
delin.columns = [c.strip() for c in delin.columns]
pr_cbsas = set(delin.loc[delin["FIPS State Code"] == "72", "CBSA Code"])
n_pr = d["cbsa_code"].isin(pr_cbsas).sum()
d = d[~d["cbsa_code"].isin(pr_cbsas)].copy()
print(f"PR CBSAs excluded: {n_pr} | analysis markets: {len(d)}")

# ------------------------------------------------- groups (cuts post-exclusion)
q1, q2 = d["median_hh_income"].quantile([1/3, 2/3])
d["income_group"] = np.where(d["median_hh_income"] <= q1, "Low income",
                    np.where(d["median_hh_income"] <= q2, "Mid income", "High income"))
d["loss_group"] = np.where(d["branch_chg"] <= -0.05, "High loss (>=5%)", "Low loss (<5%)")
print(f"income tercile cut points: ${q1:,.0f} / ${q2:,.0f}")
print(d.groupby(["income_group", "loss_group"]).size().unstack().to_string())

# ------------------------------------------------- cell stats
rows = []
order_i = ["Low income", "Mid income", "High income"]
order_l = ["Low loss (<5%)", "High loss (>=5%)"]
for ig in order_i:
    for lg in order_l:
        g = d[(d["income_group"] == ig) & (d["loss_group"] == lg)]["delta_rate"]
        w = d[(d["income_group"] == ig) & (d["loss_group"] == lg)]["adults"]
        rows.append({"income_group": ig, "loss_group": lg, "n": len(g),
                     "mean_delta": g.mean(), "se": g.std(ddof=1) / np.sqrt(len(g)),
                     "median_delta": g.median(),
                     "wmean_delta": np.average(g, weights=w) if len(g) else np.nan})
cells = pd.DataFrame(rows)
cells.to_csv(OUT / "h3_cross_groups.csv", index=False)
print("\n--- cell means (delta complaints per 100k adults, 2024-2018) ---")
print(cells.round(2).to_string(index=False))

# ------------------------------------- high-vs-low loss gap within each income tercile
print("\n--- high-loss minus low-loss gap, by income tercile (Welch) ---")
gaps = []
for ig in order_i:
    hi = d[(d["income_group"] == ig) & (d["loss_group"] == order_l[1])]["delta_rate"]
    lo = d[(d["income_group"] == ig) & (d["loss_group"] == order_l[0])]["delta_rate"]
    gap = hi.mean() - lo.mean()
    se = np.sqrt(hi.var(ddof=1)/len(hi) + lo.var(ddof=1)/len(lo))
    gaps.append({"income_group": ig, "gap": gap, "se": se, "t": gap/se})
    print(f"{ig:12s} gap = {gap:+.2f} (se {se:.2f}, t {gap/se:+.2f})")
pd.DataFrame(gaps).to_csv(OUT / "h3_cross_gaps.csv", index=False)

# ------------------------------------- OLS with interaction (numpy, no statsmodels)
dd = d.copy()
dd["inc_mid"] = (dd["income_group"] == "Mid income").astype(float)
dd["inc_high"] = (dd["income_group"] == "High income").astype(float)
dd["hloss"] = (dd["loss_group"] == order_l[1]).astype(float)
X = np.column_stack([np.ones(len(dd)), dd["hloss"], dd["inc_mid"], dd["inc_high"],
                     dd["hloss"]*dd["inc_mid"], dd["hloss"]*dd["inc_high"]])
y = dd["delta_rate"].to_numpy()
beta = np.linalg.lstsq(X, y, rcond=None)[0]
resid = y - X @ beta
s2 = resid @ resid / (len(y) - X.shape[1])
se = np.sqrt(np.diag(s2 * np.linalg.inv(X.T @ X)))
names = ["const", "high_loss", "inc_mid", "inc_high", "hloss x inc_mid", "hloss x inc_high"]
print("\n--- OLS: delta_rate ~ high_loss * income_group (ref: Low income) ---")
for n, b, s in zip(names, beta, se):
    print(f"{n:16s} {b:+7.2f} (se {s:.2f}, t {b/s:+.2f})")

# ------------------------------------------------------------------ figure
fig, ax = plt.subplots(figsize=(7.5, 4.5))
x = np.arange(3)
width = 0.36
for k, lg in enumerate(order_l):
    sub = cells[cells["loss_group"] == lg].set_index("income_group").loc[order_i]
    ax.bar(x + (k - 0.5) * width, sub["mean_delta"], width,
           yerr=sub["se"], capsize=3,
           color=[C_LOW, C_MID, C_HIGH] if k == 0 else ["#E8AFA6", "#EDD3A0", "#9ABFD0"],
           edgecolor="white", label=lg)
ax.set_xticks(x)
ax.set_xticklabels(order_i)
ax.set_ylabel("Δ complaints per 100k adults (2024 − 2018)")
ax.set_title("Complaint-rate change by income tercile × branch loss\n"
             "(market means ±1 SE; PR and CT excluded; pre-causal)")
ax.legend(frameon=False)
fig.tight_layout()
fig.savefig(OUT / "h3_cross_income_loss.png")
plt.close(fig)
print("\nDONE")
