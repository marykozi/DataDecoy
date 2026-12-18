# Benchmarks

Reproducible checks behind some of the design decisions in `docs/DECISIONS.md`. Both use artificial data only and need nothing beyond DataDecoy itself.

| Script | What it shows | Decision |
|---|---|---|
| `compare_engines.py` | The two engines against the differences between two independent real samples; how each keeps a linear and a U-shaped relationship | D8, D11 |
| `scaling.py` | CART run time by number of rows and columns, with and without a cap on predictors per column | D6 |

```bash
python benchmarks/compare_engines.py
python benchmarks/scaling.py          # add --big for 1 000 000 rows
```

Figures vary slightly with library versions and hardware. The comparison with SDV in D1 was exploratory and is not included, because SDV is not open source (BUSL-1.1) and pulls in PyTorch.
