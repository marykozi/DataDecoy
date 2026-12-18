# Architecture

v0.1.0 in development. Implemented: CSV, TSV and XLSX; CART and regression engines.

## Layers
1. Interface: Python API (`datadecoy.synthesize_file`, `datadecoy.synthesize_table`) and CLI (`datadecoy synth`). The future GUI calls the same API.
2. Application logic: reading and writing, column profiling and format rules, settings, safety checks, summary.
3. Engine: a function `(X, kinds, seed, min_leaf=, noise_scale=) -> synthetic X`. X is a float matrix (NaN = missing, categoricals as codes). `kinds` is `cat`, `discrete` or `cont` per column. A new engine is a new function plus an entry in `core.ENGINES`.

## Modules (`src/datadecoy/`)
| Module | Role |
|---|---|
| `io.py` | CSV and TSV: read as text cells, first row as header (exact, duplicates allowed); write atomically (temp file, then rename). Output-path guards. |
| `profile.py` | `profile_column` classifies a column: empty, constant, identifier, categorical, numeric, datetime. It records decimals, scientific notation, percent sign, integer step, range, missing token and rate. `to_engine` and `apply_rules` convert to and from engine numbers. |
| `engine.py` | `cart`: sequential CART with local imitation (default). `regression`: correlation-based sequential regression on normal scores. |
| `compare.py` | `similarity`: worst-case KS, TV and Spearman change between engine matrices. |
| `xlsx.py` | Excel: table blocks and in-place synthesis on a copy of the workbook (D14, D16). |
| `xlsx_caches.py` | Excel package parts with hidden copies of data: pivot cache rebuild, chart cache removal, output verification. |
| `core.py` | `synthesize_table`, `synthesize_file`, roughness levels, TOML config, source hash check. |
| `cli.py` | argparse front end and printed summary. |

## Data flow
`read_table` → `profile_column` for each column → `to_engine` → engine → `apply_rules` (range or trimmed range, rounding, format, missing token) → `write_table`. Identifier columns are copied unchanged. Constant and empty columns are rebuilt from the profile.

## Seeds
One seed per run, printed and returned. CSV and TSV use it directly; each Excel table block gets an independent child seed (`numpy.random.SeedSequence.spawn`). The same seed and the same version give byte-identical output.

## Excel
CSV and TSV go through `read_table` and `write_table`. XLSX goes through `xlsx.synthesize_workbook`: the workbook is loaded with openpyxl, data cells are replaced in place, it is saved, then `xlsx_caches.rebuild_caches` rewrites the pivot and chart parts and `xlsx_caches.verify` checks the result.
