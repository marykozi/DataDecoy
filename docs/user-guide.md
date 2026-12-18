# DataDecoy user guide

## How it works

For each table in the file, DataDecoy:

1. **Reads each column's profile:** its type (number, date, category, label), number of decimals, rounding, percent sign, date format, range and missing values.
2. **Builds new rows one column at a time.** For each new row it finds a group of real rows that look like it in the columns already built, and creates the next value from that group. This is how relationships between columns carry over: rows with high viability get titers typical of high-viability rows.
3. **Makes continuous values new.** A number such as 87.34 is not copied; a new value is drawn close to the values of the similar rows (for example 86.91). Categories and small counts (A/B/C, 0–20 colonies) are taken from the similar rows, because only those values exist.
4. **Puts the column's format back:** same decimals, same rounding, same date format, kept within the original range, missing-value marker restored.

The method is sequential decision trees (CART), as used by the R package synthpop, with a final smoothing step.

## Settings

| Option | Meaning |
|---|---|
| `--seed 42` | Same seed, same output. Omit it to get a new random version; the seed used is printed so you can repeat it. |
| `--roughness standard` | Default. The copy is about as close to the original as a second real sample of the same size would be. |
| `--roughness rough` | For sensitive data. Each new value is built from a larger group of similar rows (at least 25 instead of 10) and may move about three times further from them. The lowest and highest 1 % of values are not reproduced. Relationships between columns are weaker as a result. |
| `--engine regression` | A simpler method: finds clearly correlated columns and keeps those correlations. It copies no values, but loses curved relationships (for example a U-shape) and weakens links with category columns. |
| `--config settings.toml` | Read the options above from a text file, for example `seed = 42` and `roughness = "rough"` on separate lines. |
| `--overwrite` | Replace an existing output file. The input file can never be overwritten. |

## Excel files

DataDecoy works on a copy of the workbook and replaces only the data:

- Every sheet is processed, hidden ones included.
- Tables can sit anywhere on a sheet and have several header rows. A table is a block of filled cells separated from others by an empty row or column.
- Titles, notes, labels, headers, formatting, merged cells and comments stay as they are.
- Formulas stay formulas and are recalculated when the file is opened in Excel.
- Charts and pivot tables are kept and redraw from the synthetic data when the file is opened.
- The author and "last modified by" fields are removed, and the output is checked for leftover copies of the original data before it is saved.

## Recognised formats

- Numbers with decimals, percent signs, thousands separators (`1,234`), scientific notation (`1.2E+05`), and rounding (values reported to hundreds stay rounded to hundreds).
- Dates and times in common forms: `2024-01-31`, `31/01/2024`, `01/31/2024`, `31.01.2024`, `31-Jan-2024`, `Jan 31, 2024`, `20240131`, `14:05`. If day and month order cannot be told apart, day first is assumed and a warning is printed.
- Codes with leading zeros (`007`) are treated as text.
- Missing values: empty cells, `NA`, `N/A`, `NaN`, `NULL`, `None`, `#N/A`. The marker used in the file is kept.

## Limitations

- **Not anonymous.** Synthetic data can still reveal information about the original: its range, rare values, and in small tables rows that resemble real ones. Check outputs before sharing.
- **Names are kept for now.** Column names and columns whose values are all different (sample names, IDs, lookup keys) are copied unchanged. Replacing them is planned.
- **Small tables.** Below 20 rows, smaller groups of similar rows are used, so synthetic rows resemble real rows more closely (a warning says so). Below 6 rows, or below 50 rows with `rough`, columns are built independently and relationships between them are lost.
- **Mixed columns.** A column mixing numbers and text (for example `<0.5` with numbers) is treated as categories.
- **Excel.** Pivot tables with more than one field on the rows or columns, or several value fields, are not supported yet (DataDecoy stops with an error rather than produce a broken file). Comments, images and links to other files are kept as they are and may contain real information. Formula results are only filled in once Excel opens the file; other programs see those cells empty.
- **Wide tables** (hundreds of columns) are slower; each column learns from at most 30 earlier columns.
