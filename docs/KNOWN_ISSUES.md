# Known issues and limitations

## Privacy
- Synthetic data are not anonymous by construction. Ranges (min and max, unless `rough`), rare categories, small n and strong correlations can disclose information about the source.
- Categorical and discrete values are drawn from observed values by design.
- Identifier-like columns (all values unique text) and all column names are copied unchanged until v0.2.0. The summary warns about such columns.
- Small tables at `standard` use pockets of as few as 3 rows, so synthetic rows resemble individual real rows more closely. A warning is printed; `rough` avoids this.

## Statistics
- CART: columns are synthesised in file order, and relationships are approximated by trees from earlier columns.
- CART: categorical predictors enter the trees as integer codes (an arbitrary order).
- CART on wide tables: each column uses at most 30 earlier columns as predictors (the most rank-correlated ones).
- Regression engine: correlations involving binary or categorical columns are attenuated. It narrowly misses the pre-specified correlation criterion (0.182 against 0.181; D15), recorded as an expected failure in the tests. Candidate fix: polyserial or tetrachoric correlation. Non-monotone links (U-shapes) are lost by design. Missingness is random (MCAR) with the exact observed count.
- `rough` with the regression engine only trims the range; the engine has no noise setting.
- Tables below 6 rows (standard) or 50 rows (rough) get independent columns.
- Omics matrices are handled as ordinary tables (genes as rows). The per-gene engine is v0.1.1 (D2, D13).

## Formats
- XLSX (D14, D16): pivot tables with nested row or column fields or several value fields are refused with an error. Pivot sources must be worksheet ranges. Blocks are split by empty rows or columns, so a table with an empty separator row becomes two tables. Formula cells keep their formulas but lose cached results until Excel recalculates them on opening; other readers (pandas) see them empty. Comments, images and links to other files are kept as they are and may contain real information. Charts keep their references and formatting, but openpyxl drops Excel's chart style and colour parts (no visible change in the test chart).
- Text mixed with numbers in one column (for example censored values such as `<0.5`) makes the column categorical.
- Dates: formats outside the list in `profile.DATE_FORMATS` are treated as text. Day numbers without zero padding (`Dec 2, 2024`) are written padded (`Dec 02, 2024`). Day-first is assumed when a column fits both orders (warned).
- Excel percent cells arrive as fractions (0.45) and are treated as numbers.

