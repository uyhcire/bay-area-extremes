# Child-return model inputs: methods note

Cohorts are 5-year birth windows (1918-22, 1928-32, 1938-42, 1948-52, 1958-62), native-born
(born in the 50 states or DC). Dollars are converted with CPI-U annual averages (FRED
`CPIAUCNS`, mean of 12 months; 2025 fixed at 321.9). Every file carries the nominal value and
the CPI or deflator used; the series is in `outputs/cpi_u.csv`.

Task-specific notes: `task3_mortality_methods.md`, `task4_parental_resources_methods.md`,
`task5_child_cost_methods.md`, `task6_parental_time_methods.md`. This note covers Tasks 1-2,
the sibship table, the census wage inputs, and what could not be obtained.

## What could not be obtained

| Source asked for | Status | What would unlock it |
| --- | --- | --- |
| IPUMS CPS (ASEC 1962-2025) | Account is registered for IPUMS USA only | Register the same account at cps.ipums.org; the extract definition is in `scripts/01_submit_ipums_extracts.py` (`cps`) |
| IPUMS NHIS, IPUMS AHTUS | Same | Register at nhis.ipums.org / ahtusdata.org |
| ICPSR 8299, 8908, 9035, 9034; OCG 1962/1973 | ICPSR login required | ICPSR account |
| PSID | Login required | PSID account |
| SSA Actuarial Study 120 Table 7 | ssa.gov refuses script clients | Download by hand |
| BLS flat files | Refused without a contact address in the user agent | Not needed; FRED used |

CPS was replaced with key-free public files: NBER raw March files (survey years 1962-1979,
read from the scanned codebooks), CEPR uniform March extracts (1980-2018) and Census Bureau
public-use ASEC files (2019-2026). NHIS was replaced with CDC's public NHIS and linked
mortality files.

## IPUMS USA extracts (exact definitions)

All are rectangular person extracts; ids are in `data/raw/child_return/extract_ids.json`.
The API cannot case-select on BIRTHYR, so each selects on AGE and the cohort is assigned locally.

| Name | Samples | Case selection | Variables |
| --- | --- | --- | --- |
| `usa_census` | us1940a, us1950a, us1960a, us1970a (Form 1 State), us1980b, us1990b, us2000g (all 1%) | AGE 15-67 | YEAR SAMPLE PERWT SLWT GQ AGE BIRTHYR BIRTHQTR SEX BPL EDUC(+EDUCD) INCWAGE INCBUS INCFARM INCBUS00 INCEARN EMPSTAT CLASSWKR WKSWORK1 WKSWORK2 |
| `usa_selfemp5060` | us1950a, us1960a | AGE 15-67 | INCBUSFM (merged on YEAR, SERIAL, PERNUM) |
| `usa_acs_a` | us2001a ... us2012a | AGE 37-67 | as `usa_census` without INCBUS, INCFARM, SLWT |
| `usa_acs_b` | us2013a ... us2024a | AGE 49-67 | same |
| `usa_sibs` | us1930a, us1940a, us1950a, us1960a, us1970a | AGE 5-15 | YEAR PERWT GQ AGE BIRTHYR SEX BPL NSIBS MOMLOC POPLOC RELATE |
| `usa_wages` | us1940a, us1950a, us1960a, us1970a, us1980b | AGE 16-64 | PERWT SLWT GQ AGE SEX BPL EDUC OCC1950 IND1950 CLASSWKR EMPSTAT INCWAGE INCTOT FTOTINC WKSWORK1 WKSWORK2 HRSWORK1 HRSWORK2 UHRSWORK NCHILD |

No BPL selection is applied in the extract; native-born (BPL < 100) is filtered locally so that
native and all-person means can be compared.

## Task 1: earnings (`earnings_by_cohort_age.csv`)

One row per source x cohort x age x sex x education group. `preferred = 1` marks the row to
use: the CPS row where one exists, otherwise the census row. Both are kept so levels can be
compared (`cps_vs_census_levels.csv`).

Judgment calls, with likely direction of bias:

1. **Age, year and cohort.** Census and CPS ask about the previous calendar year, so income
   year = survey year - 1, age = age at the survey, birth year = income year - age. For the
   ACS (rolling 12-month reference period) income year = survey year, age = age at interview,
   and the deflator is the mean CPI of that year and the one before. Age is off by up to a
   year for roughly a quarter of people. Direction: negligible at prime ages; at 16-22, where
   earnings rise steeply, the profile is smeared by about half a year.
