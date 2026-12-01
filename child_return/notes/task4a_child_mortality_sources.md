# Task 4a — published evidence on US infant and child mortality by parents' schooling

Purpose: inputs for survival from birth to exact ages 1, 5, 15 and 25 by parental
schooling group, relative to the cohort average, for US-born cohorts 1920, 1930,
1940, 1950, 1960 (5-year windows centred on those years).

- Transcribed table: `child_return/inputs/task4a_child_mortality_by_parent_schooling_transcribed.csv`
  (377 rows, one per published estimate, values exactly as printed).
- Builder with arithmetic checks: `child_return/scripts/task4a_build_transcribed.py`
  (run with `python3 -I`; 129 checks, 2 fail — both are an inconsistency inside the
  source, Mare 1982 Table 6, described below).
- Re-fetch script: `child_return/scripts/task4a_download.sh`
  (downloads go to `data/raw/child_return/task4a/<source>/`, git-ignored).

Status words used below: **verified** = read this session in the fetched document;
**my arithmetic** = computed here from transcribed numbers (not in the CSV);
**assumed** = no document supports it; **recollection** = from memory, not checked.

## The short version

1. There is exactly one national source of infant mortality by parents' years of
   schooling that touches the five cohorts: the 1964-66 National Natality / National
   Infant Mortality Surveys (NCHS Series 22 No. 14). It is 4-6 years after the 1960
   cohort's birth.
2. For the 1920-1950 cohorts no published tabulation of infant or child mortality by
   parents' years of schooling was found. The nearest things are literacy (1900 census;
   Baltimore 1915) and father's earnings (seven cities, 1911-15).
3. For ages 1-19 the only source by parental schooling is Mare (1982), a June 1975 CPS
   analysis of children born 1955-75, with a two-way split of mother's schooling
   (<12 vs 12+ grades) and serious undercount of deaths.
4. Nothing was found for ages 20-24 by *parents'* schooling.

So the relative survival ratios for 1920-1950, and for ages 1-25 in every cohort, rest
on assumptions. The recommendation at the end says which ones and why.

## Sources obtained and transcribed

### 1. NCHS Series 22 No. 14 — MacMahon, Kovar & Feldman (1972) — 226 rows
`https://www.cdc.gov/nchs/data/series/sr_22/sr22_014acc.pdf` (the brief's
`sr22_014.pdf` is a 404; the `acc` file is the live one).

- **Measures:** infant deaths per 1,000 legitimate live births by education of father
  and of mother (five classes: 8 or less, 9-11, 12, 13-15, 16+), by race, by sex
  (Table 1), both sexes at all incomes (Tables 2, 3), and by age at death — under
  1 day, 1-6 days, 7-27 days, 1-5 months, 6-11 months (Tables 11, 12). Estimated
  average annual births (thousands) per class are printed and transcribed.
- **Coverage:** United States, legitimate live births 1964-66. Illegitimate births are
  excluded (questionnaires were not sent to those mothers). Response rates 88 percent
  (NIMS) and 89 percent (NNS); missing items imputed (**verified**, Appendix I).
- **Headline gradient (verified digits):** all races, by mother's education: 35.2 /
  27.7 / 19.5 / 15.9 / 20.0 against 23.0 for all levels. By father's education:
  33.0 / 27.4 / 19.0 / 20.6 / 17.4. White, mother: 32.0 / 24.6 / 18.0 / 15.0 / 19.6
  against 20.8. The gradient is much steeper after the first month: white infants of
  mothers with 8 years or less had 7.1 + 3.6 deaths per 1,000 at 1-11 months against
  3.5 + 1.5 for all levels, while under 28 days it is 11.4 + 6.7 + 3.2 against
  9.1 + 5.3 + 1.4.
- **My arithmetic:** mothers with under 12 years versus 12 or more, all races, pooled
  with the printed birth counts: about 30.2 against 18.9 per 1,000, a ratio of about 1.6.
