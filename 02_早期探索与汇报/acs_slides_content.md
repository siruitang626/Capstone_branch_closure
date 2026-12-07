# ACS Data Section — Slide Content (Mentor Review Draft)

Project: Causal ML for the Digital Banking Transition — do bank branch closures cause changes in consumer complaints?

---

## Slide 1 — What ACS is and why we need it

- **ACS = American Community Survey** (U.S. Census Bureau). A continuous national survey describing *who lives in a place*: income, poverty, age, education, internet access, vehicles.
- We use the **5-year estimates**: each release pools 5 survey years so every county (~3,222) and every CBSA (~935) has a stable estimate.
- **Role in the design**: control variables for the main hypothesis. Branch closures are *not random* — banks close more in poorer, older, less-connected markets. Without ACS we cannot make treated vs. untreated markets comparable, and the parallel-trends assumption behind the causal claim is not credible.

## Slide 2 — What we downloaded

- **8 tables × 4 vintages (2021–2024) × 3 geography levels** (state / county / CBSA).
- Source: Census table-based 5-year summary files (bulk download; scripts in `scripts/download_census_acs.py`).
- Every column comes in pairs: `_E` = estimate, `_M` = margin of error (90% CI half-width).
- Excel-friendly CSVs in `data/acs/csv/`, with clean join keys: `county_fips` (5-digit) or `cbsa_code`.

| Table | Theme | Est. cells per geo | Universe |
|---|---|---|---|
| B01003 | Total population | 1 | People |
| B09001 | Population under 18, by age band | 10 | People |
| B01002 | Median age (total / male / female) | 3 | People |
| B19013 | Median household income | 1 | Households |
| B17001 | Poverty status, sex × 14 age bands | 59 | People |
| B15003 | Educational attainment, 25 levels | 25 | Population 25+ |
| B28002 | Internet subscriptions, 13 categories | 13 | Households |
| B08201 | Vehicles available, household size × 0–4+ | 30 | Households |

## Slide 3 — Attribute dictionary (the cells we actually use)

Convention: `B#####_E###` = estimate cell, `B#####_M###` = its margin of error. One row = one county (or CBSA).

**B01003 — Total population**
- `E001` total population. *Use: market size control.*

**B09001 — Population under 18**
- `E001` total under-18; `E002`–`E009` age bands (under 3 … 15–17, in households); `E010` in group quarters.
- *Use: adult population = B01003_E001 − B09001_E001 (denominator for per-capita complaint rates).*

**B01002 — Median age**
- `E001` median age overall; `E002` male; `E003` female.
- *Use: age control — older markets lose branches more often and complain differently, so age must be balanced.*

**B19013 — Median household income**
- `E001` median household income, past 12 months, inflation-adjusted dollars.
- *Use: core income control — the strongest known correlate of where banks close branches.*

**B17001 — Poverty status by sex by age**
- `E001` total population for whom poverty is determined; `E002` below poverty (all); `E003`–`E030` below-poverty male/female × 14 age bands; `E031` at-or-above poverty; `E032`–`E059` same breakdown above poverty.
- *Use: poverty rate = E002 / E001 — core control for market selection into closure.*

**B15003 — Educational attainment (25+)**
- `E001` total 25+; `E002`–`E016` no schooling through 12th grade no diploma; `E017` HS diploma; `E018` GED; `E019`–`E020` some college; `E021` associate's; `E022` bachelor's; `E023` master's; `E024` professional; `E025` doctorate.
- *Use: % bachelor's+ = (E022+E023+E024+E025)/E001 — control for how easily a market's consumers can substitute to digital channels.*

**B28002 — Internet subscriptions (households)**
- `E001` total households; `E002` with any subscription; `E004` broadband of any type; `E006` cellular-only; `E007` cable/fiber/DSL; `E013` **no internet access**.
- *Use: % no internet = E013/E001 — controls for digital access, so a complaint rise after closures is not confounded with "this market never had internet anyway."*

