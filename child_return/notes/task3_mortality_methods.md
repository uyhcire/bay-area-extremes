# Task 3 — survival by education: methods, mappings and judgment calls

Output: `child_return/outputs/survival_by_education.csv` (160 rows = 5 cohorts x 4 education groups x ages 30..65).

`survival_ratio_to_cohort_average` = P(survive from exact age 25 to age x | education group) / P(survive 25 to x | all education), sexes combined.

Scripts (run in this order, all with `python3 -I`):

| Script | What it does |
| --- | --- |
| `child_return/scripts/task3_00_download.sh` | Records every download (default curl client, no credentials). |
| `child_return/scripts/task3_layout.py` | Parses the `INPUT` statement of NCHS SAS read-in programs as text to get column positions. Nothing downloaded is executed. |
| `child_return/scripts/task3_01_build_person_file.py` | Harmonises NHIS 1986-2018 person files and merges the public-use Linked Mortality Files (LMF). |
| `child_return/scripts/task3_02_survival_by_education.py` | Builds hazards, survival ratios, the output CSV and the QA tables. |
| `child_return/scripts/task3_published_inputs.csv` | The only transcribed numbers (16 NLMS ratios), with source. |

QA tables in `child_return/outputs/`: `task3_qa_cells.csv` (every cohort x sex x group x single-age cell with unweighted deaths and person-years), `task3_qa_level_check.csv`, `task3_qa_cohort_educ_mix.csv`. Per-survey-year record counts: `data/raw/child_return/task3/derived/qa_by_survey_year.csv`.

## 1. What is computed from microdata and what is transcribed

**Computed from microdata (NHIS-LMF).** All 33 NHIS person files 1986-2018 and all 33 public-use LMF files (mortality follow-up through 2019-12-31) were downloaded from `ftp.cdc.gov`. 3,245,924 person records; every one of the 3,053,374 LMF records matched a person record on PUBLICID (100%). 1,811,199 persons aged 25+ at interview and eligible for follow-up were kept, with 433,989 deaths.

**Transcribed (16 numbers).** NLMS 1979-85 ratios of actual to expected deaths (x100) by years of schooling, white men and white women aged 25-64, from Preston & Taubman (1994), "Socioeconomic Differences in Adult Mortality and Health Status", in *Demography of Aging* (National Research Council), Table 8-2, p. 286 (derived from Rogot et al. 1992a, Table 6). I read them off the page scan `https://nap.nationalacademies.org/books/4553/gif/286.gif`:

| Years of school | 0-4 | 5-7 | 8 | 9-11 | 12 | 13-15 | 16 | 17+ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| White males 25-64 | 119 | 134 | 121 | 124 | 98 | 92 | 70 | 58 |
| White females 25-64 | 143 | 127 | 120 | 109 | 94 | 94 | 78 | 83 |

Cross-check: Table 8-3 of the same chapter is machine-readable text on `https://www.nationalacademies.org/read/4553/chapter/9` and gives 124 / 98 (males 9-11 / 12) and 109 / 94 (females), matching the scan.

**Baseline death rates for pre-1986 ages** (read by script, not transcribed): Health, United States 2017, Table 21, death rates by sex and 10-year age group for 1950, 1960, 1970 and annually 1980-2016 (`.../Publications/Health_US/hus17tables/table021.xlsx`).

## 2. Which estimates were mapped to which cohort ages

The LMF only records deaths in 1986-2019. Own-cohort microdata is used from single age `max(25, 1985 - cohort)` up to age 64, or up to age 56 for the 1960 cohort.

| Cohort (born) | Ages from published ratio x national rates | Ages from own-cohort NHIS-LMF | Ages borrowed |
| --- | --- | --- | --- |
| 1920 (1918-22) | 25-64 (calendar 1945-1984) | none | none |
| 1930 (1928-32) | 25-54 (1955-1984) | 55-64 (deaths 1986-1997) | none |
| 1940 (1938-42) | 25-44 (1965-1984) | 45-64 (deaths 1986-2007) | none |
| 1950 (1948-52) | 25-34 (1975-1984) | 35-64 (deaths 1986-2017) | none |
| 1960 (1958-62) | none | 25-56 (deaths 1986-2019) | 57-64 from the 1950 cohort at the same ages (deaths 2005-2017) |

The exact text for each row is in the `period_years_used` column.

