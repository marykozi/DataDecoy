# Decisions

Design decisions with their reasons and evidence. Entries are append-only and numbered; only the status line changes when a later decision settles or replaces an earlier one. Feasibility figures come from exploratory scripts run on artificial data; those scripts are part of development and are not published. The engine comparison (D8, D11) and the scaling figures (D6) can be reproduced with the scripts in `benchmarks/`.

## D1 (2026-12-17) Engine: synthpop-style sequential CART on scikit-learn, not SDV. Accepted 2026-12-17
**Decision.** Implement the published synthpop sequential-CART method (Reiter 2005; Nowok, Raab and Dibben 2016) on scikit-learn decision trees. Do not depend on SDV or python-synthpop.

**Why.**
- SDV and its engine libraries (copulas, ctgan, rdt) are BUSL-1.1, which is not an OSI licence. Users of an open-source tool would inherit a production-use restriction. sdmetrics is MIT but requires copulas.
- python-synthpop is EUPL-1.2 (copyleft), a small project, and pulls a BUSL copulas release. The MIT py-synthpop (hazy) was last released in 2020 and its repository is gone. No package called `synthpop-py` exists.
- Feasibility run (artificial data, n = 500, 7 mixed columns): CART stayed within real-versus-real sampling noise. SDV GaussianCopula exceeded it on marginals (max KS 0.156 against 0.088) and on rank correlation (max change 0.24 against 0.066). SDV dropped all missing values at n = 15.
- scikit-learn, scipy and pandas are BSD-licensed, already needed, and add no torch.

**Cost.** We own roughly 150 lines of engine code and must validate it ourselves, ideally against R synthpop as an independent reference used only in development.

## D2 (2026-12-17) Wide omics matrices: column-oriented Gaussian copula. Accepted, option (b), for v0.1.1 (D13)
**Decision.** For matrices with many more features than samples, treat features (genes) as records and samples as variables. Fit a Gaussian copula with empirical marginals and a shrunk correlation matrix, using numpy and scipy.

**Why.** With 30 samples a gene-by-gene correlation matrix cannot be estimated, and in feasibility tests it was mostly noise. A dense matrix for 20 000 genes would need 3.2 GB. The column orientation keeps each sample's distribution (max KS 0.013 at 20 000 genes) and the sample-to-sample correlation (max change 0.10), in 0.1 s.

**Limits.** Synthetic row "g17" is not the real gene g17. Gene-to-gene correlation is not preserved. Group differences were inflated in the test (SD of group log2 fold change 0.31 real against 0.45 synthetic). Documented as a limitation, not hidden.

**Options considered.** Gene names are to be kept (public vocabulary). With this method, a kept name would label values that do not belong to that gene, for example a housekeeping gene appearing lowly expressed. Two options: (a) keep names but shuffle the row order, and state that rows do not correspond to genes; (b) a per-gene variant that keeps each gene's own level and spread while drawing sample-to-sample dependence from the copula. Option (b) needs a parametric per-gene marginal (for example negative binomial), because the empirical distribution of 30 values would reissue real values. Chosen: (b) (D13).

## D3 (2026-12-17) Continuous values smoothed by default. Superseded by D8
**Decision.** Plain CART reuses observed values verbatim: 100 % of synthetic cells in a continuous column were exact copies of real values. Apply synthpop's kernel smoothing to continuous columns by default, clipped to the observed range, with an option to turn it off.

## D4 (2026-12-17) Licence: MIT. Accepted 2026-12-17
All runtime dependencies are permissive (pandas, numpy, scipy BSD-3; scikit-learn BSD-3; openpyxl MIT). MIT is the simplest compatible choice. Apache-2.0 is the alternative if an explicit patent grant is wanted.

## D5 (2026-12-17) Python 3.11+, TOML configuration. Accepted 2026-12-17
`tomllib` is in the standard library from 3.11, so configuration needs no extra dependency.

## D6 (2026-12-17) Several engines, one per kind of data; added only when needed. Accepted
**Decision.** An engine is a function `(matrix, column kinds, seed, **settings) -> matrix` of the same shape. v0.1.0 ships `cart` and `regression` (D11); the omics engine follows in v0.1.1 (D13). A further engine is added when a dataset needs it, not in advance. Candidates: arfpy (MIT, scikit-learn only, last release 2023), SDV as an optional user-installed extra (BUSL), smartnoise-synth (MIT, differential privacy, needs an old PyTorch via opacus<0.15). A lookup table of engines replaces the plain function choice only when there are three or more.

**Scale (feasibility, 5-factor correlated numeric data, M-series laptop; reproducible with `benchmarks/scaling.py`).** CART time grows a little faster than linearly in rows (about 15× per 10× rows) and roughly quadratically in columns:

| rows | columns | predictors per column | seconds |
|---|---|---|---|
| 10 000 | 20 | all | 0.7 |
| 100 000 | 20 | all | 11 |
| 1 000 000 | 20 | all | 174 |
| 10 000 | 200 | all | 71 |
| 10 000 | 200 | 20 | 14 |

