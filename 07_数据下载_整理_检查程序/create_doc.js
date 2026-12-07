import fs from "node:fs";
import path from "node:path";
import {
  AlignmentType, Document, Footer, Header, HeadingLevel, Packer, PageNumber,
  Paragraph, TextRun, convertInchesToTwip, ImportedXmlComponent,
  ShadingType, Table, TableRow, TableCell, WidthType,
} from "docx";

const outputPath = process.argv[2];
if (!outputPath) throw new Error("Usage: node create.js /absolute/path/output.docx");
const T = String.raw;

const font = { ascii: "Times New Roman", hAnsi: "Times New Roman", cs: "Times New Roman", eastAsia: "SimSun" };
const run = (text, options = {}) => new TextRun({ text, font, size: 22, ...options });
const para = (children, options = {}) => new Paragraph({
  spacing: { after: 140, line: 300 },
  ...options,
  children: Array.isArray(children) ? children : [children],
});
const p = (text) => para(run(text), { indent: { firstLine: convertInchesToTwip(0.3) } });
const pm = (runs) => para(runs, { indent: { firstLine: convertInchesToTwip(0.3) } });
const h1 = (text) => para(run(text, { bold: true, size: 30, color: "1F3864" }),
  { heading: HeadingLevel.HEADING_1, spacing: { before: 320, after: 160 } });
const h2 = (text) => para(run(text, { bold: true, size: 25, color: "2E5395" }),
  { heading: HeadingLevel.HEADING_2, spacing: { before: 240, after: 120 } });
const h3 = (text) => para(run(text, { bold: true, size: 22, color: "3B3B3B" }),
  { heading: HeadingLevel.HEADING_3, spacing: { before: 200, after: 100 } });

const xmlEscape = (v) => String(v)
  .replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;");
const toc = (entries) => {
  const cached = entries.map(({ title, level, page }) => {
    const indent = Math.max(0, level - 1) * 360;
    return `<w:p><w:pPr><w:pStyle w:val="TOC${level}"/>
      <w:tabs><w:tab w:val="right" w:leader="dot" w:pos="9000"/></w:tabs>
      <w:ind w:left="${indent}"/></w:pPr>
      <w:r><w:t>${xmlEscape(title)}</w:t></w:r><w:r><w:tab/></w:r><w:r><w:t>${page}</w:t></w:r></w:p>`;
  }).join("");
  return ImportedXmlComponent.fromXmlString(`<w:sdt xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
    <w:sdtPr><w:alias w:val="Table of Contents"/></w:sdtPr>
    <w:sdtContent>
      <w:p><w:r><w:fldChar w:fldCharType="begin" w:dirty="true"/>
        <w:instrText xml:space="preserve"> TOC \\o &quot;1-2&quot; \\h \\z \\u </w:instrText>
        <w:fldChar w:fldCharType="separate"/></w:r></w:p>
      ${cached}
      <w:p><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>
    </w:sdtContent>
  </w:sdt>`).root[0];
};

const cell = (text, options = {}) => new TableCell({
  children: [para(run(text, options.bold ? { bold: true } : {}), { spacing: { after: 40, line: 260 } })],
  margins: { top: 100, bottom: 100, left: 110, right: 110 },
  ...options,
});
const makeTable = (widths, header, rows) => new Table({
  width: { size: widths.reduce((a, b) => a + b, 0), type: WidthType.DXA },
  columnWidths: widths,
  rows: [
    new TableRow({ tableHeader: true, children: header.map((t, i) =>
      cell(t, { bold: true, shading: { type: ShadingType.CLEAR, fill: "EEF3F6" },
        width: { size: widths[i], type: WidthType.DXA } })) }),
    ...rows.map((r) => new TableRow({ children: r.map((t, i) =>
      cell(t, { width: { size: widths[i], type: WidthType.DXA } })) })),
  ],
});