- **Cohort mapping:** infancy of the 1960 cohort (born 1958-62), observed 4-6 years late.
- **Likely bias:** (a) excluding illegitimate births removes a high-mortality,
  low-schooling group, so the gradient for all births is probably understated;
  (b) sampling error is large in small cells — the rise at 16+ years for mothers
  (20.0 after 15.9) and the Black rows should not be read as real structure;
  (c) the published "all levels" rate (23.0) is for legitimate births, below the
  all-births national rate, so use the table's own all-levels figure as denominator;
  (d) parental schooling is at the time of the birth.
- **Transcription:** digits read from rendered page images, cross-checked with the PDF
  text layer. The text layer is wrong in at least two cells of Table 1 (598 for 599,
  38.9 for 39.9); the image and the column total settle both. Birth counts sum to
  printed totals; birth-weighted category rates reproduce the printed all-levels rate;
  age-at-death components sum to the under-1 rate.

### 2. Preston & Haines (1991), *Fatal Years*, chapter 3 — 37 rows
`https://www.nber.org/system/files/chapters/c11543/c11543.pdf`

- **Measures:** child mortality index (actual / expected child deaths, West level 13
  standard) and the q(5) the authors derive from it, by literacy of wife, husband and
  the couple (Table 3.1 panel 5); ratio of illiterate to literate women's index by
  race/nativity and urban/rural (Table 3.6).
- **Coverage:** currently married women married 0-24 years in the 1900 census sample;
  deaths fall roughly 1885-1900.
- **Headline (verified):** index 1.3467 for illiterate wives against 0.9382 for
  literate (all 1.0088); q(5) 0.25748 against 0.17937 (all 0.19287). Ratio 1.44
  overall, 1.47 for native whites of native mothers, 1.03 for Blacks.
- **Cohort mapping:** none of the five. It is 20-35 years before the 1920 cohort's
  infancy. Useful only as a statement of how large a schooling-type gradient was
  before the mortality decline.
- **Likely bias:** literacy is a two-way split with about one wife in eight
  illiterate, heavily confounded with race and nativity; the index pools mortality up
  to about age 20 and expresses it as q(5); only surviving, currently married mothers
  report. The authors themselves say the 1900 census has no years of schooling (p.117).

### 3. Rochester (1923), Children's Bureau Pub. 119, Baltimore — 22 rows
`https://archive.org/download/infantmortalityr00roch/infantmortalityr00roch.pdf`

- **Measures:** infant deaths per 1,000 live births by literacy of mother, for all
  mothers and by color/nativity (Table 127); actual and expected deaths among infants
  of illiterate mothers once father's earnings and nationality are held fixed (Table 128).
- **Coverage:** legitimate live births in Baltimore in 1915.
- **Headline (verified):** 130.6 for illiterate against 100.5 for literate mothers.
  Standardised for father's earnings and nationality the excess disappears: 118 actual
  deaths against 119.9 expected. Among native white mothers it does not: 23 against 14.9.
- **Cohort mapping:** nearest schooling-type evidence to the 1920 cohort (5 years before).
- **Likely bias:** one city, one year; literacy not years of schooling; 10 percent of
  mothers illiterate, mostly immigrant or Black, so the crude contrast mixes in
  nativity (some immigrant groups had low infant mortality).

### 4. Woodbury (1925), Children's Bureau Pub. 142 — 18 rows, NOT schooling
`https://archive.org/download/causalfactorsini00unit/causalfactorsini00unit.pdf`

- **Measures:** infant and neonatal deaths per 1,000 live births by father's annual
  earnings (Table 134). The report has no parental schooling or literacy tabulation
  (**verified** by full-text search of the OCR; Preston & Haines p.117 say mother's
  literacy was dropped from the final report as a weak correlate).
- **Coverage:** 21,536 live births in seven cities, 1911-15.
- **Headline (verified):** 166.9 under $450, falling to 59.1 at $1,250 and over; all
  110.0. Neonatal 55.8 falling to 33.1-38.2; all 44.4.
- **Cohort mapping:** 1920 cohort, 5-9 years early, urban only.
- **Likely bias as a stand-in for schooling:** overstates. Earnings in the year of
  birth sort families more sharply on current resources than schooling does, and the
  cities were chosen as industrial towns.