**Published segment.** For each sex and single age x in the segment, the group hazard is `RR_g x m_nat(sex, age group of x, year = cohort + x)`.
- `m_nat` is the national rate for the 10-year age group, linearly interpolated between 1950, 1960, 1970 and 1980, annual after 1980. Years before 1950 (1920 cohort, ages 25-29) use the 1950 rate.
- `RR_g` is the NLMS 1979-85 ratio, held constant over all ages 25-64 and all calendar years before 1986. The eight NLMS categories are collapsed to four groups (0-11 = lt_hs, 12 = hs, 13-15 = some_college, 16+ = ba_plus) using each cohort's own weighted distribution of years of schooling by sex in NHIS 1986-96, and re-based so the cohort's education-mix-weighted average ratio is 1 (`task3_qa_cohort_educ_mix.csv`).

**Microdata segment.** Each person contributes exposure from interview to death or 2019-12-31, split into single years of age using birth month and year. Hazard = weighted deaths / weighted person-years per cohort x sex x group x single age; survival = exp(-sum of hazards). "All education" within a sex includes persons with unknown education (1.3%).

**Raw versus smoothed.**
- `survival_ratio_to_cohort_average` uses the single-age hazards as they come.
- `survival_ratio_smoothed` replaces the group hazards in the microdata segment by one standardised mortality ratio per 10-year age band (25-34, 35-44, 45-54, 55-64) times the all-education single-age hazard.
- The published segment is identical in both columns. No time interpolation of published ratios was done, because only one pre-1986 period estimate was obtained.

## 3. How sexes were combined

Ratio = (0.512 x S_group,male + 0.488 x S_group,female) / (0.512 x S_all,male + 0.488 x S_all,female), with every survival measured from age 25. Sex-specific ratios are in `ratio_male` and `ratio_female`.

- I used 51.2 / 48.8 **at age 25**, not at birth. I could not get sex-specific cohort survival to 25: SSA was unreachable and the national table starts in 1950. Males die more before 25, so the true male share at 25 is slightly below 51.2%. Male gradients are steeper, so the combined ratios are very slightly too far from 1; the effect is far smaller than the other uncertainties.
- The same sex weights are used for every education group. In fact the male share differs by group (in the 1920-1950 cohorts men are over-represented in ba_plus, women in hs). With group-specific shares, ba_plus would have somewhat lower absolute survival and hs somewhat higher. Use the sex-specific columns if the model wants a different convention.

## 4. Harmonisation details

