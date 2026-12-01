# Brief 2: inputs keyed to parental education — methods note

Same conventions as brief 1 (`methods_note.md`): five native-born cohorts, CPI-U to 2025
dollars (2025 = 321.9), nominal values and deflator carried in each file, unweighted cell
sizes, cells under 100 flagged. Detailed notes from the supporting work:
`nls_person_year_methods.md` (NLSY79 build) and `task4a_child_mortality_sources.md`.

Every file has one row per cell with `cohort, group_definition, parental_group` and, at the
end, `n_unweighted, source, flag`. `group_definition` is `thirds`, `fixed`, `father` or
`mother`. Groups that are not one of the three named groups are carried, not dropped:
`unknown` (a parent is present but the schooling needed by that definition is not known,
including an absent father under `father`) and, in the census files, `no_parent_in_household`.

## What was and was not obtained

| Source asked for | Status |
| --- | --- |
| IPUMS USA 1940-1970 with parents' records attached | Obtained (extract `usa_parents`) |
| IPUMS linked 1930-1940 files | Not attempted: needs full-count extracts of both censuses (roughly 100 million records) plus the link crosswalk |
| GSS | Used (already downloaded) |
| NLSY79 | Obtained from the public bulk file on nlsinfo.org |
| NLS Young Men / Young Women / Older Men / Mature Women | Not obtained: no bulk download; the web Investigator would have to be driven interactively |
| PSID, HRS (and the restricted HRS Social Security earnings link) | Not obtained: registered logins required |
| OCG 1962/1973 | Not obtained: ICPSR login |
| AHTUS 1965/1975 | Not obtained: IPUMS Time Use registration missing |
| Mortality by parental schooling | Only the 1964-66 NCHS surveys give it; Kitagawa-Hauser and the 1960 matched study were not openly available |

Consequence: linked earnings exist only for the 1960 cohort. Earnings for 1920-1950 are the
flagged fallback.

## Task 1: `parental_groups_by_cohort.csv`, `parental_group_cutpoints.csv`

Children are native-born, in households, at the ages below; parents' schooling, income and
work come from the parents' own census records (IPUMS MOMLOC/POPLOC).

| Cohort | Observed | Limitation |
| --- | --- | --- |
| 1920 | 18-22 in 1940 | 31% had left home; the groups describe those still at home |
| 1930 | 8-12 in 1940 | |
| 1940 | 8-12 in 1950 | schooling and income were asked of one sample-line person per household |
| 1940 (alternative, `primary = 0`) | 18-22 in 1960 | both parents known, but 49% had left home |
| 1950 | 8-12 in 1960 | |
| 1960 | 8-12 in 1970 | |

Judgment calls and likely direction of bias:

1. **Years of schooling** are years completed from EDUCD (college under one year counts as
   12). The better-schooled parent is the higher of the two, or the known one.
2. **Thirds and ties.** Children are ranked by the better-schooled parent's years; a child at
   a cut value is split between the adjoining groups in the proportion that gives exact
   thirds (fractional weights, so `n_unweighted` is a sum of fractions). Cut points and tie
   shares are in `parental_group_cutpoints.csv`. For the 1960 cohort 41% of children are at
   exactly 12 years, so both cuts fall at 12 and the middle third is entirely that tie:
   thirds cannot separate families within it.
3. **1950 census (1940 cohort).** Only the sample-line parent's schooling is seen, never both.
   Children are grouped by that one parent and weighted by the parent's sample-line weight
   (halved when two parents are present, then scaled to the person-weight total). Direction:
   one parent's schooling is lower than the better of two and is a noisier ranking, so the
   fixed groups are shifted down and the gradient between groups is attenuated. Family income
   exists only when the sample-line parent is the father or a lone mother; under the `mother`
   definition it is blank.
4. **1940 census (1920 and 1930 cohorts).** There is no family income; the measure is the
   parents' wage and salary income. Farm and self-employed families show zero (the 25th
   percentile is zero in every group), which overstates the spread between groups and makes
   the spending index for these cohorts unreliable in level.
5. **1920 cohort selection.** Those still at home at 18-22 over-represent later leavers and
   students. Direction unknown in sign for income; family size is understated because older
   siblings have left.
6. **Children in the household** is 1 + own siblings present, from the child's side. It
   understates completed sibship (older siblings gone, younger not yet born).
7. **Top-codes.** Parents' wage income uses 1.5 x the top-code as in brief 1; family income
   is used as delivered.

## Task 2: `child_education_by_parental_group.csv`

GSS, US-born respondents aged 30+, parents' schooling as recalled by the respondent. Thirds
are formed by rank within the GSS cohort sample (same tie rule); fixed groups use reported
years. Standard errors are binomial with the Kish effective sample size and ignore GSS
clustering, so they are too small. `census_group_share` and `reweight_factor` give the
reweighting to Task 1 shares; `implied_cohort_share_after_reweighting` is the resulting
marginal, shown beside the census attainment share at 45-54.

8. **Recall versus record.** GSS respondents report much more parental schooling than the
   census records for the same cohorts (1960 cohort: 15% with a better-schooled parent below
   high school against 29% in the census). Rank-based thirds are robust to this. The fixed
   groups are not: a recalled "high school" parent often corresponds to a census "less than
   high school" parent, so the fixed-group matrix understates the gap between groups.