2. **Pooling.** A cell pools every birth year of the window observed at that age. `year` is the
   weighted mean income year; `mean_*_nominal` is the 2025-dollar mean re-expressed at
   `cpi_u_used`, so it is a true nominal figure only when `year_min = year_max` (all decennial
   census rows). `n_birth_years < 5` is flagged `partial_birth_window`: the cell then stands
   for only part of the cohort, and real wage growth makes it differ from the full window by a
   few percent in either direction.
3. **Universe.** All persons including zero earners and those out of the labor force. Census
   and ACS rows include the institutionalised (about 1% of each cell, `share_institutional`);
   CPS rows exclude them and the armed forces in barracks. Direction: CPS means slightly too
   high relative to the full population, most for young men and for the lt_hs group.
4. **Nativity in the CPS.** Birthplace is not asked before 1994, so CPS cells with income
   years before 1993 include the foreign-born (`share_nativity_unknown`, flag
   `cps_includes_foreign_born_pre1994`). `native_vs_all_census.csv` shows the native/all ratio
   of mean wages in the census is 0.99-1.03, rising with cohort. Direction: pre-1994 CPS cells
   understate native-born earnings by 0-3%. From 1994 CEPR's "foreign born" flag is used
   (2019+: born outside the 50 states/DC), which may class the Puerto Rico-born and those born
   abroad to US parents as native.
5. **Education groups.** Census/ACS: EDUCD 002-061 lt_hs (12th grade without diploma is lt_hs
   from 1990), 060 and 062-064 hs, 065-090 some college, 100+ BA. Before 1990 the census
   records years completed, so "hs" is 12 years completed and "BA" is 4+ years of college, and
   GEDs cannot be seen. CPS before 1992: years completed; from 1992: credentials. Direction:
   the 1990/1992 switch moves some people from hs to some_college and from ba_plus down; it
   shifts composition more than cell means.
6. **Education at young ages.** The `educ_group` rows use education as observed at that age
   (flag `educ_as_observed_at_age_not_final` below 30). The `*_final_educ` columns restate ages
   under 30 on a final-attainment basis: within cohort x sex x age people are ranked by current
   education and assigned to final groups in rank order to match the cohort's shares at 45-54
   (ties split proportionally); from age 30 the observed value is carried over. This is an
   assumption, not a measurement. Direction: future graduates who are still enrolled earn less
   than same-schooling peers who have left school, so young-age earnings are overstated for
   final ba_plus and some_college and understated for final hs.
7. **Top-codes** (`topcodes_by_year.csv`, and `share_topcoded_*` per cell).
   - Census 1940-1980: values at the top-code (5,001; 10,000; 25,000; 50,000; 75,000) are
     replaced by 1.5 x top-code. Census 1990: IPUMS delivers state medians above 140,000
     (business 90,000, farm 54,000); these are replaced by 1.5 x top-code to follow the brief,
     which raises the top tail relative to the delivered medians.
   - Census 2000 and ACS: delivered state means are used as is; ACS cases cannot be flagged.
   - CPS to 1988: 1.5 x the maximum recorded value where it is a mass point. CPS 1989-1995:
     the public CEPR fields are sums of two components each capped at 99,999, which cannot be
     separated, so any total of 99,999 or more gets +0.5 x 99,999. This over-adjusts totals
     that reach 99,999 without a capped component and under-adjusts when both are capped. IPUMS
     CPS carries the components and would remove this.
   - CPS 1996 on: published replacement values / rank-proximity swaps as delivered.
   - Direction overall: 1.5 x is low for a Pareto tail in the 1980s-90s, so top-group
     (ba_plus, ages 40-60) means are probably understated by a few percent before 1996, and
     there is a known upward step in CPS means at survey year 1996.
8. **Self-employment.** Business plus farm income; `mean_selfemp_*` floors each person's total
   at zero and `mean_selfemp_unfloored_*` does not. Losses are bottom-coded near -10,000 in
   every source, so the unfloored mean is too high. 1940 has no amounts (blank, flagged).
   1950 and 1960 asked one combined question (INCBUSFM).
9. **1940 and 1950.** 1940 wage income excludes self-employment and is missing (not zero) for
   a small share, who are dropped from the wage mean. 1950 income and education come from
   sample-line persons with SLWT, which is why 1950 cells are about a quarter the size.
10. **Missing ages are blank.** No interpolation. Ages with no observation in any source:
    1920 cohort 16, 22-26, 32-36; 1930 cohort 16, 22-26; 1940 cohort 16; none for 1950 and 1960.
    CPS survey years 1963, 1965 and 1970 are absent from the NBER archive, so some 1962-70
    cells rest on fewer birth years (`partial_birth_window`).
