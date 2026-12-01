# NLS person-year earnings files keyed by both parents' schooling

Built 2026-12-01. Scripts: `child_return/scripts/nls_*`. Rebuild with
`child_return/scripts/nls_download.sh` (about 1 minute once the zip is cached).

## What exists

| Study | Status | Output |
| --- | --- | --- |
| NLSY79 (born 1957-64) | **Built and validated** | `data/raw/child_return/nls/nlsy79_person_year.parquet` |
| NLS Young Men, Young Women, Older Men, Mature Women | **Not obtained** | none |
| HRS (incl. restricted SSA earnings link), PSID | **Not obtained** | none |

- NLSY79 source: `https://nlsinfo.org/cohort-data/nlsy79_all_1979-2022.zip` (public, no
  login; 450 MB; sha256 `efb3bbd1...ebda72d7`), linked from
  `https://www.nlsinfo.org/accessing-data-cohorts`. Kept in
  `data/raw/child_return/nls/nlsy79/bulk_zip/`; only the codebook (`.cdb`), dictionary
  (`.sdf`) and tagset are extracted. The bundled `.sas`/`.R` programs are never run.
- Original cohorts: the same page lists all four as "Currently unavailable" for bulk
  download and points to the NLS Investigator web app. The Investigator offers a guest
  (no-login) search; driving its internal request interface was started (study list and
  study selection only) and then stopped by this environment's permission policy before
  any variable search or extract. No original-cohort data or codebook was downloaded, so
  whether those surveys asked both parents' schooling is **not checked**.
- HRS / RAND HRS / PSID / ICPSR 7610 landing pages all returned HTTP 403 to an
  unmodified script client; HRS and RAND HRS public files require a registered HRS
  account. No open copy was found. The restricted HRS Social Security earnings link was
  not obtained.

## NLSY79 file layout

One row per person x survey round: 12,686 persons x 30 rounds (1979-1994 annual,
1996-2022 biennial) = 380,580 rows, including rounds with no interview
(`interviewed` = 0, incomes NaN, `weight_round` = 0, `noninterview_reason_raw` set).
Key is `(person_id, survey_year)`.

Requested columns: `study, person_id, sex, birth_year, us_born, father_educ_years,
mother_educ_years, own_educ_years_final, own_degree_final_raw, own_educ4_final,
income_year, age, survey_year, interviewed, incwage, incse, topcoded_wage, topcoded_se,
weight_round, weight_base, sample_type`.

Extra columns: `father_educ_raw`, `mother_educ_raw` (raw codes incl. negatives and 95),
`incmil`, `incwage_incl_mil`, `incwage_orig`, `incse_orig` (pre-revision top-coded
variables, 1982-2000 rounds), `topcode_value_wage`, `topcode_value_se`,
`incwage_missing_reason`, `incse_missing_reason`, `income_year_nominal`,
`income_year_source`, `interview_year`, `noninterview_reason_raw`, `sample_id_raw`,
`sample_subtype`, `race_screener_raw`, `us_born_source`, `country_of_birth_raw_1979/1983`,
`own_hgc_ever_raw`, `own_degree_ever_raw`, `own_hgc_round_raw`, `last_interview_round`,
`final_educ_age`, `own_educ4_rule`.

Every variable was located by question name and survey year in the codebook shipped in
the zip (see `child_return/outputs/nls_variable_map.csv`: 331 variables with reference
number, question text, universe, codes and top-code rule). After extraction, each of the
331 columns reproduces the codebook's counts of refusals, don't-knows, invalid skips,
valid skips and non-interviews, and its minimum and maximum, with zero mismatches.

## Rules applied (nothing imputed, smoothed or top-code adjusted)

- **Missing codes** -1 refusal, -2 don't know, -3 invalid skip, -4 valid skip,
  -5 non-interview become NaN, except where -4 means a true zero (below).
