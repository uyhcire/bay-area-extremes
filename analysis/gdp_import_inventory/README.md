# Can first-print imports and inventories correct first-print GDP?

**Question.** When imports surge, the first GDP print subtracts them in full but
may not yet have found where they went. Would a correction that assumes imports
become inventory, with the size of the correction learned from later revisions,
give a better first print?

**Answer: no.** Over 1979Q3 to 2025Q4 (186 quarters, walk-forward), no correction
built from first-print imports and inventories beats the published first print,
and the literal "imports become inventory" rule roughly doubles its error.

## Setup

| Choice        | Decision                                                                 |
| ------------- | ------------------------------------------------------------------------ |
| Economy       | US national, quarterly                                                   |
| Truth         | Real GDP growth as of the first annual revision (vintage Q4 of next year) |
| Inputs        | First-print expenditure component contributions only                     |
| Benchmark     | The published first print                                                |
| Data          | Philadelphia Fed Real-Time Data Set, vintages 1965Q4 to 2026Q4           |
| Test          | Refit every quarter using only truths already published at that date     |

Growth is `400 * dY / Y(t-1)` and contributions are `400 * dX / Y(t-1)`, so the
figures differ slightly from BEA's compounded rates and chain-weighted
contributions (components sum to headline growth within 0.17 pp s.d.).

## Results (error against first-annual-revision growth, pp annualized)

| Model                                         | RMSE, all | RMSE, excl. 2020 | RMSE, big import swings (n=19) | vs. official, p-value |
| --------------------------------------------- | --------- | ---------------- | ------------------------------ | --------------------- |
| Official first print                          | 1.057     | 1.053            | 1.141                          | n/a                   |
| Add average past revision                     | 1.050     | 1.049            | 1.137                          | 0.74                  |
| Literal rule: cancel imports + inventories    | 2.160     | 2.029            | 3.280                          | <0.001 (worse)        |
| Learned share of imports + inventories        | 1.054     | 1.051            | 1.138                          | 0.90                  |
| Learned separate import and inventory weights | 1.061     | 1.058            | 1.191                          | 0.83                  |
| Ridge on all seven components                 | 1.073     | 1.065            | 1.133                          | 0.43                  |

p-values are Diebold-Mariano tests on squared error (Newey-West, 4 lags), full
sample. Results are the same from 1996 on and when targets that straddle a
benchmark revision are dropped (`results.csv`).

## Why it fails

- **The learned share is zero.** The fitted share of the import + inventory
  contribution to cancel stays between -0.01 and +0.04 for the whole sample.
  In sample, the GDP revision loads -0.02 on first-print imports (t = -0.4) and
  -0.03 on inventories (t = -0.7), so anything beyond roughly a 10% offset is
  ruled out.
- **Inventory revisions do not track imports.** The later inventory revision
  has a coefficient of +0.008 on the first-print import contribution (t = 0.2).
  Inventories are revised, but not in the direction imports would predict.
- **Imports themselves are revised, and final sales offset it.** About 15% of a
  first-print import contribution is later reversed (t = -4.4), and final-sales
  revisions move the other way by about 13% (t = 2.1). The two cancel in GDP.
- **Import-swing quarters are not much worse.** First-print error is 1.14 pp in
  the 19 largest import-swing quarters against 1.05 pp overall.

In 2025Q1 the first print was -0.28 and the first annual revision 0.14. The
learned corrections move it to about -0.1; the literal rule gives 2.76.

## Limits

- Inputs are the first print's own components. Monthly trade and inventory
  surveys, or income-side GDP, might carry signal this test cannot see.
- Truth is the first annual revision. Later benchmark revisions are not scored.
- About 19 large import-swing quarters is too few to detect a small gain there.

## Reproduce

```bash
scripts/download_rtdsm.sh
python3 analysis/gdp_import_inventory/build_panel.py   # -> panel.csv
python3 analysis/gdp_import_inventory/evaluate.py      # -> results.csv, walk_forward_predictions.csv
```