// ---------------- hypotheses ----------------
const hypotheses = [
  {
    id: "H1", name: "Average complaint response to retrenchment",
    text: T`Markets that experience a qualifying single-quarter contraction in full-service physical branches (a candidate threshold: net loss of at least 2 offices and at least 5% of the prior quarter's stock) exhibit a post-event increase in published checking and savings complaint intensity per 100,000 baseline adults, relative to matched never-treated or not-yet-treated comparison markets.`,
    why: T`Branches remain a service channel for complex or failed transactions; the Federal Reserve's rural listening sessions report that technology mitigates but does not fully replace in-person access [24]. Nationally, checking/savings complaints rose from 21,207 (2018) to 52,650 (2024) while full-service branches fell 10.9%, so only a market-level design can separate a common trend from a treatment effect.`,
    test: T`Staggered-adoption difference-in-differences (Callaway–Sant'Anna group-time ATT) on the market-quarter panel; primary contrast q-4..q-1 vs q+1..q+4, omitting the event quarter.`,
  },
  {
    id: "H2", name: "Digital readiness substitutes for physical access",
    text: T`The post-closure complaint response is smaller in markets with higher pre-event household Internet and broadband subscription rates, conditional on income and demographics.`,
    why: T`Digital banking is the natural substitute channel; the FDIC household survey documents rapid growth in online/mobile banking as the primary access channel (urban 35.9% to 54.9% between 2013 and 2019; rural 26.1% to 40.4%) [26]. The Fed Main Street report warns the substitution is incomplete where broadband is unreliable or digital literacy is low [24].`,
    test: T`Interact cohort-time treatment indicators with baseline ACS B28002 subscription shares (vintage ending before the event); a DiD-compatible causal-ML heterogeneity model is a secondary step.`,
  },
  {
    id: "H3", name: "Remaining alternatives and market concentration moderate the response",
    text: T`The complaint response is larger in markets with fewer remaining branch alternatives: lower pre-event branches per adult, higher deposit-based concentration (HHI), or where the event creates a tract-level banking desert.`,
    why: T`An urban closure with many nearby alternatives should be easier to absorb than a closure in a sparse market; the Fed Philadelphia report finds new banking deserts disproportionately in low-income and majority-Black tracts [23]. Branch deposits (DEPSUMBR) allow a market-level HHI from the SOD files.`,
    test: T`Predefined subgroup splits (terciles of branches per 100k adults; HHI above/below median) plus interaction models; banking-desert creation as an alternative treatment definition in sensitivity analysis.`,
  },
  {
    id: "H4", name: "Socioeconomic vulnerability amplifies the response",
    text: T`Post-closure complaint increases are larger in markets with older median age, lower median household income, higher poverty rates, lower bachelor's-degree attainment, lower vehicle availability, and nonmetropolitan or rural status.`,
    why: T`These are precisely the populations the Federal Reserve identifies as most dependent on teller-based banking and least able to substitute digitally [23][24]. ACS tables B01002, B19013, B17001, B15003, B08201 and USDA Rural-Urban Continuum Codes provide the moderators.`,
    test: T`Prespecified subgroups and transparent interactions first; one DiD-compatible flexible learner only if power analysis supports it (per sponsor feasibility gates).`,
  },
  {
    id: "H5", name: "Submission-channel mix shifts toward digital channels",
    text: T`After a retrenchment event, the share of complaints submitted via web (relative to phone and postal mail) rises in treated markets compared with controls.`,
    why: T`Channel mix is a structured proxy for forced digital substitution. In our extract, 67.3% of checking/savings complaints arrive via the web, 19.0% by referral and 9.9% by phone — leaving room to detect compositional shifts. This is a diagnostic outcome: its denominator may itself respond to treatment.`,
    test: T`Repeat the event-study design on the web-share outcome; label as exploratory with multiplicity control.`,
  },
  {
    id: "H6", name: "The friction mix shifts toward account-access problems",
    text: T`Post-event growth is concentrated in access-related issues (managing an account, opening/closing an account) rather than in funds-availability or fee-related categories.`,
    why: T`Losing a branch most directly impairs cash access, deposits, in-person problem resolution and account transitions; in our extract, "Managing an account" (142,528) and "Closing an account" (31,273) dominate the issue taxonomy.`,
    test: T`Event studies on documented issue-group counts; comparability across the August 24, 2023 CFPB form revision must be checked before interpreting category trends; category results are secondary with multiplicity control.`,
  },
  {
    id: "H7", name: "Substitution toward non-bank providers",
    text: T`Treated markets show post-event growth in complaints naming financial-technology providers and credit unions relative to large banks, consistent with provider substitution after branch loss.`,
    why: T`The Fed Main Street report documents shifts toward prepaid cards and other nonbank providers after closures [24]; the CFPB company field plus a dated company-to-bank-family concordance makes this testable.`,
    test: T`Coverage-aligned event studies by provider family; unresolved company mappings documented and retained as an explicit category.`,
  },
  {
    id: "H8", name: "Dynamics: immediate onset with partial decay",
    text: T`The complaint response rises within the first post-event quarters and partially decays as households adapt or switch providers; anticipation effects may appear before the event quarter when closures are announced.`,
    why: T`Adaptation to digital channels and provider switching take time; event-time profiles (q+1 through q+4 and, optionally, beyond) distinguish transitory disruption from persistent harm.`,
    test: T`Event-time ATT estimates with confidence intervals; audit pre-event quarters for anticipation using earlier baseline windows where justified.`,
  },
  {
    id: "H9", name: "Pandemic-cohort events differ",
    text: T`Events in the prespecified pandemic cohort (2020Q1-2021Q4), and events whose pre- or post-windows overlap the pandemic, show systematically different dynamics than non-pandemic cohorts.`,
    why: T`The pandemic simultaneously accelerated branch closures (the closure pace roughly doubled) and digital adoption [23][25], contaminating both treatment timing and the outcome trend.`,
    test: T`Report pandemic cohorts separately; exclude events whose windows overlap the pandemic in sensitivity analysis (excluding only event dates is insufficient).`,
  },
  {
    id: "H10", name: "Merger-related closures differ from cost-driven closures",
    text: T`Closures coinciding with merger/consolidation events in FDIC structural history generate a distinct complaint signature (account migration and conversion friction) compared with closures without an associated structural event.`,
    why: T`Mergers trigger account conversions and service disruptions beyond pure access loss; FDIC history change codes allow classification of the 16,000+ dated closing records in the audit universe.`,
    test: T`Split the event register by history-derived event type; merger events are also an optional instrumental-variables extension flagged by the sponsor (with caveats).`,
  },
  {
    id: "H11", name: "Selection into closure is systematic (design hypothesis)",
    text: T`Treated markets differ from comparison markets in pre-event deposit trends, population trends, complaint levels and digital readiness; closures are strategic decisions, not random shocks.`,
    why: T`Banks close branches where foot traffic and deposit growth are weakest [23][25]. If selection on levels and trends is strong, conditional parallel trends will fail without matching or weighting, and naive two-way fixed effects will be biased [3].`,
    test: T`Pre-event balance tables, standardized mean differences below 0.10 after weighting, pre-trend plots with effect-size bounds, and sensitivity analysis for trend violations [5][6].`,
  },
  {
    id: "H12", name: "Complaint measurement understates harm in small markets",
    text: T`Because CFPB suppresses ZIP detail in low-population areas and refers small-institution complaints to other regulators, measured complaint responses are attenuated in small and rural markets; observed heterogeneity partly reflects disclosure rules rather than behavior.`,
    why: T`In our US extract only 87.6% of records carry a five-digit ZIP; suppression is population-linked and therefore non-random. CFPB coverage generally excludes depository institutions below $10B in assets.`,
    test: T`Report ZIP-format retention and coverage rates by market size; state-level sensitivity retaining coarse-geography records; coverage-aligned sample restricting both events and complaints to mapped covered institutions.`,
  },
];

