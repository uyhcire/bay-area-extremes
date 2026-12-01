# Task 4 — parental resources by the child's eventual education: methods and judgment calls

Output: `child_return/outputs/parental_resources_by_child_education.csv`
Scripts: `child_return/scripts/task4_download.sh`, `child_return/scripts/task4_parental_resources.py`
(run with `python3 -I child_return/scripts/task4_parental_resources.py` from the repo root).
Transcribed inputs: `child_return/inputs/task4_*.csv` (each has a provenance header).

## Headline caveat

**Parental income is not observed for any cohort.** It is imputed from the parent's years of schooling, scored
with census mean income of fathers by schooling class. Such a score carries only the between-schooling-class part
of parental income (six classes), so `relative_parental_income` almost certainly **understates** how much parental
income differed across children's education groups. Treat the published ratios (about 0.78–0.88 for `lt_hs`,
1.11–1.26 for `ba_plus`) as a floor on the dispersion, not a central estimate.

**Two scorings are in the file.** The main columns use the census table (fathers aged 30–54 with a child at home;
IPUMS USA 1% samples). The `*_published_table` columns keep the earlier scoring from the printed Historical
Statistics table (all men 25+). Moving to the census table changed `relative_parental_income` by at most 0.076:
for the 1940–1960 cohorts the spread narrowed (`lt_hs` up 0.06–0.08, `ba_plus` down 0.04–0.06), because family
income of prime-age fathers varies less by schooling than personal income of all adult men; for the 1920 and 1930
cohorts it widened (`lt_hs` down 0.04–0.05, `ba_plus` up 0.02–0.04), because the 1940 census score is wage income
with non-wage-earners included.

## What was and was not obtained

| Source in the brief | Status |
| --- | --- |
| PSID (1950, 1960 cohorts) | **Not obtained.** `simba.isr.umich.edu` and `psidonline.isr.umich.edu` return HTTP 403 from this environment; PSID needs a registered login. No login was attempted or bypassed. A short Harvard Dataverse API search (4 queries) surfaced no open PSID-derived file with childhood family income and completed schooling; openICPSR redirects to icpsr.umich.edu, which returns 403. The search was brief, not exhaustive. |
| OCG 1962 / 1973 (1920–1940 cohorts) | **Not obtained.** ICPSR study page returns 403; the old Wisconsin archive URL (`disc.wisc.edu/archive/OCG`, now `cdha.wisc.edu`) returns an empty 202 / 404. |
| GSS cumulative 1972–2024, Release 3a | **Obtained** from gss.norc.org (free download, no login). Used for all five cohorts. |
| GSS 1972–2022, Release 2a | **Obtained** via the public R data package `kjhealy/gssr` (git commit `a12f56b`), used only for un-top-coded `SIBS`. |
| Census income by schooling (microdata) | **Obtained from the coordinator**: `data/raw/child_return/task4/census_scores.csv`, built by `child_return/scripts/05_census_scores_and_wages.py` from IPUMS USA 1% samples 1940/1950/1960/1970 — men 30–54 with `NCHILD >= 1`, mean income by six schooling classes; `FTOTINC` (total family income) for 1950–1970, `INCWAGE` (wage and salary only) for 1940; education-only rows (no occupation rows). Cell sizes 3,576–61,949. This is the main scoring. |
| Census income by schooling (published) | **Obtained**, now the comparison scoring: Historical Statistics of the U.S., Colonial Times to 1970, Series H 656–661, annual mean income of males 25+ by years of school completed, 1939–1970. Scanned page, transcribed by eye from a 300-dpi render. |
| USDA Expenditures on Children by Families | **Obtained**: 2015 report (CEX 2011–15), 2007 report (CEX 1990–92), Edwards 1981 Misc. Pub. 1411 (1960–61 CES based estimates). A 1970 USDA outlook paper on the 1960–61 estimates was fetched and read but not used (cost levels only, no income). |

## Sample