11. **Survey reporting.** Where both exist, the median CPS/census ratio of mean wages is 0.94
    (1920 cohort), 0.93 (1930), 0.95 (1940), 0.99 (1950) and 1.00 (1960)
    (`cps_vs_census_levels.csv`). Survey earnings also miss some top incomes relative to tax
    records. Direction: levels are somewhat low.

### Cross-check against published lifetime earnings (Task 1g)

`crosscheck_gksw.csv`: Guvenen, Kaplan, Song & Weidner, Appendix C Tables C.8/C.9/C.13
(CPI-deflated, 2013 dollars, converted with CPI-U), averaged over the entry cohorts matching
each birth window, against the mean of the preferred wage profile over ages 25-55.
`crosscheck_tamborini.csv`: Tamborini, Kim & Sakamoto Table 4 ratios to high-school graduates
against sums over ages 20-64 on the final-education basis. The Tamborini figures were read
through an automated page reader and should be checked against the article before the levels
are relied on.

| Cohort | Sex | Mean wage 25-55 vs Guvenen et al., all persons | Same, per person with earnings |
| --- | --- | --- | --- |
| 1930 (their 1932 only; 2 ages missing) | men / women | -6.5% / -40.8% | -0.7% / +6.9% |
| 1940 | men / women | -9.3% / -22.8% | -3.2% / +16.1% |
| 1950 | men / women | -9.3% / -11.6% | -0.8% / +14.7% |
| 1960 (their 1958 only) | men / women | -8.4% / -10.7% | +2.9% / +15.0% |

The all-persons gap is expected: their sample keeps only people with at least 15 years of
earnings above a threshold who survive to 55, and this file averages over everyone. Dividing
by the share with earnings brings men to within about 3%; for women it overshoots because
their attached-worker sample still includes part-year and low-earning years. The 1920 cohort
is outside their range.

Lifetime totals by education relative to high-school graduates, 1950 cohort (this study, sum
of means over ages 20-64, final-education basis) against Tamborini et al. (medians, column B
includes zero earners): men lt_hs 0.61 vs 0.59, some college 1.19 vs 1.11, BA+ 1.94 vs 1.57;
women lt_hs 0.48 vs 0.30, some college 1.33 vs 1.40, BA+ 2.10 vs 2.12. The larger male BA+
ratio here is in the expected direction (means against medians, no regression controls).

12. **CPS 1962-1979 (NBER raw files).** Column positions were read from scanned codebooks and
    checked against printed control counts and income identities
    (`cps_1962_1979_layouts.csv`, `cps_1962_1979_validation.csv`). Weights in 1966 and 1967
    sum to 2.0x and 0.66x the population, unexplained by the codebooks; they are rescaled to
    the interpolated 14+ population before pooling. In 1962 income was asked of six of eight
    rotation groups and only those are used. For 1962-67 the highest wage value is 99,900 in
    a single case a year, so no top-code adjustment is made; 1968-79 use 1.5 x 50,000. Losses
    in 1962-67 carry an undeciphered trailing digit 5 and are used as recorded (affects the
    unfloored self-employment mean only). Education exists in every year delivered.
13. **Small cells.** 115 of 5,292 rows have under 100 observations (flag `n_lt_100`), almost
    all ba_plus or some_college at ages 16-21, where the observed-education group barely
    exists.

## Task 2: attainment (`attainment_by_cohort.csv`)

Final shares come from the census when the window is 47-51 (1970, 1980, 1990, 2000) and from
ACS 2008-2012 single-year files for the 1960 cohort (ages 46-54). The comparison window is
ages 27-31 in the census 20 years earlier, the nearest available to the 25-29 asked for.
`window_role` distinguishes them. Direction: shares at 47-51 exceed those at 27-31 through
later completions, selective survival, and upward drift in reporting; the three cannot be
separated here. The switch from years-completed to credential coding in 1990 also sits
between the two windows for the 1940 and 1950 cohorts and inflates their some_college growth.

## Sibship size (`sibship_size_by_cohort.csv`)

Children are observed at about 8-12 in the census ten years after the cohort's central year;
size is 1 + NSIBS, weighted by children, for native-born children living with a parent.
Direction: understates completed sibship (older siblings gone, younger not yet born); the
share of children with no parent in the household is reported and excluded.

## Census wage inputs for Task 6 (`wage_ratio_and_household_workers_census.csv`)

Hourly wage = wage income last year / (weeks worked last year x hours). Hours are for the
census reference week in 1940-1970 (intervals in 1960 and 1970) and usual hours in 1980, so
hourly wages are noisy and biased up for people who worked more hours last year than in the
reference week. Private household workers are OCC1950 700-720; child-care workers cannot be
separated from them before 1970.