- Rows are flagged `NOT SCHOOLING` in `schooling_category_as_published`.

### 5. Mare (1982), AJPH 72(6):539-547 — 48 rows
`https://pmc.ncbi.nlm.nih.gov/articles/PMC1650137/`

- **Measures:** percentage of children dead by June 1975 by mother's schooling (<12,
  12+ grades), race, sex and years since birth (Table 2); the same for whites with an
  all-schooling total (Table 4, families reporting income); estimated nqx for whites
  for ages 0-5, 5-10, 10-15, 15-20 by mother's schooling (Table 6).
- **Coverage:** June 1975 CPS fertility supplement; 40,290 children born in the 20
  years before the survey, 780 reported dead.
- **Headline (verified digits):** white males, nqx x 100, <12 against 12+: 2.54 / 1.98
  at 0-5; 0.32 / 0.20 at 5-10; 0.31 / 0.18 at 10-15; 0.59 / 0.36 at 15-20. White
  females: 1.86 / 1.48; 0.19 / 0.13; 0.16 / 0.13; 0.29 / 0.20.
- **Cohort mapping:** children born 1955-75, so it brackets the 1960 cohort and is the
  only evidence on ages 1-19. Nothing here for 1920-1950.
- **Likely bias:** the author states deaths are undercounted by about 25 percent for
  whites and about 50 percent for Blacks, that only the first three and last two
  children of each woman are covered, and that differentials may be attenuated.
  Table 6 is model-based (undercount adjustment plus Coale-Demeny West tables), not a
  tabulation. Mothers must be alive and in the CPS in 1975.
- **Internal inconsistency, unresolved:** in Table 6 the printed ln(alpha) for ages
  0-5 is .319 (males) and .278 (females), but the printed q's give .255 and .232; all
  other rows agree within rounding. Digits were re-read twice from an enlarged scan.
  The published erratum (AJPH 72(10):1106, fetched) only corrects a grant number.
  Either the 0-5 q's or the 0-5 ln(alpha)'s are misprinted; I cannot tell which.
- **Scan quality:** PMC page scans are 816 x 1088 pixels. Digits are legible when
  enlarged and Table 2 passes the ln(alpha) recomputation in all 12 rows, but this is
  the lowest-resolution source in the set.

### 6. NCHS, *Health, United States, 1995*, Table 21 — 18 rows
`https://www.cdc.gov/nchs/data/hus/hus95.pdf`

- **Measures:** infant deaths per 1,000 live births by mother's education (<12, 12,
  13+), 1983 and 1983-85 birth cohorts, all / white / Black, from the national linked
  birth and infant death files. Born-digital text.
- **Coverage:** mothers aged 20 and over; 47 States and DC (no California, Texas,
  Washington).
- **Headline (verified):** 1983 cohort, all mothers: 16.2 / 10.5 / 8.2.
- **Cohort mapping:** none (23 years after the 1960 cohort). It shows the relative
  gradient did not close after 1964-66. No all-education figure is printed.
- **Likely bias:** dropping teenage mothers removes high-mortality, low-schooling births.

### 7. Singh & Yu (1996a, 1996b), AJPH 86(4) — 8 rows, NOT schooling
`https://pmc.ncbi.nlm.nih.gov/articles/PMC1380550/`, `.../PMC1380561/`

- National Longitudinal Mortality Study, 1979-85. Hazard ratios by **family income**
  for ages 1-4, 5-14 (text) and 15-24 (Table 2). The childhood paper's only education
  variable is a county-level regressor; the youth paper's education rows are the
  youth's own schooling at ages 20-24. Neither has parental schooling (**verified** by
  reading the pages).
- **Headline (verified):** ages 15-24, family income under $10,000 against $25,000 and
  over: crude hazard ratio 1.67 (95% CI 1.30, 2.15). Ages 1-4: "3" and 3.4 for the two
  lower income classes, on 42 deaths.
