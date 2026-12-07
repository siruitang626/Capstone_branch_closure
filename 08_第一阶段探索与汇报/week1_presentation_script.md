# Week 1 Presentation Script — Data Processing & H3 First Look
**~6 minutes | speaker notes for the Monday check-in**

---

## Opening (30 seconds)

[Slide 1: title — "Week 1: Data Foundation and a First Look at H3"]

Our project asks whether bank branch closures change how intensely consumers complain, at the market level, from 2018 to 2024. This week, our job was to build the data foundation and run the first exploratory checks. I'll cover three things: how we process the data and why, what is still unsolved on the data side, and what a first simple analysis of H3 — the market-alternatives hypothesis — shows so far.

## Part 1 — How we process the data (2.5 minutes)

[Slide 2: five data sources — FDIC, CFPB, Census delineation, HUD, ACS]

We work with five public data sources: FDIC branch snapshots and structural history, CFPB complaints, the Census CBSA delineation, the HUD ZIP-to-county crosswalk, and the ACS for market characteristics. All processing follows one team-wide standard, so that all four members' outputs can be joined together. The rules fall into three buckets, and each bucket exists for a concrete reason.

**Bucket one: format traps — places where the computer silently destroys data.**
The best example: identifiers. County FIPS codes look like "01001". If you let pandas read them as integers, the leading zero disappears, and every join against another file silently fails. So every identifier — county FIPS, ZIP codes, office IDs, complaint IDs — is read as a string and zero-padded, and we print the match rate of every single join. If a match rate drops below 95 percent, we stop. Silent row loss is treated as a failure, not a nuisance.

**Bucket two: design decisions that come straight from the proposal.**
Three examples. First, we keep only full-service brick-and-mortar branches — service type 11 — because that is the network the proposal defines; a drive-through-only location closing is not the same loss of access. Second, all geography is frozen at the March 2020 CBSA delineation. Between the 2020 and 2023 delineations, 251 counties changed CBSA membership — if we used each year's native codes, county re-assignments would manufacture fake branch losses in the panel. Third, Connecticut is excluded entirely, because its 2022 switch from counties to planning regions changes county codes mid-panel. That one comes from the proposal directly.

**Bucket three: statistical correctness.**
Two examples. We only aggregate additive quantities — branch counts and deposits sum exactly from county to CBSA, but we never average county medians into a market median, because the median of medians is not the median. And we distinguish true zeros from missing data in the panel: a market-quarter with no complaints is a real zero, not a missing cell, so we complete the market-quarter grid explicitly.

[Slide 3: the HUD crosswalk bridge diagram — ZIP → county → CBSA]

One processing step deserves its own slide, because it removes what the proposal calls the number-one blocker. CFPB complaints are geocoded by ZIP code, but our markets are CBSAs, which are built from counties — and ZIPs and counties do not nest. The bridge is the HUD–USPS crosswalk, 28 quarterly files, which tells us what share of each ZIP's residential addresses sits in each county. We allocate complaints using the residential ratio from the *same quarter* the complaint was filed, and we require mass conservation: total complaints before and after allocation must match within rounding. In our test run, allocation conserved 99.9 percent of mass — only 43 complaint ZIPs failed to resolve, and they are recorded in an exclusion ledger, never silently dropped.

## Part 2 — What is still unsolved (1.5 minutes)

[Slide 4: open items list]

Five items are still open, and we want to be transparent about them.

First, **we do not yet have validated closure events**. What we have are annual changes in branch stocks, which mix true closures with relocations and administrative changes — the sponsor's audit found a 14 percent reconciliation gap between stock changes and recorded openings minus closings. The fix is scheduled: reconstruct quarterly stocks using the FDIC structural history file, then hand-validate a stratified sample of candidate events.

Second, **our covariates are not yet pre-treatment**. The ACS vintages we have — 2021 and 2024 — cover survey periods 2017–2021 and 2020–2024, which overlap the event window. Using them as "pre-event" characteristics would leak post-treatment information into the model. We need a Census API key to pull the 2014–2018 vintage. Same story for county unemployment from BLS — the public API works, we just need to register the free key.

Third, **the complaint panel is only built for two years** — 2018 and 2024. The full 28-quarter market-by-quarter panel is the immediate next build.

Fourth, **CFPB coverage itself has a boundary**: complaints about smaller banks, generally under ten billion dollars in assets, get referred to other regulators and never appear in the database. For the coverage-aligned sensitivity analysis we will need a company-to-bank-family concordance. Not yet built.

Fifth, two smaller flags: the CFPB complaint form was revised on August 24, 2023, so issue-level categories are not comparable across that date; and non-CBSA rural America is currently bucketed but not yet described separately, which the proposal requires.

## Part 3 — H3: what we test, how, and what we found (1.5 minutes)

[Slide 5: h3_c2_moderated_slopes.png]

**What we test.** H3 says the complaint response to branch closures should be larger in markets with fewer remaining alternatives. We measure "fewer alternatives" two ways: branches per adult — physical availability — and deposit-based HHI — market concentration.

**How we test it.** For each of our 822 markets, we take the change in branch stock from 2018 to 2024 and the change in complaints per 100,000 adults, with complaints allocated from ZIP to market through the HUD crosswalk. Then we ask: is the contraction–complaint relationship stronger where alternatives were scarce *before* the closures? Two quick pre-checks: the variation is ample — two-thirds of markets lost at least 5 percent of their branches — and a naive state-level version of this test shows nothing, a correlation of 0.17, because a common national complaint trend swamps it. That is why the test has to run at the market level.

**What we found.** On the availability margin, a clean monotone gradient: the contraction–complaint slope is minus 6.4 in the lowest-availability tercile, minus 1.5 in the middle, and *plus* 6.4 in the highest. The fewer alternatives a market had, the stronger the link between branch decline and complaint growth — exactly the shape H3 predicts, and the lowest-availability markets also show the largest complaint growth overall. On the concentration margin, nothing: the high-HHI and low-HHI slopes are within noise of each other.

Our verdict: availability becomes the priority moderator going into the event-study design; concentration stays on the table but waits for cleaner, event-level variation. And everything here is pre-causal — a seven-year window straddling the pandemic, no timing alignment, no controls.

## Closing — next steps (30 seconds)

[Slide 6: next steps]

Next up: build the full 28-quarter complaint panel, reconstruct quarterly branch stocks and validate a sample of closure events, register the Census and BLS API keys for pre-treatment covariates, and lock the provisional event threshold *before* anyone looks at outcomes. Happy to take questions.

---

## Q&A backup (not presented unless asked)

- **Why exclude Connecticut?** It replaced counties with planning regions in 2022; FDIC county codes change mid-panel and a naive join manufactures false branch losses. The proposal instructs the exclusion.
- **Why freeze geography at March 2020?** 251 counties changed CBSA membership between the 2020 and 2023 delineations; mixing vintages creates fake market-level losses.
- **Why not impute missing ZIPs?** CFPB suppresses ZIP detail in small-population areas, so missingness is not random; imputing would fabricate geography.
- **Why does the state-level analysis show nothing?** A common national trend — complaints roughly tripled everywhere — swamps any cross-sectional relationship. That is the concrete motivation for the market-level, comparison-group design.
- **Why no signal on the HHI margin?** Two reasons on the table: stock-change correlations over seven years are noisy, and concentration is entangled with other market traits like poverty, so single-variable splits are confounded. The event-study design with joint controls is the right tool for it.
