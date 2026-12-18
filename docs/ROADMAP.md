# Roadmap

Each milestone must be usable and tested on its own before the next one starts.

## v0.1.0: individual file synthesis (current; implemented, in review)
- CSV, TSV and XLSX. Excel: tables anywhere on any sheet, formulas, formatting, comments, charts and pivot tables kept (D14, D16).
- Preserve dimensions, column and row names, dtypes, worksheet structure, numeric ranges, marginal distributions, categorical frequencies, missing-value frequencies.
- Pairwise dependence preserved as far as the method allows; measured, not assumed.
- Two engines: `cart` (default, local imitation, D8) and `regression` (correlation-based, D11).
- Column format rules after any engine: decimals, integers, percent, thousands separators, dates, range, constant columns (D7, D15).
- Two roughness levels: `standard` and `rough` (D9, D12).
- Settings from CLI flags or a TOML file; reproducible seed (a new seed gives a new version).
- Never modify or overwrite source files.
- Short per-file summary printed after synthesis (full reporting is v0.4).

## v0.1.1: wide omics matrices
- Per-gene engine: each gene keeps its own level and spread; sample-to-sample dependence from a Gaussian copula (D2, D13).

## v0.2.0: identifier replacement
- Optional replacement of row names, column names, sample identifiers and categorical labels.
- Automatic detection of likely identifiers, with manual overrides.
- A small knowledge library of what to keep and what to replace. Keep public, standard vocabularies such as gene symbols, Ensembl/UniProt IDs and units, recognised by pattern or by a bundled list. Replace sample, lot, patient and free-text labels. User rules override defaults.
- Sample names (in columns or rows) replaced following their own naming scheme; other variable names replaced by neutral vehicle-themed names (D10).
- Consistent replacement across datasets.

## v0.3.0: directory synthesis
- Recursive processing, preserving structure and links between files.
- Detection of potentially sensitive file and directory names; optional renaming, preview, overrides.
- Consistent identifier replacement across file contents, filenames and directories.
- Unsupported files are reported, not copied.

## v0.4.0: reporting
- Processed and skipped files, structural changes, statistical similarity, warnings, limitations.
- What was renamed and what was left unchanged.
- Optional original-to-synthetic identifier mapping, written apart from the shareable output.

## v0.5.0: GUI
- A graphical front end over the existing API, without rewriting the core.

## v1.0.0: stable public release

## Later, unscheduled
- Optional Docker image.
- More formats: Parquet, Feather, SQLite files and SQL tables (read from a database the user connects; never store connection credentials).
- More engines per data type (see D6): arfpy, SDV as a user-installed extra, a differential-privacy option.
- Disclosure-risk metrics (distance to closest record, rare-category checks).