- **Cohort mapping:** none directly (children born about 1955-84). Included because it
  is the only thing found for ages 15-24 by a household characteristic.

## What I could not obtain, or obtained and found empty

| Item | Outcome |
| --- | --- |
| Kitagawa & Hauser (1973), *Differential Mortality in the United States*, infant chapter | Internet Archive copy is access-restricted (lending, login). Not obtained. **Recollection, unchecked:** its infant chapter rests on the same 1964-66 surveys as source 1. |
| Shapiro, Schlesinger & Nesbitt (1968) | Internet Archive copy access-restricted. Not obtained. |
| NCHS 1960 live-birth cohort linked study by socioeconomic status | NCHS Series 3 No. 4 (*Infant and Perinatal Mortality in the United States*, 1965) fetched; full-text search finds no tabulation by parents' education. I did not go through the Series 20 volumes on the 1960 cohort one by one. |
| 1910 census child mortality by literacy (Preston, Ewbank & Hereward 1994, in *After Ellis Island*) | Not open. NBER Historical Working Paper 85 (Haines & Preston, 1900 and 1910 public use samples) fetched: scanned, no text layer; its tables are by race and nativity only, judged from low-resolution contact sheets of every page. Nothing transcribed. |
| 1940 census children surviving | **Verified** on the IPUMS variable pages: CHSURV exists for 1900 and 1910 only; CHBORN exists for 1940 and 1950 (ever-married sample-line women). See next section. |
| PMC PDFs of AJPH back issues | PMC article pages and PDFs return a bot challenge to a script client; not circumvented. Article pages were read with the session's web-fetch tool, which listed per-page scan images on the NCBI CDN; those were downloaded with a plain client. Europe PMC also blocked. |
| HathiTrust | 403 to a script client; not used. |
| Singh & Kogan (2007), AJPH | Identified (PMC1963300) but not fetched. **Recollection:** uses an area deprivation index, not parental schooling. |
| NCHS linked-file reports of the 1980s with finer education detail | Only the *Health, United States, 1995* summary table was fetched. |
| NCHS Series 22 No. 13 | Fetched; it is about expected additional children, not mortality. Nothing transcribed. |
| Anything by parents' years of schooling for births between 1916 and 1963 | None found. |

## What the 1940 census can and cannot do

The 1940 (and 1950) census asked sample-line ever-married women for children ever
born but not children surviving, so the Brass-type indirect estimates used for 1900
and 1910 cannot be made. Own-children methods do not fill the gap:

- Own-children fertility estimation reverse-survives the children found in the
  household. It needs child mortality as an input; it does not produce it.
- Comparing children ever born with own children present does not isolate deaths,
  because children also leave the household, and they leave at ages and rates that
  differ by parents' schooling. For young mothers the gap is small and noisy; for
  older mothers it is mostly leaving home.
- Children ever born is a sample-line item, so the matched sample is small.

1940 is the first census with years of schooling, so it gives the parental schooling
distribution for the 1940 cohort's parents, but nothing on mortality by schooling.
This paragraph is reasoning, not a finding from a fetched source, apart from the
variable availability.

## Recommendation

### Which estimates for which cohort and age