// ---------------- literature content ----------------
const lit41 = [
  T`The canonical two-way fixed-effects (TWFE) event-study estimator is biased under staggered adoption when treatment effects vary across cohorts or over event time, because already-treated units serve as controls in "forbidden comparisons" [3]. The modern replacement estimates cohort- and time-specific average treatment effects on the treated, ATT(g,t), and aggregates them: Callaway and Sant'Anna (2021) define group-time ATTs using never-treated or not-yet-treated controls with matching, inverse-probability weighting or doubly robust estimation [1]; Sun and Abraham (2021) propose an interaction-weighted event-study estimator [4]. Sant'Anna and Zhao (2020) provide doubly robust DiD estimators that combine outcome regression and propensity weighting and remain consistent if either nuisance is correct [2].`,
  T`Identification rests on conditional parallel trends, which cannot be proven. Roth, Sant'Anna, Bilinski and Poe (2023) synthesize diagnostics and recommend honest assessment of pre-trends rather than binary pre-tests [5]; Rambachan and Roth (2023) provide sensitivity bounds on post-treatment violations of parallel trends, reporting confidence sets that are robust to bounded trend deviations [6]. These tools map directly onto the sponsor's requirements: pre-trend plots with effect-size bounds, placebo dates, and clearly labelled downgrades to association when identification cannot be defended.`,
];
const lit42 = [
  T`For heterogeneous effects, the foundational methods are causal forests (Wager and Athey 2018), which estimate conditional average treatment effects (CATE) with honest sample splitting and valid pointwise inference [7], and double/debiased machine learning (Chernozhukov et al. 2018), which orthogonalizes the target parameter against ML-estimated nuisance functions using cross-fitting [8]. Kennedy (2020) derives an optimal doubly robust learner for CATE that regresses a pseudo-outcome on covariates [9]. For evaluating heterogeneity claims, generic ML inference — best-linear-predictor of the CATE, calibrated group effects (GATES) and classification analysis — provides held-out validation without ground-truth individual effects [10].`,
  T`Standard CATE learners assume selection on observables and do not inherit parallel-trends identification. Two recent lines close this gap for exactly the design proposed here. Hatamyar, Kreif, Rocha and Huber (2023) develop a doubly robust R-learner for covariate-conditional group-time effects under staggered adoption, keeping the Callaway–Sant'Anna comparison structure while allowing ML nuisance models [11]. A 2026 working paper proposes a fixed-effects causal forest for staggered adoption: within each (g,t) block, outcomes and treatment are residualized on unit and period fixed effects inside tree nodes, and honest trees split on covariate heterogeneity; in Monte Carlo benchmarks it stays unbiased where TWFE and pooled forests inherit forbidden-comparison bias, and it outperforms other forest-based estimators on the conditional surface [12]. Practical guidance converges on: cross-fitted nuisances, whole markets kept in the same fold, fixed post-event horizons, and held-out grouped-effect calibration rather than per-unit effect claims.`,
];
const lit43 = [
  T`A fast-growing literature evaluates whether LLMs can themselves perform causal reasoning. Kiciman et al. (2023) report that GPT-class models match or exceed existing algorithms on several causal benchmarks, including pairwise causal discovery and counterfactual reasoning [13]. Subsequent benchmarks qualify this: CLadder (Jin et al. 2023, NeurIPS) tests all rungs of Pearl's ladder with 10k+ formal questions and finds vanilla models weak, with a causality-inspired chain-of-thought prompt (CausalCoT) improving GPT-4 by about 8 points [14]; CORR2CAUSE (Jin et al. 2024, ICLR) shows LLMs perform near random at inferring causation from correlation statements [15]; Zečević et al. (2023) argue LLMs are "causal parrots" that recite embedded causal knowledge rather than reason [16]. CaLM (Chen et al. 2024) systematizes evaluation across 9 prompting strategies and multiple causal tasks [17]. Newer benchmarks push toward end-to-end research capability: CausalBench (graph discovery across 15 real datasets, 5-109 nodes) [18], CauSciBench (full pipelines from variable selection to interpretation, with real/synthetic hybrid data) [19], and EconCausal, which tests sign prediction for causal claims extracted from economics journals and documents ideologically asymmetric errors [20].`,
  T`A second line uses LLMs as surrogate domain experts for causal discovery. A 2025 IJCAI survey organizes three roles: direct evaluation of candidate edges from variable names and context; prior-knowledge augmentation of statistical causal-discovery algorithms; and post-hoc refinement of statistically estimated graphs [21]. Hybrid systems outperform either component alone: Ban et al. (2023) combine LLM priors with data-driven search [22]; Jiralerspong et al. (2024) traverse variable pairs with breadth-first search, cutting complexity from O(n^2) to O(n) while improving accuracy when observational statistics are added [23]. Two comprehensive 2025 surveys (Ma 2025; Liu et al. 2025) map prompting, fine-tuning, knowledge augmentation and tool-combination strategies, plus agentic systems such as Causal-Copilot and LLM4Causal that automate parts of the inference pipeline [27][28].`,
  T`A third line, most relevant to an econometrics capstone, treats LLM output as data. Ludwig and Mullainathan (2025, NBER w33344) develop an applied econometric framework: LLM outputs are valid for prediction problems under a no-training-leakage condition (prefer open-weight models with documented training data, or time-stamped weights), while using LLM labels for estimation requires validation data and explicit measurement-error correction — otherwise downstream parameter estimates can be distorted in size, significance and even sign [29]. Applied to this project, the guidance is concrete: LLMs may assist taxonomy mapping, event-register auditing, hypothesis generation and code review, but any LLM-produced label (e.g., classifying complaint issues or event types) must be validated on a human-audited benchmark sample before entering the panel, and the causal estimates themselves must come from the numeric design, not from the LLM.`,
];
const lit44 = [
  T`Domain evidence motivates the hypotheses. The Federal Reserve Bank of Philadelphia (2024) documents a 5.6% national branch decline from 2019 to 2023, with losses of 5.9% in low- and moderate-income tracts versus 5.4% in higher-income tracts, and banking deserts growing at 10.1% in majority-Black tracts versus 6.4% nationally [23]. The Federal Reserve Board (2019) reports that technology mitigates closure impacts but cannot meet all needs, citing unreliable broadband, limited digital offerings and low digital literacy among older adults [24]. The FDIC household survey tracks the shift to online/mobile banking as the primary channel [26]. Industry and advocacy sources disagree on welfare consequences: closure pace roughly doubled during the pandemic [25], while banking-industry analyses argue average distance to branches and unbanked rates have been stable [30]. A working line in finance distinguishes technology-driven closures (consumers migrate online) from rate-driven closures (true market exit), hypothesizing different unbanked responses [31]. What is missing in this literature is a market-level causal estimate on a revealed friction outcome — precisely the gap this project fills with CFPB complaints.`,
];