9. **Survivorship.** The 1920 and 1930 cohorts are observed only at older ages; the better
   educated are over-represented.
10. **NLSY79 columns** (`probability_nlsy79`) are given for the 1960 cohort. They show more
    "hs" and less "some_college" than the GSS because the NLSY classification is degree-first
    while the GSS one counts 13+ years without a degree as some college. 17% of the NLSY
    sample has no final attainment (last interviewed before 30) and is excluded.

## Task 3: `earnings_by_cohort_age_parental_group.csv`, `within_education_adjustment.csv`

`basis` says what each row rests on.

- **`nlsy` (1960 cohort, ages with an NLSY round):** US-born, born 1958-62, person-years with
  a recorded wage answer, zeros included, that round's sampling weight. Non-interviews are
  handled only through the round weights; the custom multi-round weights were not used.
  Military pay is excluded from the wage item (an including-military column is provided).
  Self-employment has no recorded losses.
- **`adj` (everything else):** own-education profiles from brief 1 (final-education basis)
  mixed with the Task 2 matrix, times the within-education adjustment.
- **Within-education adjustment:** NLSY79 earnings of a parental group relative to everyone
  with the same own education and sex, ages 25-55. For thirds it runs about 0.82-0.97 for the
  bottom third and 0.99-1.13 for the top third, apart from one small cell (women without
  high school, top third) at 1.67. It is carried
  unchanged to the 1920-1950 cohorts, which is an assumption. It is reported separately, and
  `fallback_mix_*` gives the profile with it switched off.
- **Calibration.** `calibration_ratio_before_rescaling` is the census-share-weighted sum over
  groups divided by the all-education CPS/census profile. Averaged over ages 25-55 it is
  0.99 (1920), 1.11 (1930), 1.05 (1940), 1.02 (1950) and 1.10 (1960, where NLSY79 wages run
  above the CPS). Main columns are divided by it; `*_uncalibrated` columns are not.

Check on the fallback: for the 1960 cohort, mean wage at ages 25-55 in the top third relative
to the bottom third is 1.75 in NLSY79, 1.71 from the adjusted fallback and 1.41 from the
unadjusted mix. The adjustment is therefore doing most of the work in reproducing the linked
gradient, and turning it off understates the spread by roughly half.

11. **Mixed bases within the 1960 cohort.** NLSY79 is biennial after 1994, so alternate ages
    use the fallback. Both are calibrated to the same average, but the group spread differs
    slightly between adjacent ages.
12. **NLSY income years.** From the 2006 round a round mixes two income years; cells are
    pooled by age. In 1979-82 income was asked only of respondents 18+ or independent, so
    ages 16-19 overstate earnings.
13. **Fallback bias.** The transition matrix inherits the GSS recall problem (item 8) under
    the fixed definition, and young ages use the rank-mapped final-education profiles from
    brief 1. Direction: fixed-group spreads understated; thirds less affected.
14. **Unknown group** combines survey respondents who could not report either parent's
    schooling with, on the census side, children with no parent in the household. These are
    not the same population; treat the unknown rows as indicative only.

## Task 4: `survival_by_parental_group.csv`

- **Birth to 25.** The only schooling gradient found is infant mortality by mother's and
  father's education in the 1964-66 NCHS surveys (legitimate births). Relative risks are
  mapped by rank: each parental group takes the average relative risk over the rank interval
  it occupies in its own cohort, so the bottom third has relative risk 1.32 and the top third
  0.81 in every cohort. The better-schooled-parent definitions use the geometric mean of the
  mother and father gradients. The same relative risk is applied at every age to 25.
  Cohort-average survival is built from national age-specific death rates (NCHS HIST290 for
  1900-49; Health, United States for 1950, 1960, 1970 and 1980-89, interpolated between).
- **Assumptions, not measurements:** that the 1964-66 rank gradient held for children born
  1918-52, and that it applies after infancy. Alternative columns give no gradient after age
  1 and the log relative risk scaled by 0.5 and 1.5. Excluding births outside marriage
  probably understates the 1964-66 gradient.
- **After 25.** Own-education survival ratios mixed with the transition matrix; flagged as
  derived. `survival_ratio_to_cohort_average` is cumulative from birth;
  `survival_ratio_from_25_only` isolates the adult part.

## Task 5: `parental_time_by_parental_group.csv`

Price only. Hourly wage is wage income divided by weeks worked last year times hours in the
census reference week, for wage and salary workers, trimmed at the 1st and 99th percentiles,
relative to the all-worker mean in the same census. The potential wage of mothers uses the
mother's own wage where she has one and otherwise the mean wage of working women with the
same schooling (under, at, or above 12 years). Direction: working mothers are selected, so
the potential wage of non-working mothers is probably overstated. Quantity (time diaries by
parents' schooling) is blank: AHTUS was not obtainable.

## Task 6: `child_spending_by_parental_group.csv`

Spending per child relative to the cohort average is the child-level mean of (family income
/ cohort mean) raised to the elasticity (0.483; 0.358 and 0.610 in extra columns), normalised
to a cohort mean of one. A second column applies the USDA per-child family-size factors (one
child x1.27, two x1.00, three or more x0.76). Within-group dispersion of income is given as
percentiles and a coefficient of variation. Because the function is concave, the child-level
mean is closer to one than the group-mean-income shortcut, which is also reported. For the
1920 and 1930 cohorts income is wages only (item 4), so those rows should be used with care.
