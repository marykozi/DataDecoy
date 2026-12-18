# DataDecoy

DataDecoy makes a synthetic copy of a data file. The copy has the same layout, column names, number formats and value ranges as the original, and similar distributions and relationships between columns, but its rows are newly generated. Use it to share examples, test pipelines or demonstrate an analysis without handing over the real data.

Works with CSV, TSV and Excel files. Everything runs on your computer.

## Install

Requires Python 3.11 or newer. Install into a fresh environment, for example `conda create -n datadecoy python=3.11` then `conda activate datadecoy`.

```bash
pip install git+https://github.com/marykozi/DataDecoy.git
```

Check with `datadecoy --version`. To work on the code, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Quick start

Run from any folder; give the paths to your files:

```bash
datadecoy synth ~/data/results.xlsx -o ~/data/results_synthetic.xlsx --seed 42
```

The same seed gives the same copy; a different seed (or none) gives a new version. The original file is never changed. A short summary is printed: which tables were replaced, how close the copy is to the original, and anything left unchanged.

For sensitive data, `--roughness rough` makes a copy that departs further from the original.

From Python:

```python
from datadecoy import synthesize_file

synthesize_file("results.csv", "results_synthetic.csv", seed=42)
```

## What is kept

- Layout: sheets, tables, headers, titles and notes, in the same places.
- Formats: decimals, percent signs, dates, rounding (for example to hundreds), missing-value markers.
- Values: within the original range; categories from the original set.
- Excel: formatting, merged cells, formulas, comments, charts and pivot tables, rebuilt on the synthetic data.

## Important

Synthetic is not the same as anonymous. A synthetic copy can still reveal things about the original, such as its exact range or a rare value. Column names and ID-like columns (sample names, batch numbers) are currently copied unchanged. Check the output before sharing it.

## More

- [User guide](docs/user-guide.md): how it works, settings, Excel details, limitations.
- [Changelog](CHANGELOG.md)

## AI assistance

DataDecoy was developed with Claude Code (Anthropic) in an agentic workflow: it drafted code, tests and documentation under the author's direction. The author set the requirements, made the design decisions recorded in [docs/DECISIONS.md](docs/DECISIONS.md), reviewed all code and validated the results, including in Excel.

## Licence

MIT. See [LICENSE](LICENSE).