| Cohort | Infant (0-1) | Ages 1-5, 5-15, 15-25 |
| --- | --- | --- |
| 1960 | Source 1 directly: group rate over the table's all-levels rate, by mother's education (father's as a check). | Same relative risk of death as in infancy, applied at every age to 25 (see below). |
| 1950 | Source 1 relative risks, **assumed** unchanged, mapped by rank (see below). | As 1960. |
| 1940 | As 1950. | As 1960. |
| 1930 | As 1950. Wider sensitivity range. | As 1960, wider range. |
| 1920 | As 1950, with sources 3 and 4 as bounds on plausibility, not as inputs. | As 1960, wider range. |

Reasons:

1. **Use source 1 for every cohort because nothing else is by years of schooling.**
   The alternative for 1920 would be to borrow the earnings gradient (source 4) or
   the literacy gradient (sources 2, 3). Both measure a different thing. Source 3
   shows that in 1915 Baltimore the literacy contrast vanishes once earnings and
   nationality are held fixed, and source 4's author dropped literacy altogether, so
   the early evidence does not support a schooling gradient steeper than the
   1964-66 one; it does not rule one out either.
2. **Map by rank in the parental schooling distribution, not by years.** In 1964-66,
   8 years or less was the bottom 12 percent of mothers and 16 percent of fathers (my
   arithmetic from the printed birth counts). For the 1920 cohort's parents it was the
   majority. Carrying the "8 years or less" relative risk across by years would give
   most of the 1920 cohort the penalty that belonged to a small disadvantaged tail.
   Read the 1964-66 classes as cumulative shares of births, then read off the relative
   risk at the shares occupied by each of the model's parental groups in each cohort.
3. **Mother's or father's education:** the two give similar gradients. Use whichever
   matches how the model's parental groups are defined, and the other as a check.
   The mothers' 16+ class (20.0) is out of line with 13-15 (15.9) and is probably
   sampling noise; I would merge 13-15 and 16+ using the printed birth counts.
4. **Race:** the table's all-races rows already embed the race composition of each
   schooling class in 1964-66. If the model's groups are not race-specific, use all
   races; if they are, use the white rows and treat Black rows as too noisy to use
   beyond the three-class version in Tables 11 and 12.

### Ages 1 to 25, where only infant mortality is published

Recommended central assumption: **the relative risk of death at ages 1-25 equals the
group's relative risk in infancy** (proportional hazards from birth to 25).

Support, all for cohorts born about 1955-75:

- Mare's Table 6 ratios of q for mothers under 12 grades to 12 or more are 1.6 to 1.7
  for white males and 1.2 to 1.5 for white females at ages 5-20 (my arithmetic from
  printed q's). The same two-way split of source 1's infant rates gives about 1.6.
  So for the cohort where both exist, child-age gradients are about the size of the
  infant gradient for boys and somewhat smaller for girls.
- Within infancy the gradient steepens with age (source 1, Tables 11-12), and deaths
  at 1-4 resemble post-neonatal deaths in cause. That argues against assuming a
  *smaller* gradient at 1-4 than in infancy.
- At 15-24 the only evidence is by family income (source 7): about 1.7 for the lowest
  against the highest class.

Alternatives to run as sensitivity:

- Low: no gradient after age 1 (relative risk 1 at ages 1-25).
- High: post-neonatal relative risks from source 1 Tables 11-12 at ages 1-5, infant
  relative risks after.

How much this matters differs by cohort. For 1950 and 1960 deaths between 1 and 25
are few relative to infant deaths, so the survival ratio to 25 is driven by the infant
gradient. For 1920 and 1930 deaths between 1 and 25 were a large share of all deaths
before 25, so the unverified proportional-hazards assumption carries much of the
result. That statement about cohort levels is general knowledge, not something I
checked against a life table in this task.

### Sensitivity range for the gradient itself

For 1960 use the 1964-66 relative risks as they stand. For earlier cohorts I suggest
scaling the log relative risks by 0.5 and 1.5 as low and high cases, widest for 1920
and 1930. The factors are a judgement, not an estimate. The case for "steeper
earlier" is source 4 (extremes 166.9 against 59.1); the case for "flatter earlier" is
sources 2 and 3 (literacy ratio 1.44 in 1900, about 1.0 after controls in 1915) and
the argument in *Fatal Years* that knowledge about child care was not yet differentially
available — the last is **recollection** of the book's theme, not a passage I
transcribed.

## What I am unsure about

- Whether the relative gradient by schooling rank was stable from 1920 to 1964. No
  evidence either way was found. This is the largest uncertainty.
- Whether excluding illegitimate births in source 1 understates the gradient by a
  little or a lot; the report does not tabulate it.
- Mare's 0-5 row in Table 6 (misprint in source, direction unknown).
- Ages 20-24 by parents' schooling: nothing at all.
- Female child-age gradients look smaller than male in Mare; with 780 deaths this
  could be noise. I would not build a sex difference into the model on this basis.