- GSS respondents with `BORN == 1` (born in the U.S.), `AGE >= 30`, `COHORT` in 1918–22 / 1928–32 / 1938–42 /
  1948–52 / 1958–62, valid `DEGREE`. Weight `WTSSPS` (the release's recommended weight for 1972–2024).
- 17,512 respondents: 1,934 / 2,321 / 3,363 / 5,256 / 4,638 by cohort. Smallest cell is 259 (1920 `ba_plus`);
  smallest *scored* cell is 246. **No cell is under 100**, on any of the three counts (`n_unweighted`, `n_scored`,
  `n_siblings`).
- `educ_group`: `DEGREE` 0 → `lt_hs`; `DEGREE` 1 with `EDUC` ≤ 12 or missing → `hs` (GSS codes GED holders as
  high school); `DEGREE` 1 with `EDUC` ≥ 13, or `DEGREE` 2 → `some_college`; `DEGREE` 3–4 → `ba_plus`.

## Judgment calls and likely direction of bias

Direction is stated for the **gradient** (the spread of `relative_parental_income` between `lt_hs` and `ba_plus`).

1. **Income imputed from schooling class only.** Ignores all within-class variation in parental income (occupation,
   region, farm/non-farm, luck). *Understates the gradient* — probably the largest bias in the file.
2. **Score population.** Main columns: fathers aged 30–54 with an own child in the household, which is the right
   population. (The `*_published_table` columns use all men 25+, whose low-schooling classes contain more elderly
   low-income men; that *overstates* the gradient, which is why those columns are wider for 1940–1960.)
3. **Income concept differs by cohort.** 1940–1960 cohorts are scored on total family income, so mothers' and
   other family income is included. **1920 and 1930 cohorts are scored on 1939 wage and salary income only** — the
   1940 census recorded no other amounts and no family income. Fathers with missing wage income are excluded but
   those reporting zero are kept, so farm and self-employed fathers pull class means down, most in the low-schooling
   classes where farming was common. That makes the 1940 schooling gradient steeper than a total-income gradient
   would be (*overstates* the gradient for 1920/1930 relative to the later cohorts). **The 1920/1930 ratios are
   therefore not comparable in level with 1940–1960**; the apparent narrowing of the gradient between the 1930 and
   1940 cohorts is at least partly this change of income concept. Flagged in every 1920 and 1930 row.
4. **Father's schooling missing → mother's schooling scored on the same male schedule** (`n_scored_from_mother`,
   11–32% of scored cases, highest in `lt_hs`). Missing father's schooling usually means an absent father, whose
   households were poorer than the male schedule implies. *Understates the gradient.* Father-only results are in
   `relative_parental_income_father_only`; they differ by at most 0.03 (1950 `lt_hs`).
5. **Respondents with neither parent's schooling are dropped from the income columns** (`n_unweighted − n_scored`:
   35% of 1920 `lt_hs`, 1–5% of `ba_plus` cells). They are likely the most disadvantaged. *Understates the
   gradient.*
6. **Scoring year.** Census years 1940, 1940, 1950, 1960, 1970 for the five cohorts (incomes of 1939, 1939, 1949,
   1959, 1969), i.e. respondent age about 19, 9, 9, 9, 9. The 1920 cohort is scored after its childhood because no
   earlier census has income. The 1950 census income items are sample-line only (sample-line weight used).
   Direction: small, unsigned. For the published-table columns the years are 1939, 1946, 1956, 1966, 1970, with a
   previous-year variant in `relative_parental_income_published_table_alt_year`.
7. **Mother's schooling scored on the fathers' schedule** when father's schooling is missing — see (4).
8. **No occupation scoring.** The brief asked for schooling and occupation; the census table has schooling only
   (the extract carries `OCC1950`, GSS has 2010-basis codes). Adds to the understatement in (1).
9. **Recall of parents' schooling by adult children** (classical error in the scoring variable). *Understates the
   gradient.*
10. **Native-born filter forces interviews from 1977 on** (`BORN` was not asked in 1972–76). The 1920 cohort is
    therefore observed at ages 55–89 (median 68), the 1930 cohort at 45–89. Survivors are better educated and from
    better-off families; within education groups the effect on ratios is unclear. Likely *understates the `lt_hs`
    share* and may slightly understate the gradient.
11. **Black-oversample cases (1982, 1987; `SAMPLE` 4, 5, 7) dropped.** Negligible.
12. **`some_college` includes `DEGREE` = high school with 13+ years of schooling.** Years-of-school reports are
    noisy, so some true HS graduates sit in `some_college`. Blurs the `hs` / `some_college` contrast (*understates*
    that step).
13. **Elasticity of child spending to family income = 0.483** (see below), applied to every cohort although it comes
    from 1990–92 and 2011–15 expenditure data. If the elasticity was higher mid-century (the crude 1960–61 figures
    are 0.48–0.61), `relative_child_spending` *understates* the spending gradient.
    `relative_child_spending_elasticity_lo` / `_hi` use 0.358 and 0.610.