// ---------------- document ----------------
const children = [];

// Title page block
children.push(para(run("Testable Hypotheses and Literature Review", { bold: true, size: 44, color: "1F3864" }),
  { alignment: AlignmentType.CENTER, spacing: { before: 600, after: 160 } }));
children.push(para(run("Causal ML for the Digital Banking Transition: Learning Consumer Response to Bank Branch Closures", { size: 28, color: "2E5395" }),
  { alignment: AlignmentType.CENTER, spacing: { after: 160 } }));
children.push(para(run("RBC Borealis x NYU Center for Data Science Capstone — Working Document", { size: 22, italics: true }),
  { alignment: AlignmentType.CENTER, spacing: { after: 80 } }));
children.push(para(run("Prepared October 1, 2026. Based exclusively on public U.S. data and published literature. Citations refer to the numbered reference list in Section 7.", { size: 20, color: "595959" }),
  { alignment: AlignmentType.CENTER, spacing: { after: 400 } }));

children.push(para(run("Contents", { bold: true, size: 26 }), { spacing: { before: 240, after: 120 } }));
children.push(toc([
  { title: "1. Introduction and Scope", level: 1, page: 2 },
  { title: "2. Public Data Assembled", level: 1, page: 2 },
  { title: "3. Testable Hypotheses", level: 1, page: 3 },
  { title: "4. Literature Review: Causal Inference and Machine Learning", level: 1, page: 7 },
  { title: "4.1 Identification with staggered treatment timing", level: 2, page: 7 },
  { title: "4.2 Causal machine learning for heterogeneous effects", level: 2, page: 8 },
  { title: "4.3 Large language models and causal inference", level: 2, page: 8 },
  { title: "4.4 Domain evidence on branch closures and digital banking", level: 2, page: 9 },
  { title: "5. From Hypotheses to Estimators: Design Implications", level: 1, page: 10 },
  { title: "6. Data Status and Remaining Acquisition Work", level: 1, page: 11 },
  { title: "7. References", level: 1, page: 12 },
]));

