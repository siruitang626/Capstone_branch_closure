# Data Introduction — Causal ML for the Digital Banking Transition
**Week 1 deliverable | October 2026 | all sources public, no RBC customer data**

This document introduces every dataset in `data/`: what it is, where it comes from, what is inside, how we use it, and what to watch out for. The processing rules that apply to these files are in `week1/team_data_processing_prompt.md`; acquisition details and row counts are in `data/README.md`.

---

## 1. FDIC Summary of Deposits (SOD) — the branch network

**What it is.** The FDIC (Federal Deposit Insurance Corporation) is the U.S. agency that insures bank deposits. Its Summary of Deposits is an annual census of every bank office in the country, taken every June 30, with each office's location, deposits, and service type.

**What we have.** Seven snapshots, 2018–2024 (`fdic/fdic_sod_2018.csv` … `fdic_sod_2024.csv`), 573,909 branch-year records in total. Key fields:

| Field | Meaning | Watch out for |
| --- | --- | --- |
| `UNINUMBR` | Durable office ID — the same branch keeps it across years | Read as **string**; this is the key for tracking branches over time |
| `BRSERTYP` | Service type code | We keep only `"11"` = full-service brick-and-mortar (the proposal's primary network) |
| `STCNTYBR` | County FIPS of the branch | String, zero-padded to 5 digits; this is our geographic anchor |
| `DEPSUMBR` | Branch deposits, in **thousands** of dollars | Basis for market HHI |
| `CSABR` / `MSABR` | Native CBSA codes | **Never used** — they follow each year's delineation and would mix vintages |

Full-service offices fell from 80,435 (2018) to 71,705 (2024) nationally, −10.9%.

**How we use it.** Annual branch stocks per market (county → CBSA sums), deposit shares per bank for HHI, and — paired with the history file below — the raw material for closure events.

## 2. FDIC structural history — the event log

**What it is.** Also from the FDIC: a dated log of structural changes to banking offices — openings, closings, mergers, relocations, name and charter changes — each with an effective date.

**What we have.** `fdic/fdic_history_2017_2025.csv`, 70,676 records: about 25,000 closings, 17,700 acquisition-absorptions, 10,700 openings, 7,250 relocations.

**How we use it.** SOD snapshots tell us *that* branch counts changed; the history file tells us *when and why*. The two do not perfectly reconcile (the sponsor's audit found a 14% gap), which is why candidate closure events must be validated against this file before any causal analysis.

## 3. CFPB Consumer Complaint Database — the outcome

**What it is.** The CFPB (Consumer Financial Protection Bureau) runs the federal complaint intake system for consumer financial products. When a consumer files a complaint about a bank, it lands here, with the product, issue, company, date, and the consumer's self-reported ZIP code.

**What we have.** `cfpb/cfpb_checking_savings_2018_2024.csv`: 236,840 unique complaints (after de-duplicating on `complaint_id`) filed 2018–2024 under the parent product "Checking or savings account" — the proposal's narrow primary outcome, chosen because these accounts depend most directly on physical branches. Annual volume grew from 21,207 (2018) to 52,650 (2024).

**Watch out for.**
- Geography is **ZIP only**, and 12.4% of complaints have a 3-digit-truncated or missing ZIP (suppressed for privacy in small-population areas). Missingness is not random — never impute.
- The complaint form was redesigned on **August 24, 2023**, changing the issue taxonomy — category trends are not comparable across that date.
- Coverage has a boundary: complaints about institutions generally under $10B in assets are referred to other regulators and never appear here.

## 4. Census CBSA delineation — the map

**What it is.** The Census Bureau's official definition of Core Based Statistical Areas — metropolitan and micropolitan areas, each a set of whole counties. This is our definition of a "market".

**What we have.** Two vintages in `census/`: **March 2020** (`cbsa_delineation_2020_03.xls` — the project's fixed map, header on row 3) and July 2023 (comparison only, never for analysis).

**Why it matters.** 251 counties changed CBSA membership between the two vintages. Freezing the March 2020 map for the entire panel is what makes branch-count changes comparable over time. Connecticut is excluded: it replaced counties with planning regions in 2022, breaking county codes mid-panel.

## 5. ACS 5-year — market characteristics

**What it is.** The American Community Survey is the Census Bureau's rolling household survey. The 5-year files pool five years of responses to produce reliable estimates for small geographies.

**What we have.** Four vintages, 2021–2024 (`acs/acs5_{year}_{TABLE}.dat`, pipe-delimited), eight tables: total population (B01003), under-18 population (B09001), internet subscriptions (B28002), median household income (B19013), median age (B01002), poverty status (B17001), vehicles available (B08201), educational attainment (B15003). Excel-friendly county/CBSA/state CSV splits live in `acs/csv/`.

**Watch out for.**
- **Vintage year ≠ measurement period**: `acs5_2021` measures 2017–2021. Neither 2021 nor 2024 vintage is a valid *pre-treatment* covariate for events inside the window — earlier vintages must be pulled via the Census API before modeling.
- CBSA summary-level prefixes differ by vintage (`310M600` in 2021–2022, `310M700` in 2023–2024) — another reason all geography goes through the fixed delineation file.
- `_E` columns are estimates, `_M` columns are margins of error — keep both.
- Consecutive 5-year vintages share four years of responses; never treat them as an annual time series.

## 6. HUD–USPS ZIP→county crosswalk — the bridge

**What it is.** HUD (Department of Housing and Urban Development) partners with the Postal Service to publish a quarterly crosswalk between ZIP codes and Census geographies — originally built to study housing, now the standard tool for converting ZIP-level data to counties.

**What we have.** All 28 quarterly files, 2018Q1–2024Q4 (`hud/hud_zip_county_{quarter}.csv`), ~54,000 ZIP-county pairs per quarter. The key field is `res_ratio`: the share of a ZIP's **residential** addresses falling in a given county.

**How we use it.** This removes the proposal's #1 blocker. Complaints are geocoded by ZIP; our markets are county-built CBSAs; ZIPs and counties do not nest. For each quarter, complaint counts by ZIP are distributed to counties using that same quarter's `res_ratio`, then summed into the fixed 2020 CBSAs. We require mass conservation (input ≈ output totals) and ledger anything unresolvable. Token-based API; the token is stored locally in `data/hud/.token` and must not be shared.

## 7. USDA Rural-Urban Continuum Codes — rural context

**What it is.** The USDA Economic Research Service's classification of all ~3,200 U.S. counties into nine metro/rural categories. One file: `usda/rural_urban_continuum_codes_2023.xlsx`. Used as a rural-context covariate and for the proposal's required description of non-CBSA America.

---

## How the pieces fit together

The target dataset is a single panel: **market (CBSA) × calendar quarter, 2018Q1–2024Q4**, 50 states + DC, Connecticut excluded, non-CBSA records bucketed separately. Each market-quarter row carries the branch stock (FDIC, quarterly reconstruction from snapshots + history), the complaint count (CFPB, HUD-allocated), the adult population denominator (ACS), and baseline covariates (ACS, RUCC, BLS unemployment once acquired). Every source enters through the same fixed 2020 map, with string identifiers end to end — that is what makes four team members' outputs joinable.

## Still to acquire

- **Pre-2019 ACS vintages** (e.g., 2014–2018) — needed as true pre-treatment covariates; requires a free Census API key.
- **BLS LAUS county unemployment** — public API verified working; requires a free BLS key.
- **FCC fixed broadband** — optional per proposal; comparability to be confirmed.
