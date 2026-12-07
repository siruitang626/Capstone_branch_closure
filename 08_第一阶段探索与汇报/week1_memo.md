# Week 1 Memo — H3 Shallow EDA: Market Alternatives and Concentration

**Project:** Causal ML for the Digital Banking Transition (RBC Borealis × NYU CDS Capstone)
**Date:** October 1, 2026
**Scope:** This memo reports a first exploratory analysis of hypothesis H3 — the idea that complaints respond more strongly to branch closures in markets with fewer remaining alternatives, meaning lower branch density per adult or higher deposit concentration. Modules 6 and 7 extend the analysis to income and poverty, the stratifiers that hypothesis H4 will need. All figures and code live in `week1/`, with one script per module (see the reproducibility note at the end).

---

## 1. What this EDA is — and is not

This is a descriptive, correlational first look. Its goals are exactly the ones set for Week 1: get familiar with the public data, characterize the variation our hypothesis depends on, and judge whether a signal is plausible before committing to a design. It makes no causal claims. No closure events are formally defined, no comparison groups are constructed, and every correlation reported here is ecological — a starting point, not evidence.

## 2. Data and processing decisions

Our analysis draws on five public data sources, all processed under a single team-wide standard so that every member's outputs are mutually consistent.

The branch network comes from the FDIC Summary of Deposits, seven annual snapshots from 2018 to 2024, each a census of every U.S. banking office as of June 30. Because the proposal defines the primary network as full-service brick-and-mortar offices, we keep only records with `BRSERTYP = 11` and drop drive-through-only, online-only, and seasonal locations, which do not represent the physical access consumers lose when a branch closes.

All geography is frozen at the Census Bureau's March 2020 CBSA delineation. This matters more than it might seem: the CBSA codes native to the FDIC files change from year to year, and 251 county codes moved between the 2020 and 2023 delineations, so mixing vintages would manufacture false market-level branch losses. Connecticut is excluded entirely, because its 2022 switch from counties to planning regions changes FDIC county codes mid-panel and would create spurious stock losses; this follows the proposal exactly.

Consumer complaints come from the CFPB's public database, restricted to checking and savings sub-products filed between 2018 and 2024 — the proposal's narrow primary outcome. Because complaints are geocoded by ZIP code while our markets are CBSAs, we allocate complaints to counties with the HUD–USPS ZIP-to-county crosswalk, 28 quarterly files from 2018Q1 to 2024Q4 obtained through the HUD API, always using same-quarter residential-address ratios as weights and never imputing unresolved ZIPs.

Market characteristics come from the ACS 5-year files (vintages 2021 and 2024): total and under-18 population, whose difference gives our adult denominators, plus median household income and poverty rates. We use these only to characterize markets, not as pre-treatment covariates, since the 2017–2021 and 2020–2024 survey periods overlap the event window; earlier vintages will be pulled once Census API access is in place.

Two processing principles run through everything. First, only additive quantities are ever aggregated: branch counts and deposits sum exactly from county to CBSA, while county-level medians are never averaged into market medians. Second, every identifier — county FIPS, ZIP codes, office IDs — is carried as a string throughout, preserving leading zeros that a numeric cast would silently destroy.

## 3. Findings

### Module 1 — There is plenty of treatment variation (`m1_*.png`, `m1_top20_declining_markets.csv`)

The raw material for the study is abundant. Under the fixed 2020 geography, full-service branches in CBSA markets fell from 60,613 in 2018 to 53,831 in 2024. Of the 822 markets, 547 — two in three — lost at least 5% of their branch stock over the window, and 395 lost at least 10%, with a long left tail of severe retrenchment. One caveat: these are annual changes in branch stocks, not yet validated closure events; relocations and administrative changes are still mixed in, and the proposal's own audit found a 14% reconciliation gap between stock changes and recorded openings minus closings.

### Module 2 — Branch availability varies ten-fold, and "few alternatives" is not an edge case (`m2_*.png`, `m2_market_branch_density.csv`)