// 1. Introduction
children.push(h1("1. Introduction and Scope"));
children.push(p(T`This document collects (a) the hypotheses that can be posed and tested with the public data assembled for the capstone, and (b) a structured review of the causal-inference and causal machine-learning literature, including the rapidly growing body of work connecting large language models (LLMs) to causal analysis. It accompanies the downloaded data package in the project workspace (data/ folder with a README manifest) and follows the sponsor proposal's framing: the primary question is whether a major contraction in a local bank branch network changes subsequent checking and savings complaint intensity, and whether responses differ with digital readiness, nearby alternatives and socioeconomic conditions.`));
children.push(p(T`Two framing cautions from the proposal carry through everything below. First, hypotheses are statements to be tested, not expected results; a well-supported null is a legitimate finding. Second, complaints measure reported friction among consumers who use the CFPB process — they do not measure all consumer harm, and they do not directly reveal digital banking adoption. Every hypothesis below is stated at the market (CBSA) level, consistent with the research design.`));

// 2. Data
children.push(h1("2. Public Data Assembled"));
children.push(p(T`The following sources were downloaded on October 1, 2026 into the project workspace (details and retrieval scripts: data/README.md and scripts/).`));
const w1 = [2600, 3760, 3000];
children.push(makeTable(w1,
  ["Source", "Contents", "Key figures from our extracts"],
  [
    ["FDIC Summary of Deposits + BankFind history", T`Seven annual branch snapshots (2018-2024, June 30) with identifiers, service type, county, coordinates, deposits; 70,676 structural history records (2017-2025) with dated openings/closings/merger events`, T`573,909 branch-year records; full-service offices 80,435 (2018) to 71,705 (2024), -10.9%`],
    ["CFPB Consumer Complaint Database", T`All published complaints in parent product "Checking or savings account", received 2018-2024; date, product, sub-product, issue, sub-issue, company, state, ZIP, submission channel, complaint ID`, T`236,840 unique complaints; 21,207 (2018) rising to 52,650 (2024); 87.6% of US records carry a 5-digit ZIP`],
    ["Census CBSA delineations", "March 2020 (fixed project vintage) and July 2023 (change comparison)", "927 CBSAs in the 2020 map; 251 county codes change assignment between vintages"],
    ["Census ACS 5-year (table-based)", T`Vintages 2021-2024; tables B01003, B09001, B28002, B19013, B01002, B17001, B08201, B15003 (population, internet, income, age, poverty, vehicles, education)`, "All summary levels; counties via GEO_ID prefix 050, CBSAs via 310M600; margins of error included"],
    ["USDA ERS Rural-Urban Continuum Codes 2023", "County-level metro/nonmetro classification (9 codes)", "3,234 counties and county-equivalents"],
  ]));