Wide tables need a cap on predictors per column (synthpop's predictor matrix serves the same purpose). Wide omics matrices go to the column-oriented engine instead.

## D7 (2026-12-17) Column profile and format rules sit outside the engine. Accepted
**Decision.** Before synthesis, each column is profiled: kind (constant, categorical, numeric), integer or not, decimals used, observed range, natural bounds (percent 0–100, fraction 0–1), missing rate, dtype. After the engine runs, these rules are reapplied: clip to range, round to the observed decimals, restore integer and dtype, keep constant columns constant, and set missing cells at the observed rate.

**Why.** The design goal is data that are similar, not identical, while keeping format features (percent or fraction, discreteness, significant figures) and clear correlations. CART keeps dependence better. In the prototype, a profile-plus-copula engine changed rank correlation by up to 0.22, against 0.04 for CART. The profile rules, though, are engine-independent and work for any future engine. The profile-plus-copula prototype was kept as a candidate engine.

**Trade-off found (prototype, n = 500).** Smoothing plus format rules reduced verbatim copies of continuous values from 100 % to below 0.1 %. It raised the maximum change in rank correlation from 0.04 to 0.11, against a real-versus-real reference of 0.07. The smoothing bandwidth is to be reduced and exposed as a setting (done in D8 and D12). Seeds: the same seed repeats the output exactly; a new seed gives a new version, not a clone.

## D8 (2026-12-17) Default: CART with local imitation; one roughness setting. Accepted; levels revised by D9
**Decision.** CART finds a pocket of similar real rows for each synthetic row. For continuous columns the new value is drawn from the spread of that pocket (kernel noise sized to the pocket, not the whole column), then the D7 format rules apply. Missing cells are set to an exact count (round(rate × n)), not by per-cell coin flips. Replaces D3, whose whole-column smoothing blurred correlations.

**Evidence (exploratory prototype, n = 500, real-versus-real reference KS 0.088, Spearman 0.066):**

| | CART local imitation | correlation-based regression |
|---|---|---|
| max KS | 0.112 | 0.070 |
| linear link, real r 0.88 | 0.85 | 0.88 |
| U-shaped link, real 0.92 | 0.91 | 0.02 |
| max change in Spearman | 0.117 | 0.229 (binary pairs attenuated) |
| continuous values copied verbatim | 2 % | 0 % |

The correlation-based regression design is kept as a candidate second engine (D11): transparent, no copying, but blind to non-monotone relationships.

**Roughness setting (first proposal; revised in D9 and D12).** Sensitive data need a rougher replica. One setting, `roughness = low | medium | high`, maps to existing knobs:

| | low | medium (default) | high |
|---|---|---|---|
| minimum pocket size (rows) | 5 | 10 | 25 |
| noise relative to pocket spread | 1× | 1.5× | 3× |
| range | exact min–max | exact min–max | 1st–99th percentile; extremes not reproduced |

Higher roughness lowers fidelity (correlations, tails) and reduces disclosure. It reduces disclosure risk but does not remove it. Individual knobs stay settable in the TOML file. Merging rare categories belongs to v0.2.0 (labels).

## D9 (2026-12-17) Two roughness levels, not three. Accepted
`standard` (default): pocket of at least 10 rows, noise 1.5× the pocket spread (1.0× after tuning, D12), exact range. `rough`: pocket of at least 25 rows, noise 3×, range limited to the 1st–99th percentile. The D8 values are starting points, to be checked in tests and adjusted. Replaces the three-level table in D8.

## D10 (2026-12-17) Naming policy for v0.2.0. Accepted
- Public gene identifiers (gene symbols, Ensembl, Entrez, RefSeq, UniProt) are detected by pattern and kept unchanged. Patterns first; a bundled symbol list only if patterns give too many false hits (a symbol pattern alone also matches codes like "AB12").
- Sample names, in columns or rows, are replaced by new names following the same naming scheme (same shape of letters, digits and separators, for example `S01_D3_rep2` → `S07_D1_rep1`), consistently across files.
- Other variable names are replaced by neutral vehicle-themed names (speed, engine_volume, temperature, ...), consistently across files. The original-to-synthetic mapping is written separately from shareable outputs (v0.4.0).
- Until v0.2.0, all names are copied verbatim.

## D11 (2026-12-17) Correlation-based regression engine ships in v0.1.0 as a second engine. Accepted (version confirmed in D13)
A simpler, transparent alternative to CART: detect correlated pairs, predict each column from the related columns plus residual noise, apply the format rules. It copies no values; it misses non-monotone relationships (D8). CART stays the default.

## D12 (2026-12-17) Tuned `standard` level; missingness from donors. Accepted
- `standard` noise is 1.0× the pocket spread, not 1.5×. In a grid over pocket size {3, 5, 10} and noise {0.5, 1, 1.5}, every setting stayed within real-versus-real noise at n = 500. 10 rows / 1.0× had the lowest correlation change at that pocket size (median 0.128, reference median 0.130). `rough` stays 25 rows / 3× / 1st–99th percentile.
- With CART, missing cells come with the donor rows, so missingness that depends on other columns is kept. The exact-count rule of D8 applies only to engines that do not model missingness (the regression engine).
- Measured (test suite data, 10 columns, n = 500, median of 5 seeds against the 95th percentile of 40 real-versus-real pairs): standard max KS 0.066 / 0.108, max TV 0.028 / 0.062, max Spearman change 0.110 / 0.181. Rough: 0.188, 0.024, 0.233; it is deliberately outside sampling noise on distributions and correlations.

## D13 (2026-12-17) Release scope confirmed. Accepted
- The regression engine (D11) is part of v0.1.0.
- The per-gene omics engine (D2, option b: each gene keeps its own level) is v0.1.1.
- v0.1.0 is not published until its limitations are worked through, starting with Excel: tables of any shape and position, every sheet processed.

## D14 (2026-12-17) Excel: clone the workbook, replace the data, verify. Accepted; implemented as described in D16
**Decision.** Keep everything in the workbook: layout, formatting, merged cells, formulas, comments, hidden sheets, charts and pivot tables. Replace only the data.
1. Clone: work on a copy of the workbook, not a rebuilt export.
2. Replace: synthesise the data cells of every table block on every sheet. Formulas stay formulas. Pivot tables and charts are kept but their hidden caches are rebuilt or cleared and marked to refresh, so Excel redraws them from the synthetic cells. The cells a pivot table shows on the sheet are not treated as source data.
3. Verify: re-open the output and compare it with the source. (a) Leak scan (as planned; the checks implemented are narrower, see D16): no source data value that should have been replaced may appear anywhere in the package (cells, shared strings, pivot caches, chart caches, external links). (b) Similarity summary as for CSV. A failed leak scan is an error, not a warning.

**Why.** The goal is a structural clone in which pivot tables and charts are copies built on the synthetic data. Excel stores hidden copies of data in pivot caches (all source records) and chart caches (plotted values). Keeping those objects safely therefore means replacing their caches, not just the visible cells.

**Resolved.** openpyxl keeps Excel-made pivot tables and charts on a round trip; their caches are rewritten in the package XML after saving. Emptying a pivot cache made Excel crash; rebuilding every cache list consistently works. Verified by opening outputs in Excel: pivot table, formulas, hidden sheet, comments and an Excel-made chart.

## D15 (2026-12-17) Dates, number formats, small tables, regression engine. Accepted
- Dates: each column is matched against a fixed list of formats (ISO, day-first and month-first with / . -, month names, compact `20240131`, time only). Day-first wins when a column fits both orders, with a warning. Output keeps the format and its resolution (day, minute, second, month).
- Numbers: leading-zero codes (`007`) are text; thousands separators (`1,234`) are numbers and are written back with separators.
- Small tables (CART, `standard`): pockets shrink to rows ÷ 5, at least 3, with a warning that rows resemble real rows more closely. `rough` keeps its pockets, so small tables get independent columns. Feasibility (median of 10 artificial tables; share of strong real correlations kept): n = 10: adaptive 0.84, independent 0.38, regression 0.54; n = 15: 0.88, 0.28, 0.70; n = 30: CART 0.79, regression 0.88.
- Regression engine (D11) implemented. Pre-specified criterion at n = 500: max KS 0.050 and max TV 0.022 pass; max Spearman change 0.182 against limit 0.181 fails narrowly, because correlations involving binary or categorical columns are attenuated by the normal-score encoding. Recorded as an expected failure in the test suite, not hidden by a changed limit. Fix candidate: polyserial or tetrachoric correction.

## D16 (2026-12-17) Excel implementation rules (implements D14). Accepted
- Blocks: groups of filled cells separated by empty rows or columns (merged cells count as filled). Pivot table areas are excluded and blanked; Excel redraws them.
- In a block, leading rows with only text are the header (several rows allowed; the last header row names the columns). The first row with a number, date or boolean starts the data. Columns made only of formulas and rows containing a formula are not data and keep their formulas. Text-only blocks are tables only with a header and at least two rows; single cells, titles and notes are kept.
- Each block is synthesised as a table with its own child seed. Values are written back into the same cells, so styles and number formats stay. Category text is mapped back to the original cell type (booleans, numbers).
- A text column whose values are all different (labels, IDs, lookup keys) is kept, whatever the table size. This changes D7, where the rule applied from 5 rows.
- Hidden caches: pivot caches rebuilt from the synthetic source range (shared items, records, item lists, row/column items, location; refreshOnLoad). Chart caches removed. Author and last-modified-by cleared; openpyxl writes "openpyxl" as creator and drops the stored source path. Formulas are recalculated on open (fullCalcOnLoad).
- Verify after writing. Narrower than the leak scan planned in D14: pivot records must equal the output sheet, no chart caches may remain, and no author or stored folder path. A failure is an error. A full scan for source values is not done, because values on coarse grids (one decimal, small counts) legitimately recur in synthetic data.
- Not supported yet (clear error): pivot tables with more than one field on the row or column axis, or several value fields; pivot sources other than a worksheet range.
