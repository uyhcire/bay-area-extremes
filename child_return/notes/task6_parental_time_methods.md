# Task 6 — parental time before 1965: methods, coverage, gaps

Outputs: `child_return/outputs/parental_time_by_era.csv` (67 rows), `parental_time_wage_inputs.csv` (18 rows).
Script: `child_return/scripts/task6_build_parental_time.py`. Raw files: `data/raw/child_return/task6/`.
No microdata was used (IPUMS AHTUS not available, IPUMS API not touched). Every number is transcribed from a fetched
document; derived cells are arithmetic on published regression coefficients and are flagged.

## Sources fetched
* Ramey (2009), JEH 69(1), from the author's site (PDF with text layer): Tables 2-7 and the 1965 equation on p. 22.
  Her data workbook `Home_Production_Data_by_Ramey.xls` was downloaded but has no breakdown by children; not used.
* Bianchi, Robinson & Milkie (2006), tables file on the Russell Sage Foundation site: Tables 4.1, 4.4, 5.1, 5A.1, 5A.2
  (1965-66 Americans' Use of Time and 1975-76 Time Use in Economic and Social Accounts — the AHTUS source surveys).
* Historical Statistics of the U.S. to 1970, ch. G, series G 372-415 (page images) for wage inputs.
* Ramey & Ramey (2010) "Rug Rat Race" was fetched; its Table 1 gives only year coefficients relative to 1975 with age
  controls, so no level was taken from it.

## What the columns contain
* `hours_per_week_primary`: published primary child care. 1920s: Ramey Table 3 "care of children and adults" for farm
  housewives (USDA, 3.9) and town housewives (Wilson, 7.2) — includes care of adults, housewives only, small
  non-representative diary samples (Oregon etc.), all household compositions pooled. 1965/1975: Bianchi Table 4.1
  for mothers and fathers of children under 18 (married, single, all).
* `hours_per_week_child_related_housework`: extra weekly home production associated with children.
  - 1920s: Ramey Table 4 col. 3 (Wilson's 1926-27 data, 442 housewives in 25 cells): +1.86 h per child, +16.90 if the
    youngest is under 1, +6.94 if the youngest is 1-5; childless constant 44.08.
  - 1965: Ramey's p. 22 equation on AHTUS housewives: +3.36 h per child, +5.39 if the youngest is under 5.
  - **Both include primary child care**, so this column is not additive with `hours_per_week_primary`. Subtracting is
    not possible from published figures by cell. Both are for nonemployed married women; employed mothers would be lower.
  - The 1920s specification is linear in children because the grouped data cannot test nonlinearity (Ramey fn. 60);
    "4+" is evaluated at exactly 4.
* 1930s and 1950s: no child-specific diary tabulation was found. Main columns are **blank**. Ramey's own 1900-1960 series
  holds the 1920s coefficients fixed, so the same values are shown in a separate column,
  `imputed_child_related_home_production_1920s_coefficients`, flagged as imputed. Totals for married nonemployed women
  (Table 5A) and employed men (Table 7) are in `total_home_production_hours_per_week` for context.
* Fathers before 1965: nothing child-specific exists in the fetched sources. Only all-employed-men housework totals
  (3.0 h in 1920, 5.0 in 1930, 8.1 in 1950; the 1950 value is Ramey's interpolation) are carried, in the totals column.
* 1975 child-related housework and fathers' child-related housework in 1965/1975: blank — no fetched table contrasts
  parents with non-parents.

## Biases
* 1920s diaries come from cooperating, mostly rural/small-town white housewives; Ramey argues totals are robust, but the
  child coefficients rest on 25 cells. Direction unknown.
* Primary-care figures miss secondary care (child care done alongside housework), which Bianchi Table 4.4 shows is
  large (6.8 h for nonemployed mothers in 1975) → understates total time with children.
* 1920s "care of children and adults" is averaged over housewives with and without children → understates mothers.

## Wage inputs — important limitation
Only **annual** median wage/salary income was obtainable (HSUS G 372-415), by race: ratios are white female / white
male, year-round full-time, for 1939, 1955, 1965, 1970 (0.608, 0.644, 0.581, 0.586). They are *not* hourly ratios and
are labelled so; the hourly rows are blank. Private household workers: female median annual wage/salary, year-round
full-time (1939 $339, 1960 $1,133, 1965 $1,150, 1970 $2,101) and all workers. The 1955 YRFT cell is suppressed, so 1960
stands in for the 1950s; its third digit is ambiguous in the scan (1,133 vs 1,183). 1970 stands in for 1975 (the source
ends in 1970). No 1920s value. Period-year substitutions are named in each row's `flag`.

## Not obtained
* Goldin (1990) tables: no open copy located. Census P-60 PDFs: guessed URLs returned 404; not searched further.
* HSUS ch. D (earnings by industry, incl. domestic service from 1900) downloaded, but the scan has no text layer and
  was not read page by page.
* Kneeland / USDA Bureau of Home Economics originals, Vanek (1973), Bryant & Zick (1996), Robinson & Godbey, Aguiar &
  Hurst appendix: not fetched; only as summarised in Ramey.
* AHTUS 1965/1975 microdata by age of youngest child and number of children: needs an IPUMS/CTUR registration.