children.push(p(T`Verified but not yet acquired (documented routes in the README): HUD USPS ZIP-to-county crosswalk (free API token required), BLS LAUS county unemployment (free API key required; public API verified working), and pre-2021 ACS vintages needed as true pre-event covariates for 2019-2021 cohorts (Census API key or legacy summary files).`));

// 3. Hypotheses
children.push(h1("3. Testable Hypotheses"));
children.push(p(T`Each hypothesis is stated with its rationale, the data basis already in hand, and the primary test. H1 is the primary question; H2-H10 are heterogeneity, dynamics and composition questions; H11-H12 are design-critical hypotheses about selection and measurement that condition whether H1-H10 can be answered causally.`));
for (const h of hypotheses) {
  children.push(h3(`${h.id}. ${h.name}`));
  children.push(pm([run("Hypothesis. ", { bold: true }), run(h.text)]));
  children.push(pm([run("Rationale and data basis. ", { bold: true }), run(h.why)]));
  children.push(pm([run("Primary test. ", { bold: true }), run(h.test)]));
}

// 4. Literature
children.push(h1("4. Literature Review: Causal Inference and Machine Learning"));
children.push(h2("4.1 Identification with staggered treatment timing"));
for (const t of lit41) children.push(p(t));
children.push(h2("4.2 Causal machine learning for heterogeneous effects"));
for (const t of lit42) children.push(p(t));
children.push(h2("4.3 Large language models and causal inference"));
for (const t of lit43) children.push(p(t));
children.push(h2("4.4 Domain evidence on branch closures and digital banking"));
for (const t of lit44) children.push(p(t));