14. **Spending computed respondent by respondent** (score^elasticity, then group mean ÷ cohort mean) rather than by
    raising the group ratio to the elasticity. The two differ only through curvature; negligible here.
15. **USDA tiers are for married-couple, two-child families and exclude college costs.** Children who reached
    `ba_plus` received college spending that this column omits. *Understates the spending gradient*, materially for
    `ba_plus` and `some_college`.
16. **`relative_child_spending` holds family size fixed.** Children who ended in `lt_hs` had about 5–6 siblings
    against about 2.3–3 for `ba_plus`, so per-child spending differed by more than income alone implies. The extra
    column `relative_child_spending_family_size_adj` applies the 2015 USDA per-child factors (one child +27%, three
    or more −24%, relative to two). The factor is flat above three children, so it still *understates* the effect of
    very large sibships.
17. **Siblings.** `SIBS` counts all brothers and sisters ever born alive, including step- and adopted siblings and
    those who died, so it exceeds the number of children raised together (*overstates* co-resident sibship size,
    more so for early cohorts). The 2024 releases top-code `SIBS` at 6; un-top-coded values were merged from the
    1972–2022 Release 2a by `year` + `id` (after capping, they reproduce the Release 3a values in 100% of cases).
    Interviews from 2024 are excluded from `mean_siblings` only (`n_siblings` < `n_unweighted` for that reason).
    A few implausibly large reports (up to 68) are kept as reported; `share_6plus_siblings` is given alongside.
    Means are per respondent, i.e. the sibship size experienced by the average child, which is larger than the
    average family's size.
18. **Standard errors** are from 300 bootstrap draws of respondents within cohort. They ignore GSS clustering and
    the uncertainty in the score table and elasticity, so they are *too small*.

## Elasticity of child spending with respect to family income

From USDA Table 1 (married-couple families, overall U.S., total expense for ages 0–17) and each tier's stated mean
before-tax income, elasticity = ln(expense ratio) ÷ ln(income ratio):

| Source | Tier mean incomes | Total expense 0–17 | Lower→upper | Lower→middle | Middle→upper | 3-point log-log slope |
| --- | --- | --- | --- | --- | --- | --- |
| 2015 report (CEX 2011–15) | $36,300 / $81,700 / $185,400 | $174,690 / $233,610 / $372,210 | 0.464 | 0.358 | 0.568 | 0.464 |
| 2007 report (CEX 1990–92) | $28,600 / $61,000 / $115,400 | $148,320 / $204,060 / $298,680 | 0.502 | 0.421 | 0.598 | 0.499 |

**Used: 0.483**, the mean of the two lower→upper values.

The 1960–61 CES based estimates (Edwards 1981) are published by food-plan *cost level*, not income tier. A crude
conversion — midpoints of the urban total-cost ranges at the low ($43,400–$52,200) and moderate ($69,200–$76,700)
levels, against the income bands that Table 1 of that report assigns to those levels in summer 1980 — gives 0.61 for
a five-person family ($15,000–$20,000 vs $30,000–$40,000) and 0.48 for a four-person family ($10,000–$15,000 vs the
$30,000 boundary). These are cross-checks only; they rest on band midpoints and are not used in the main column.

## Cross-checks in the output (not used in the main columns)

- `crosscheck_incom16_*`: GSS `INCOM16`, the respondent's rating of family income at 16 on a five-point scale
  relative to "average" (not asked 1996–2000, half-sample in some years). The share rating their family below
  average runs from about 0.48–0.55 for `lt_hs` to 0.22–0.32 for `ba_plus` in every cohort — same ordering as the
  imputed income. The scale is ordinal, so its ratio to the cohort mean is not a dollar ratio.
- `crosscheck_father_sei10_relative`: father's socioeconomic index (`PASEI10`) relative to the cohort mean; runs
  0.74–0.88 for `lt_hs` and 1.20–1.25 for `ba_plus`, close to the schooling-based score.

## Census scoring table (in use)

`data/raw/child_return/task4/census_scores.csv` is read automatically; if it is absent the script falls back to the
published table as the main scoring. Columns: `census_year, educ_cat, mean_income` and optionally `occ2010`, `n`,
`income_concept`. The supplied file has education-only rows; the script reported 0 fathers scored on
schooling × occupation. The occupation branch has only been exercised on a synthetic file.
