# Changelog

Notable changes for users. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
- Synthetic copies of CSV, TSV and Excel files from the command line (`datadecoy synth`) or Python (`synthesize_file`).
- Two methods: sequential decision trees (default) and a correlation-based method (`--engine regression`).
- Two roughness levels, `standard` and `rough`.
- Column formats kept: decimals, percent signs, thousands separators, scientific notation, rounding, many date formats, missing-value markers.
- Excel: tables anywhere on any sheet, formulas, formatting, comments, charts and pivot tables kept; author fields removed; output checked before saving.