// 5. Design implications
children.push(h1("5. From Hypotheses to Estimators: Design Implications"));
children.push(p(T`The literature maps onto the hypothesis set as follows. The mapping respects the sponsor's sequencing rule: flexible heterogeneity analysis is conditional on a credible average-effect design, and transparent subgroup/interaction models precede any flexible learner.`));
const w2 = [1400, 3260, 2900, 1800];
children.push(makeTable(w2,
  ["Hypotheses", "Estimation strategy (from literature)", "Validation", "Gate"],
  [
    ["H1, H8, H9", T`Callaway-Sant'Anna group-time ATT with never/not-yet-treated controls; doubly robust nuisance estimation (Sant'Anna-Zhao); cluster by market [1][2]`, T`Pre-trend plots, effect-size bounds, HonestDiD sensitivity bounds, placebo dates [5][6]`, "Week-6 design lock"],
    ["H2, H3, H4, H10", T`Prespecified subgroups and interactions first; then one DiD-compatible flexible learner: DR R-learner for staggered CATE [11] or fixed-effects causal forest [12]`, T`Cross-fitting with whole markets in one fold; held-out BLP/GATES-style group calibration [10]; simulation-based power audit`, "Precision gate; mentors review score construction"],
    ["H5, H6, H7", "Same event-study design on composition and provider-family outcomes; explicit taxonomy mapping with an unmapped category", "Multiplicity control or exploratory label; comparability check across the Aug 2023 form revision", "Secondary outcomes"],
    ["H11, H12", "Matching/weighting on pre-event trends and levels; coverage-aligned sensitivity sample", "Standardized differences < 0.10; ZIP retention and coverage reporting; state-level sensitivity", "Identification gate"],
    ["LLM-assisted tasks", T`LLMs for taxonomy drafting, event-audit assistance, hypothesis generation, code review; never as the estimator [27][28][29]`, T`Human-audited validation sample for any LLM label before panel entry; open-weight or time-stamped models to control leakage [29]`, "Reproducibility review"],
  ]));

// 6. Data status
children.push(h1("6. Data Status and Remaining Acquisition Work"));
children.push(p(T`Completed: FDIC branch stocks and structural history; CFPB checking/savings complaints; fixed and comparison CBSA delineations; four ACS vintages of covariate tables; USDA rural classification. Blocking items before panel construction, in priority order: (1) obtain a HUD USPS crosswalk token and quarterly files 2018Q1-2024Q4 — without geographic allocation the CBSA complaint panel is not ready; (2) register free Census and BLS API keys to pull pre-event ACS vintages (2014-2018 through 2019-2023) and county unemployment; (3) reconcile quarterly branch stocks to annual snapshots and validate a stratified event sample against FDIC histories before locking the treatment definition. These mirror the sponsor's feasibility gates; none of them requires proprietary data.`));

