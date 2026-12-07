# ACS Section — Presentation Script (Draft v1)
Covers deck pages 27–35. Approx. 5–6 minutes.

---

## Slide 1 — Section divider (p27): "Census ACS 5-year table-based summary files"

"The next dataset is the American Community Survey — the ACS. This is our third pillar: FDIC told us where branches closed, CFPB tells us what happened to complaints, and ACS tells us what kind of place each market is. It plays two roles in the design: it provides the control variables that make treated and untreated markets comparable, and it provides the population denominators for our outcome measure."

## Slide 2 — Data Sources and Structure (p28)

"Quick orientation on what we downloaded. The ACS is the Census Bureau's continuous national survey — it describes who lives in a place: income, poverty, age, education, internet access, vehicles.

We use the five-year estimates: each vintage pools five survey years, so even small counties have stable numbers. One important thing to remember — a vintage is a five-year window, not a single year. Vintage 2024 covers 2020 to 2024.

Our extract is a cube: eight selected tables, times four vintages, 2021 through 2024, times three geography levels — state, county, and CBSA. One row is one geographic unit; about 3,200 counties and 935 CBSAs per table. And every estimate cell comes paired with its margin of error — these are survey estimates, not exact counts."

## Slide 3 — The 8 Selected Tables (p29)

"Out of thousands of ACS tables, we selected exactly eight, and each one has a specific job. Two define our outcome denominators — total population and population under 18, which gives us the adult population. Four control for where banks choose to close — income, poverty, age, and vehicles. And two control for whether consumers can substitute to digital channels — internet subscriptions and education.

It's a minimal sufficient set: every table maps to a concrete threat to identification, and we deliberately did not take more."

## Slide 4 — Why We Use These Datasets (p30)

"Why do we need this at all? Because branch closures are not random. Banks systematically close more branches in poorer, older, less-connected markets. So if we compare closure markets to non-closure markets raw, a post-closure rise in complaints might just reflect the kind of places that lose branches — not the effect of the closures themselves.

ACS lets us balance the two groups — through matching, weighting, or regression adjustment — which is what makes the parallel-trends assumption behind our causal claim credible.

Second, more mechanical role: denominators. Complaint counts have to be expressed per capita — per ten thousand adults — otherwise large markets mechanically look worse."

## Slide 5 — Attribute Dictionary: File Structure (p31, the B01002 column table)

"Now a quick look inside the files, using the simplest of the eight tables — B01002, median age. Every ACS file has the same layout: a geography ID, then estimate–MOE pairs, then a clean join key we added.

So this file has eight columns: GEO_ID; the median age for the total population, with its margin of error; the same for males; the same for females; and finally county_fips, our five-digit join key. The E-M pairing is universal across all eight tables — every estimate carries its own sampling uncertainty. For the project we only use E001, the overall median age; the sex-specific cells stay in the file unused."

## Slide 6 — Attribute Dictionary: How the Cells Compose (p32)

"One subtle but important point about how cells relate to each other. The three cells in B01002 are the same statistic on different subpopulations — they are not parts of a sum. Look at the example row: total median age 37.4, male 36.6, female 38.2. Thirty-seven-four is not the average of the other two — medians simply do not compose. Each cell is computed independently from the microdata. And the same is true across geography: you can never average county medians into a market median.

By contrast, count cells do compose — in the poverty table, total equals below-poverty plus at-or-above-poverty.

The practical consequence: for median tables we take market-level values directly from the CBSA files; for count tables we aggregate counties and then compute ratios — like poverty rate equals E002 over E001."

## Slide 7 — Exploratory Data Analysis (p33, the 6-panel figure)

"Here are the county-level distributions of our six key covariates, from the 2024 vintage. Median household income centers around sixty-five thousand dollars, but ranges from sixteen to over one hundred eighty thousand. Poverty rate centers at thirteen percent, with a long right tail. About ten percent of households have no internet at the median county — but up to sixty percent in the worst-connected ones.

The headline from this slide is the dispersion: on every single dimension, counties differ enormously. That's actually good news for us — it means there's real variation to balance on, and real variation for heterogeneity analysis. The right-skewed tails, especially in poverty and vehicle access, also tell us we'll want to think about transformations or winsorizing before modeling."

## Slide 8 — Planned ACS Data Processing Pipeline (p34)

"The processing plan has four steps. First, filter geography: county is our build unit — because that's where the FDIC data lives — while the CBSA-level files are reserved for validation and for market-level medians.

Second, derive ratio covariates from the count cells: poverty rate, percent no internet, percent no vehicle, percent bachelor's and above, and adult population. We use ratios, not raw counts, because raw counts are just proxies for market size.

Third, aggregate counties to markets using the fixed March 2020 CBSA delineation — and validate the totals against the official CBSA-level files, so we know the mapping is right.

Fourth, merge everything into the market panel and run balance checks: treated versus untreated markets on every derived covariate. That balance table is the direct evidence that our comparison is fair."

## Slide 9 — Next Step: Vintage Discipline (p35)

"One open item to flag. Vintage is not a calendar year — vintage 2021 covers 2017 through 2021. That creates a discipline rule: for a closure event in year t, we can only use vintages whose five-year window ends before t. Otherwise post-treatment information leaks into our control variables — a classic bad-control problem.

Our current files start at vintage 2021, so events from 2022 onward are covered. But events in 2018 and 2019 need older vintages that this file format doesn't provide — that's our next step: pulling legacy ACS vintages through the Census API.

So, to summarize the section: ACS is clean, well-structured, and gives us exactly the covariates and denominators the causal design needs — with one vintage gap to close. Happy to take questions."

---

*Speaker notes (not presented):*
- *If asked about data quality: zero duplicates in all 64 files; one suppressed cell (De Baca County, NM, income, 2024 vintage); the Connecticut county recoding between vintages — same known break as FDIC, handled by excluding the 6 CT-containing CBSAs.*
- *If asked why 3 geography levels: county = build unit; CBSA = validation + market-level medians (medians can't be aggregated); state = context, nearly free.*
- *If asked why 4 vintages: time dimension + the pre-treatment vintage rule.*