**B08201 — Vehicles available**
- `E001` total households; `E002` **no vehicle**; `E003`–`E006` 1 / 2 / 3 / 4+ vehicles; `E007`–`E030` same split by household size.
- *Use: % no vehicle = E002/E001 — controls for physical mobility, i.e., how costly the next-nearest branch is after a closure.*

## Slide 4 — Data quality check (what we verified)

Ran systematic checks on all 8 tables × county & CBSA levels × 4 vintages:

| Check | Result |
|---|---|
| Duplicate `GEO_ID` / FIPS within a file | **0 duplicates** in all 64 files |
| Null estimates | **0** in all tables except one sentinel cell (below) |
| Negative/sentinel values | Exactly **1**: B19013, De Baca County, NM (`county_fips` 35011), 2024 vintage — Census sentinel `-666666666` = estimate not published (suppressed). Will be treated as missing, never imputed silently |
| Row counts | County = 3,222 (3,221 in 2021); CBSA = 935–939; state = 52. Consistent across tables |
| Geography prefix | County files all `0500000US…`; CBSA prefix changes `310M600US` (2021–22) → `310M700US` (2023–24) — join key is `cbsa_code`, not the prefix, so this is harmless but worth documenting |
| Cross-vintage county set | Identical **except Connecticut**: 8 legacy counties (09001–09015) in 2021 → 9 planning regions (09110–09190) from 2022. **Same CT pitfall as FDIC** — we exclude/harmonize the 6 CBSAs containing CT counties |
| MOE columns | Present for every estimate; kept in the data, usable for weighting/sensitivity |

**Verdict: the data is clean.** No deduplication needed; one suppressed income cell; one documented geography break (CT) handled at the panel-build stage.

## Slide 5 — Processing plan (how each table enters the pipeline)

1. **Filter geography**: keep county level as the build unit; CBSA level only for validation (market totals should equal county sums under the fixed March 2020 CBSA map).
2. **Derive ratios, not raw counts** (counts are collinear with population):
   - poverty rate, % no internet, % no vehicle, % bachelor's+, % elderly, adult population.
3. **Vintage discipline (pre-treatment rule)**: vintage 2021 = window 2017–2021. For a closure event in year *t*, use the latest vintage whose window ends **≤ t−1**. For 2018–2019 events we still need older vintages (2014–2018) — open item, legacy summary files or Census API.
4. **CT handling**: exclude the 6 CBSA markets containing CT counties (consistent with FDIC-side decision) or map planning regions back to counties.
5. **Join into the market × quarter panel** on `county_fips` → fixed March 2020 CBSA. Five-year values are *annual/window-level* — they are **not** repeated across quarters as if quarterly observations.
6. **Balance check**: compare treated vs. never-/not-yet-treated markets on these derived ratios; feed into matching/weighting (propensity / IPW / causal-forest splits).

## Slide 6 — Why ACS matters for the main hypothesis

Main hypothesis: sustained branch reduction → change in consumer complaints. ACS contributes at two points, both about making the causal claim defensible:

1. **Identification (confounding control)**: banks do not close branches at random — closures concentrate in lower-income, older, poorer, less-connected markets. If we compare treated vs. control markets raw, "complaints rose after closures" could just mean "struggling markets lose branches and complain more anyway." ACS supplies the covariates (income, poverty, age, education, internet, vehicles) to balance treated vs. control markets — via matching / weighting / as controls in the estimator — so the post-closure complaint change can be attributed to the closure itself. The **balance table** built from these ratios is the direct evidence mentors will want to see.
2. **Outcome scaling**: complaint counts must be per-capita (per 10k adults) — denominators come from B01003/B09001. Otherwise big markets mechanically look "worse," and the treatment effect estimate is biased by market size.

**Bottom line**: FDIC tells us *where branches closed*, CFPB *what happened to complaints*, ACS *what kind of place it is* — the third leg that turns a before/after comparison into a causal estimate.