// 7. References
children.push(h1("7. References"));
const refs = [
  "Callaway, B., and Sant'Anna, P. (2021). Difference-in-Differences with Multiple Time Periods. Journal of Econometrics, 225(2), 200-230.",
  "Sant'Anna, P., and Zhao, J. (2020). Doubly Robust Difference-in-Differences Estimators. Journal of Econometrics, 219(1), 101-122.",
  "Goodman-Bacon, A. (2021). Difference-in-Differences with Variation in Treatment Timing. Journal of Econometrics, 225(2), 254-277.",
  "Sun, L., and Abraham, S. (2021). Estimating Dynamic Treatment Effects in Event Studies with Heterogeneous Treatment Effects. Journal of Econometrics, 225(2), 175-199.",
  "Roth, J., Sant'Anna, P., Bilinski, A., and Poe, J. (2023). What's Trending in Difference-in-Differences? A Synthesis of the Recent Econometrics Literature. Journal of Econometrics, 235(2), 2218-2244.",
  "Rambachan, A., and Roth, J. (2023). A More Credible Approach to Parallel Trends. Review of Economic Studies, 90(5), 2555-2591.",
  "Wager, S., and Athey, S. (2018). Estimation and Inference of Heterogeneous Treatment Effects using Random Forests. Journal of the American Statistical Association, 113(523), 1228-1242.",
  "Chernozhukov, V., Chetverikov, D., Demirer, M., et al. (2018). Double/Debiased Machine Learning for Treatment and Structural Parameters. The Econometrics Journal, 21(1), C1-C68.",
  "Kennedy, E. (2020). Optimal Doubly Robust Estimation of Heterogeneous Causal Effects. arXiv:2004.14497.",
  "Chernozhukov, V., Demirer, M., Duflo, E., and Fernandez-Val, I. (2018). Generic Machine Learning Inference on Heterogeneous Treatment Effects in Randomized Experiments. NBER WP 24678.",
  "Hatamyar, J., Kreif, N., Rocha, R., and Huber, M. (2023). Machine Learning for Staggered Difference-in-Differences with Dynamic Treatment Effects. arXiv:2210.14655.",
  "A Fixed-Effects Causal Forest for Staggered Adoption, with an Application to Medicaid Expansion (2026). arXiv:2607.19644.",
  "Kiciman, E., Ness, R., Sharma, A., and Tan, C. (2023). Causal Reasoning and Large Language Models: Opening a New Frontier for Causality. arXiv:2305.00050.",
  "Jin, Z., Chen, Y., Leeb, F., Gresele, L., et al. (2023). CLadder: Assessing Causal Reasoning in Language Models. NeurIPS 2023.",
  "Jin, Z., Liu, J., Lyu, Z., et al. (2024). Can Large Language Models Infer Causation from Correlation? ICLR 2024.",
  "Zecevic, M., Willig, M., Dhami, D.S., and Kersting, K. (2023). Causal Parrots: Large Language Models May Talk Causality But Are Not Causal. TMLR.",
  "Chen, W., et al. (2024). CaLM: Causal Evaluation of Language Models (benchmark framework). arXiv:2405.00622.",
  "Zhou, Z., et al. (2024). CausalBench: A Comprehensive Benchmark for Causal Learning Capability of Large Language Models. arXiv:2404.06349.",
  "CauSciBench: Evaluating End-to-End Causal Inference Capabilities of LLMs (2025). zhijing-jin.com/files/papers/2025_CauSciBench.pdf.",
  "EconCausal: Sign Prediction for Economic Causal Claims and Ideology-Contested Extensions (2026). arXiv:2604.21334.",
  "Large Language Models for Causal Discovery (survey). IJCAI 2025 Proceedings.",
  "Ban, T., Chen, L., Lyu, X., and Huang, B. (2023). From Query Tools to Causal Architects: Harnessing Large Language Models for Advanced Causal Discovery. arXiv:2306.16902.",
  "Jiralerspong, T., Chen, X., Morency, Y., Bengio, Y., and Zhang, D. (2024). Efficient Causal Graph Discovery Using Large Language Models. ICML 2024.",
  "Federal Reserve Bank of Philadelphia (2024). U.S. Bank Branch Closures and Banking Deserts.",
  "Federal Reserve Board (2019). Perspectives from Main Street: Bank Branch Access in Rural Communities.",
  "National Community Reinvestment Coalition (2022). Analysis of bank branch closures (closure pace doubling during the pandemic).",
  "FDIC (2020, 2022). How America Banks: Household Survey on the Use of Banking and Financial Services (2019 and 2021 waves).",
  "Ma, J. (2025). Causal Inference with Large Language Model: A Survey. Findings of NAACL 2025, 5886-5898.",
  "Liu, X., Xu, P., Wu, J., et al. (2025). Large Language Models and Causal Inference in Collaboration: A Comprehensive Survey. Findings of NAACL 2025, 7668-7684.",
  "Ludwig, J., and Mullainathan, S. (2025). Large Language Models: An Applied Econometric Framework. NBER Working Paper 33344.",
  "Bank Policy Institute (2024). Do Bank Mergers Create 'Banking Deserts'? The Evidence Indicates No.",
  "Branch closures driven by low interest rates vs. broadband/technology diffusion and access to banking services (working paper, Northern Finance Association).",
];
refs.forEach((r, i) => {
  children.push(para(run(`[${i + 1}] ${r}`), { spacing: { after: 80, line: 260 }, indent: { left: convertInchesToTwip(0.3), hanging: convertInchesToTwip(0.3) } }));
});
children.push(p(T`Note on reference verification: items 13-22, 27-29 and the domain sources 23-26, 30-31 were located and read via web search on October 1, 2026; items 1-12 are canonical econometrics references cited in the sponsor proposal and the retrieved literature.`));

const doc = new Document({
  features: { updateFields: true },
  sections: [{
    properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 } } },
    headers: { default: new Header({ children: [para(run("Hypotheses and Literature Review — Bank Branch Closures Capstone", { bold: true, size: 18, color: "595959" }), { alignment: AlignmentType.CENTER })] }) },
    footers: { default: new Footer({ children: [para(new TextRun({ children: [PageNumber.CURRENT], font, size: 18 }), { alignment: AlignmentType.CENTER })] }) },
    children,
  }],
});

fs.writeFileSync(outputPath, await Packer.toBuffer(doc));
console.log("written", outputPath);