- **incwage** = `Q13-5` family ("wages, salary, commissions, or tips from all jobs,
  before deductions", past calendar year). Recorded 0 is a true zero. In the 1979-1982
  rounds the income section was asked only of respondents aged 18+ or otherwise
  independent (ever married, has a child, in college, living away from parents); the
  others are valid skips and stay NaN (5,343 / 3,759 / 2,271 / 842 persons).
- **Military pay is excluded from incwage by the question wording** and asked separately
  (`Q13-3`). It is delivered as `incmil` (0 when the gate question says none), and
  `incwage_incl_mil` = incwage + incmil. The 2018-2022 rounds have no military item;
  there `incmil` is NaN and `incwage_incl_mil` = incwage.
- **incse** = `Q13-9` family (farm or business income "after expenses"). Set to 0 when
  both gate questions (own farm, own non-farm business) are "no". No negative amounts
  exist in the file (minimum is 0 every round), so losses are not observable. Some
  respondents said yes to a gate but have a valid skip on the amount (626 person-rounds,
  mostly the 2000 and later rounds, up to 133 in one round); these are left NaN
  (`incse_missing_reason` = `gate_yes_amount_skipped`), which understates the number of
  self-employment reporters in those rounds.
- **Bracketed follow-ups** for don't-know/refused incomes (2002 onward) are not used.
- **Top-codes.** 1979-1981 rounds: no truncation note, no shared maximum, nothing
  flagged. 1982-2000 rounds: the codebook's primary variable is `..._TRUNC_REVISED`
  ("top 2% of values are replaced with the group average"); it is used for
  `incwage`/`incse`, and the older variable (wage maximum in the data 75,001 in the
  1982-84 rounds and 100,001 in 1985-88; codebook notes from 1989 describe an average
  above the old cap) is kept as `incwage_orig`/`incse_orig`.
  2002-2022 rounds: `..._TRUNC` (top about 2% replaced by their average). A value is
  flagged when it equals the round's maximum and at least two respondents share it.
  About 1.6-2.2% of valid wage values are flagged from the 1982 round on.
- **income_year.** Through the 2004 round the question names the year (survey year - 1).
  From the 2006 round the instrument reads a "past calendar year" that equals interview
  year - 1, and rounds are fielded across two calendar years, so one round carries two
  reference years (e.g. the 2014 round: 1,652 respondents report 2013 and 5,418 report
  2014). `income_year` is the recorded reference year; `income_year_nominal` is survey
  year - 1. The two halves of a round are not random subsamples (earlier interviews have
  lower earnings), and round weights are not designed for them, so pool by round or by
  age, not by single income year, from 2006 on. 45 respondents have the same reference
  year in both the 2008 and 2010 rounds. Calendar years with no interviews stay missing.
- **birth_year** from the 1979 interview; **us_born** from the 1979 country-of-birth
  item, filled from the 1983 re-ask when 1979 is missing (250 persons); 93 remain NaN.
- **Parents' schooling**: 1979 "highest grade or year of regular school" for mother and
  father, 0-20 years; code 95 (ungraded) and negative codes become NaN.
- **Own final attainment**: cumulative `HGC_EVER` and `HIGHEST_DEGREE_EVER`, kept only
  when the respondent's last interview round was at age 30 or later; otherwise NaN
  (2,277 persons, mostly the dropped oversamples). `own_educ4_final` is degree-first:
  BA/BS/MA/PhD/professional = ba_plus; associate = some_college; high-school diploma or
  equivalent = hs, or some_college if 13+ grades completed; no degree recorded = by
  grades (under 12 lt_hs, 12 hs, 13-15 some_college, 16+ ba_plus). The codebook groups
  GED with the diploma, so GED holders cannot be separated here.
- **Weights**: `weight_round` is that round's `SAMPWEIGHT` (two implied decimals
  removed); `weight_base` is the 1979 weight. Round weights sum to about 33.56 million
  every round. The documented way to weight respondents across several rounds is the
  custom weights program at nlsinfo.org/weights/nlsy79, a web form that takes either a
  set of survey years (respondents in all, or in any, of them) or a list of respondent
  IDs and returns a zip with one weight per respondent. It was not used.
- **Samples**: `sample_type` = cross_sectional (6,111), supplemental (5,295), military
  (1,280). Most of the military sample was dropped after the 1984 round (1,215
  interviewed in 1984, 186 in 1985) and the supplemental poor-white sample after the
  1990 round; both remain in the file as non-interviewed rows with reason codes 68-70.

## Validation files (`child_return/outputs/`)

- `nls_validation.csv`: per study and income year (`grouping` = income_year) and per
  round (`grouping` = survey_round): interviewed / not interviewed, weighted share with
  positive wages and weighted mean wage by sex, top-coded shares, missing parental
  schooling, binned parental schooling.
- `nls_validation_vs_cps.csv`: weighted mean wage by sex and age for the 1958-62 birth
  window against `earnings_by_cohort_age.csv` (educ_group = all, preferred = 1).
- `nls_parent_educ_distribution.csv`, `nls_attrition_by_parent_educ.csv`.