Branches per 10,000 adults range from 0.2 to 15.4 across markets in 2024, with a median of 2.9. The lowest-availability tercile is still home to roughly 125 million adults, so the group H3 predicts will respond most is a large share of the country, not a tail curiosity. One unexpected and useful pattern: micropolitan markets actually have *higher* branch density per adult than metropolitan ones (median 3.59 versus 2.72). Low availability is primarily a phenomenon within large metro markets, which means the H3 availability variable and the urban–rural variable tell different stories and should not be conflated.

### Module 3 — Deposit concentration is widespread, and it is not the same thing as branch scarcity (`m3_*.png`, `m3_market_hhi.csv`)

Median market HHI in 2024 is 1,927, and 27.4% of markets exceed 2,500, the DOJ/FTC threshold for a highly concentrated market; a handful of small markets are near-monopolies with HHI approaching 10,000. The correlation between HHI and branch density is only −0.14, so the two moderators measure different constructs — physical availability versus competitive structure — and both can enter the heterogeneity model without serious collinearity. A reminder from the proposal: `DEPSUMBR` records branch deposits, not customer counts, so HHI is a proxy for alternatives rather than a direct measure.

### Module 4 — State-level signal check: no signal, and that is the point (`m4_*.png`, `m4_state_signal.csv`)

At the state level, the correlation between branch-stock change from 2018 to 2024 and the growth in checking and savings complaints per 100,000 adults is only 0.17, after excluding North Dakota and Puerto Rico, whose tiny 2018 complaint bases make growth rates meaningless. The reason is simple: complaints exploded in every state (median growth +200%) while branch counts fell only modestly, so the national common trend swamps any cross-sectional relationship. An ecological state-level correlation would have misled us in either direction, and that is concrete motivation for the proposal's market-level, comparison-group design.

### Module 5 — CBSA-level correlational check: signal appears on the availability margin (`h3_c*.png`, `h3_correlation_dataset.csv`, `h3_exclusion_ledger.csv`)

This module upgrades Module 4 using the newly acquired HUD crosswalks, allocating complaints from ZIP codes to counties to CBSAs with same-quarter residential weights, separately for 2018 and 2024. Data quality held up well: allocation mass was conserved to within 0.09%, only 43 complaint ZIPs failed to resolve, and the 9,542 complaints with non-standard ZIPs were counted but never imputed. Across the 822 markets, the overall relationship is weak but points the right way: a correlation of −0.06, and a slope implying 2.7 extra complaints per 100,000 adults (standard error 1.7) for a hypothetical 100% branch decline.

The H3 pattern emerges clearly once we split markets by their 2018 baseline availability. In the lowest-availability tercile, the slope is −6.4 (se 2.7) and average complaint growth is 6.2 per 100,000 adults; in the middle tercile the slope is −1.5 (se 2.5) with growth of 4.3; and in the highest-availability tercile the slope flips to +6.4 (se 3.4) with growth of only 3.0. Markets with the fewest pre-existing alternatives show both the strongest contraction–complaint association and the largest complaint growth — exactly the shape H3 predicts. The same split by baseline HHI, however, shows nothing: the high-HHI slope (−1.7, se 2.0) and the low-HHI slope (−3.9, se 2.9) are within noise of each other. Our verdict is that the correlational check passes on the availability margin, which earns availability its place as H3's priority moderator, while the concentration margin must wait for cleaner event-based variation.

### Module 6 — Covariate landscape: income, poverty, and entangled moderators (`cov_*.png`, `covariate_landscape.csv`, `cov_extreme_markets.csv`)

This module takes a first step toward H4 by adding income and poverty (ACS vintage 2021) to the market table, alongside density and HHI re-measured at the 2018 baseline. The variation is ample: median household income spans $44,000 to $72,000 between the 10th and 90th percentile markets, and poverty rates run from 4.2% to 56.9%.