- **PUBLICID.** 1986-2003: record columns 3-16. 2004: SRVY_YR + HHX + FMX + FPX in columns 3-16. 2005-2018: SRVY_YR + HHX + FMX + FPX from their own columns. Verified by the 100% match.
- **1986 layout.** The 1986 SAS program names fields `PX_25` and so on; I assumed the same columns as 1987-96 (sex 25, age 27-28, birth month 34-35, birth year 36-39, education 51-52). The resulting distributions look right, but I did not read the 1986 codebook.
- **Education 1986-96.** Years of school completed: 0-11 = lt_hs, 12 = hs, 13-15 = some_college, 16-18 = ba_plus. GED holders cannot be identified and are presumably coded 12.
- **Education 1997-2018.** Credential based: codes 0-12 (including "12th grade, no diploma") = lt_hs; HS graduate and GED = hs; some college and associate degrees = some_college; bachelor's and above = ba_plus. The public file's top categories changed over time (master's, professional and doctoral are pooled in some years), which does not affect four groups.
- **Break in 1997.** The hs share drops from 35.4% (1996) to 30.1% (1997) and some_college rises from 19.6% to 25.4%, because "some college" now includes people with less than one completed year. Cohort cells pool both definitions. The hs / some_college boundary is therefore blurred; lt_hs and ba_plus are barely affected.
- **Education measured at interview, age 25+ only.** Later upgrading is ignored.
- **Birth cohort.** From birth year and month when present (91.6% of records); year only (3.8%); otherwise interview date - age - 0.5 (4.6%, including all of 2017-18, which have no birth year). The last group can be misassigned across a cohort-window edge by up to a year. Records with top-coded age were dropped (24,326, all older than 65 in the relevant cohorts).
- **Interview date.** Mid-quarter; 2004 quarter taken from the household file.
- **Date of death.** Mid-quarter of the LMF quarter and year. The public-use LMF perturbs date of death for a subset of decedents; this adds small noise to age at death and no known directional bias.
- **Weights.** LMF eligibility-adjusted weight (`WGT_NEW`); `SA_WGT_NEW` in 2015-18, when only sample adults are linked; NHIS `WTFA` in 1986, where the LMF carries no adjusted weight.
- **Ineligible records.** Dropped (about 2% of persons aged 25+ in 1986-96, about 6-14% in 1997-2005, about 2-7% in 2006-18).

## 5. Judgment calls and likely direction of bias

1. **One published period for all pre-1986 years.** NLMS 1979-85 ratios are applied to calendar years 1945-1984. Preston & Taubman (same chapter) and the PRB bulletin by Hummer & Hernandez (2013) both state that differentials widened for men between 1960 and the 1980s and did not widen (or narrowed) for women aged 25-64. So for the 1920-1940 cohorts the male gradient at young and middle ages is probably overstated and the female gradient possibly understated. Net effect for sexes combined: probably a modest overstatement of the gradient for the 1920 and 1930 cohorts. I could not obtain the Kitagawa-Hauser 1960 table from a source I could read myself, so I did not use it.
2. **White ratios applied to all races.** The Black ratios in the same table show a similar slope. Bias is small and of unknown sign.
3. **One ratio for all ages 25-64.** Relative differentials are larger at younger ages, so the ratio is slightly too close to 1 at ages 30-45 and slightly too far at 55-65 within the published segment. The effect on survival to 65 is small because the ratio is death-weighted.
4. **13+ split from the NLMS table.** The 13-15 / 16 / 17+ detail comes from the same Table 8-2; no extra assumption.
5. **Cohort education mix from survivors.** The mix is measured in 1986-96, at ages 64-78 for the 1920 cohort. Low-education members are under-represented by then. This slightly understates the cohort-average normaliser, pushing all four ratios slightly toward lower survival.
6. **National rates in 10-year age steps and decade interpolation.** This affects only the level used to turn a hazard ratio into a survival ratio. All published segments end on a decade boundary, so the step shape largely cancels. Using the 1950 rate for 1945-49 slightly understates mortality, so the ratio is slightly too close to 1 for 1920 at ages 30-35.
7. **NHIS covers the civilian non-institutional population at interview.** People in institutions, who are disproportionately low-education, are excluded and respondents are healthier than average in the first years of follow-up. This understates low-education mortality, so ratios are biased toward 1. The level check partly supports this for men: over full 10-year bands NHIS all-education male rates are 4-15% below national rates in the 1940-1960 cohorts (3% above in the 1930 cohort), while female rates range from 1% below to 12% above.
8. **1960 cohort, ages 57-64 borrowed from the 1950 cohort.** Gradients have been widening (also Case & Deaton's theme), so the 1960 values at ages 60 and 65 are probably too close to 1.
9. **Partial cohort coverage at the first observed ages.** For example the 1950 cohort at ages 35-37 is observed only for its younger birth years. This adds noise, with no clear bias.
10. **Proportional mixing of survey years.** Each survey year enters with its own weights; years with larger samples do not get extra weight beyond that.

## 6. Cell sizes

Unweighted deaths and persons behind each row are in `n_deaths_unweighted` and `n_persons_unweighted` (both sexes, the group's microdata ages below the row's age, including borrowed-cohort deaths, which are also shown separately). Blank means no microdata.

- 80 rows are `published_only_no_microdata`: all 32 rows of the 1920 cohort, 1930 up to age 55, 1940 up to age 45, 1950 up to age 35.
- 16 rows have fewer than 100 deaths (`lt100_deaths`): the first microdata row or two of each cohort — 1930 some_college and ba_plus at 60; 1940 all groups at 50; 1950 all groups at 40; 1960 all groups at 30 and some_college / ba_plus at 35.
- No row with microdata has fewer than 100 persons.
- Rows at age 65 rest on 261-8,695 deaths per group for 1930-1960.

## 7. Sources that could not be used

- **SSA Actuarial Study 120, Table 7.** `https://www.ssa.gov/oact/NOTES/as120/LifeTables_Tbl_7.html` and the 1920 decade page returned HTTP 403 to the plain client. I did not retry with a disguised client. **The sanity check of all-education survival against SSA was therefore not done.** The levels I used are in `all_educ_survival_25_to_age_used` (and by sex) so the model owner can compare. The substitute check against national period rates is `task3_qa_level_check.csv`; its partial bands (1960 at 55-56 and 25-34) are not meaningful because the national rate is a 10-year average.
- **NLMS public-use file.** The Census NLMS pages are reachable, but I found no direct download on the pages fetched; not obtained and not pursued.
- **IPUMS NHIS.** Not used, as instructed.
- **Meara, Richards & Cutler (2008).** PubMed Central served a browser-verification page to curl. One read through the WebFetch tool returned a model-made summary (life expectancy at 25 for two education groups only). No number from it is used.
- **Hendi (2015, IJE)** and **Case & Deaton (2021, PNAS).** Publisher pages returned 403. Not used. I did not locate the NBER version of Case & Deaton.
- **Kitagawa & Hauser (1960 matched records).** The *Demography* article at Duke University Press returned 403 and the PMC table that reproduces their ratios was behind the verification page. Not used.
- **Pappas et al. (1993, NEJM).** Only an abstract-level copy was found. Not used.
- Other files that were downloaded and turned out to be irrelevant were deleted.