Three relationships matter for the design. First, income and poverty correlate at −0.80, so they are redundant and we should stratify on one, not both. Second, poverty correlates with HHI at +0.39: poorer markets are more concentrated, which means single-variable splits on HHI are confounded by income — a plausible explanation for why Module 5's crude HHI split was uninformative — and the moderators must enter the model jointly. Third, income correlates with branch density at only 0.05, making availability the one near-independent dimension and reinforcing its priority from Module 5. Finally, a practical warning: the poorest, most concentrated, and sparsest markets are largely the same places, and they are mostly in Puerto Rico. Since Puerto Rico is excluded from the main analysis under the team standard, tercile cut points must be computed after that exclusion, or the tails will set the thresholds.

### Module 7 — Cross-group check: income × branch loss (`h3_cross_income_loss.png`, `h3_cross_groups.csv`, `h3_cross_gaps.csv`)

The last module runs the first two-way split: complaint growth by income tercile crossed with branch loss, where high loss means a decline of at least 5% of branch stock. Following Module 6's rule, the 12 Puerto Rico CBSAs are excluded before cutting income terciles, leaving 810 markets with cut points at roughly $53,000 and $61,600.

Two patterns emerge. The strong one is a trap: high-income markets show much larger complaint growth overall (+2.65 per 100,000 adults relative to low-income markets, t = 3.15), almost surely because wealthier consumers are more familiar with complaint channels and more digitally engaged — a compositional difference, not a causal effect. The lesson is that comparing raw complaint levels across income groups would mislead; only the gap between high-loss and low-loss markets within an income group is meaningful. That gap shows H4's predicted shape, though within noise: high-loss markets gained +0.74 more complaints than low-loss markets in the low-income tercile (t = 1.12), +1.03 in the mid-income tercile (t = 1.61), and −0.31 in the high-income tercile (t = −0.34). The poorer the market, the stronger the loss–complaint association. Our verdict: directional support for the income-moderation margin, but no statistical resolution — weaker than Module 5's availability pattern. Income stratification earns its place in the event-study design, but this margin must be re-tested on event-level variation.

## 4. Limitations

Four caveats apply throughout. First, we have no validated events yet: annual stock changes are screening candidates, not closure episodes, and quarterly reconstruction plus stratified event validation against FDIC history must happen before any estimation. Second, our covariates are post-period: ACS 2024 was used only for landscape characterization, and ACS 2021 for denominators and stratifiers, but neither is a valid pre-treatment measurement — earlier vintages are required before matching or modeling. Third, Modules 4 through 7 are ecological and correlational, with no timing alignment and no controls over a window that straddles the pandemic; they judge signal direction and prioritize moderators, nothing more. Fourth, Connecticut and non-CBSA areas are excluded here, and the proposal's required separate description of non-CBSA America remains open — those records are bucketed, not dropped (roughly 19,600 branches in 2018 and 838 allocated complaints).

## 5. Next steps, into the Week 1–3 pilot

The immediate priority is to extend the Module 5 allocation from two years to the full 28-quarter market-by-quarter complaint panel, with an explicit distinction between true zeros and missing data. In parallel, we will reconstruct quarterly branch stocks from the SOD snapshots plus the FDIC structural history and validate a stratified sample of candidate closure events. On the data side, we still need Census and BLS API keys to pull pre-event ACS vintages and county unemployment. Finally, on the design side, the availability tercile goes into the event study as H3's priority moderator, with HHI and income entered jointly rather than as separate single-variable splits, H4 stratifying on income or poverty but not both, and the provisional event threshold locked from branch-change distributions before anyone inspects outcomes.

---

*Reproducibility: `python3 week1/eda_h3.py` rebuilds Modules 1–4; `python3 week1/h3_correlation.py` rebuilds Module 5; `python3 week1/explore_covariates.py` rebuilds Module 6; `python3 week1/h3_cross_groups.py` rebuilds Module 7. Source acquisition scripts are in `scripts/`; the data manifest is `data/README.md`; the team processing standard is `week1/team_data_processing_prompt.md`.*
