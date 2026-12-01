# Task 5 — per-child cash cost by era: methods, coverage, and what could not be obtained

Output: `child_return/outputs/child_cost_by_era.csv` (66 rows). Scripts: `child_return/scripts/task5_*.py`.
Diagnostics: `child_return/outputs/intermediate/task5_regression_diagnostics.csv`; parsed cells and parser rejects in the same folder.
Raw downloads: `data/raw/child_return/task5/<source>/` (git-ignored).

**No ICPSR microdata was obtained for any survey. Every row is built from published tabulations and carries
`published_tables_not_microdata` in `flag`.** Nothing is from memory: values are either parsed by script from the
downloaded PDF text layers (with arithmetic validation) or transcribed from text/page images into
`task5_transcribed.py` (with the row/column-sum checks the build script asserts).

## 1. Access: what was tried (2026-12-01) and the result

| Route | Result |
|---|---|
| icpsr.umich.edu (8299, 8908, 9035, 9034) | HTTP 403 to script client; downloads need an ICPSR login. Not attempted further. |
| openICPSR (www.openicpsr.org) | Redirects to icpsr.umich.edu "openicpsr-has-moved" behind a browser challenge (403); search endpoint returns 500. Could not be searched or downloaded. |
| Harvard Dataverse API search | Reachable; no deposit of any of the five surveys found (searches for the 1917-19, 1935-36, 1960-61, 1972-73 titles). |
| Zenodo API | HTTP 500. GitHub repo search: nothing found. |
| NARA catalog | Public pages load, but the only scriptable search route is an undocumented internal endpoint; the tool permission layer declined it and it was not pursued. NARA holds the BLS expenditure-survey electronic records, so this remains a plausible no-login source that is **unverified**. |
| HathiTrust (babel.hathitrust.org) | HTTP 403. |
| www.bls.gov | HTTP 403 (even with a descriptive, non-personal User-Agent). No UA spoofing attempted. |
| FRASER (fraser.stlouisfed.org) | Works. Source of BLS Bulletins 357, 648 vol. II, 1097, 1570-2, 1985, 1992. |
| www2.census.gov | Works. Historical Statistics of the U.S. to 1970, ch. G. |
| ageconsearch.umn.edu | Works. Pennock (1970) USDA talk. |

## 2. What each survey's rows are

Common definitions. Engel: the food-share Engel curve `w = a + b ln(x) + composition`; the equivalence ratio is
`R = exp(-Δw/b)` and the share of a with-children family's spending attributed to its children is `1 - 1/R`;
`cost_nominal` is that share × a stated mean expenditure ÷ number of children (so it is an **average** cost per
child, not the marginal cost of the last child; `cost_all_children_nominal` carries the undivided amount).
Per capita: shared categories divided by family size, plus child-specific items where a table identifies them.
`cost_2025usd` uses `cpi_u.csv` (2025 = 321.9); the CPI value and the years averaged are in `cpi_u` / `deflator_note`.

### 1917-19 (year coded 1918) — BLS Bulletin 357
* Coverage: 12,096 white wage-earner / small-salaried families in 92 industrial centers; every family had husband, wife
  and ≥1 child, no boarders. No childless couples, rural, nonwhite or relief families. **Not reweighted** to national
  composition — the published cells do not allow it.
* Engel: Table 3 (city × 7 income groups) parsed from the OCR layer. A cell is kept only if food/total and
  clothing/total reproduce the printed per-cent row (±0.06 pt): 408 cells, 8,691 of 12,096 families (72%), 87 city
  blocks; 121 rows rejected for OCR damage (listed in `task5_bls357_table3_rejects.csv`), none repaired by hand.
  WLS on cell means, weights = families, city fixed effects.
  - `all` ages rows: share = FE + b ln x + c·persons (b = −0.155, c = 0.025).
  - age-band rows: share = FE + b ln x + c1·persons + c2·(equivalent adult males). A child of a band adds 1 person
    and the band's adult-male-equivalent from the bulletin's own food scale (p. 70: ≤3 yrs 0.15, 4-6 0.40, 7-10 0.75,
    11-14 0.90, 15+ 1.00 male / 0.90 female).
* **Largest judgment call:** the childless-couple reference is outside the data (cell mean family size is 3.5-7).
  Linear-in-persons (main) gives 15% of spending for a first child; log-size gives 30% (carried in
  `alt_cost_nominal_log_family_size_spec`). In-sample, one more person at the mean costs 17.5% of mean spending
  ($251). Treat the 1917-19 level as uncertain by roughly a factor of two; the age gradient is more trustworthy
  than the level. The age gradient is identified only through BLS's food scale, which builds in the assumption that
  young children eat little → **young-child cost biased down** relative to a non-food-based measure.
* Dollars are evaluated at the all-family mean expenditure ($1,434.37; mean family 4.9 persons).
* Per capita: (rent + fuel + furniture + miscellaneous)/4.9 + clothing/4.9 + food per adult-male-equivalent × band scale.
  Clothing is split per capita (Table C has clothing by age and sex, 150 pages, not transcribed) → overstates young
  children's clothing.

### 1935-36 (year coded 1936, CPI mean of 1935-36) — Study of Consumer Purchases, BLS Bulletin 648 vol. II
* Coverage actually used: **Chicago only**, white native-born nonrelief husband-wife families, incomes $500-$4,999,
  family types I (couple), II (1 child <16), III (2 children <16), VI (3-4 children <16). Relief families (a large
  share of low-income families with children in 1935-36) are excluded by the survey → child-family spending is
  overstated at the bottom. Other cities in the bulletin pool types II and III; only Chicago and Columbus print them
  separately, and Columbus's side-by-side panels did not parse reliably.
* Engel: food purchased / total expenditure by type × income class (47 cells) on ln(expenditure) and type dummies,
  weighted by the Chicago eligible-family counts (Table 1A). b = −0.10. Evaluated at each type's population-weighted
  mean expenditure. Every type × income cell has 8-51 reporting families (**all cells < 100 obs**); type totals 298-411.
* Children are "under 16"; no age split is published. Type VI is divided by 3.5 (assumed midpoint).
* Per-capita row is **not** from this survey: it is the BLS 1934-36 wage-earner survey mean (HSUS G 515-533),
  all categories except tobacco ÷ 3.6 persons — a pure per-capita figure, labelled as such.
* The national NRPC volume "Family Expenditures in the United States" (1941), which has family-type × income tables
  for the whole sample, was not found online.

### 1950 — BLS Survey of Consumer Expenditures
* Engel rows are **BLS's own published 1950 scale** (Bulletin 1570-2, Table 2: couple 66, +1 child 6-15 87, +2 100,
  +3 120, 4+ 137), not recomputed. The scale equalises food share of after-tax *income*. Dollars = share × $4,119
  (mean current consumption, all urban families of 2+, HSUS G 626). Only "oldest child 6-15" exists.
* Per-capita row: pure per capita from HSUS G 495-514 (wage/clerical families, size 3.4).
* The Wharton 18-volume tabulation and BLS Bulletin 1097 by family size were not obtained (Bulletin 1097 on FRASER
  has city tables only).

### 1960-61 (year coded 1961)
* Engel rows: **BLS revised equivalence scale** from the 1960-61 CES (Bulletin 1570-2 Table 1), by number of children
  and age of oldest child. BLS smoothed the scale graphically twice — these are smoothed values and are flagged.
  "Oldest under 6" uses the head-under-35 column, older bands the head 35-54 column (4+ children/oldest under 6 exists
  only for head under 35). Dollars = share × $5,954 (HSUS G 605).
* Per-capita rows: **USDA's own estimates** (Pennock 1970, Table 1C, urban, four regions), single years of age
  averaged into 0-5 / 6-11 / 12-17. USDA method: food from food plans, clothing from individual records, medical by
  survey shares, housing/transport/other per capita; level = low-cost food plan; families with 1-5 children.
  Transcribed from page images; all component columns reproduce the printed 18-year totals. One inconsistency in the
  source: North Central age 6 prints a total of 915 while its components add to 941 — component sums are used
  throughout. A four-region **unweighted** mean is added (no regional weights fetched).

### 1972-73 (year coded 1973, CPI mean of 1972-73) — BLS Bulletin 1992 (integrated diary + interview)
* Engel slope from a pooled WLS over published cells of Tables 1 (12 income classes), 2 (6 sizes) and 10 (7 family
  types): b = −0.071, ln(size) coefficient 0.063.
* By age: husband-wife families by age of *oldest* child vs husband-wife only. The reference couples average age 54;
  the with-young-children families average 28. **The "oldest under 6" Engel row (1.7% of spending per child) is an
  artifact of that reference group and should not be used as a level.**
* By number: family size used as a proxy for couple + k children.
* Per capita: housing, transport, health, personal care, recreation, reading, miscellaneous, dry cleaning and food per
  capita; clothing for age 2+ per capita; infants' clothing and education assigned to children; alcohol, tobacco,
  insurance and gifts excluded. Food is **not** child-specific here → overstates young children.

## 3. Direction of the main biases
* Engel **overstates** child costs in general (children are food-intensive, so restoring the food share
  over-compensates). The exceptions above run the other way: 1917-19 age bands via a food scale, and 1972-73 "oldest
  under 6" via the older reference group.
* Per capita **overstates** for young children and for shared goods with economies of scale (housing), and
  **understates** teenagers' food/clothing where those are split per capita.
* Evaluating shares at all-family mean expenditure (1917-19, 1950, 1960-61 Engel) understates dollars where families
  with children spend more than the average family of 2+, and overstates where they spend less; direction not signed.
* Published scales for 1950 and 1960-61 are income-based, not expenditure-based.
* `child_age_band` and `n_children` use the source's own classes where they differ from the requested ones
  ("6-15 (oldest child)", "all (<16)", "3-4", "all (mean 1.5)"); nothing was re-binned by assumption.

## 4. Not obtained, and what would unlock it
| Item | Unlocks with |
|---|---|
| ICPSR 8299, 8908, 9035, 9034 microdata | ICPSR MyData login at a member institution (non-members can request/purchase). |
| openICPSR replication packages redistributing the 1917-19 file | A free openICPSR account used from a browser; could not even be searched from here. |
| NRPC "Family Expenditures in the United States" (1941); Wharton 1950 volumes; BLS Report 237-38 and Supplement 2/3 (1960-61 cross-classifications) | HathiTrust full view (blocked here) or a library scan. |
| BLS Bulletin 357 Table C (children's clothing by age), Bulletin 1985 size × income tables (1972-73) | Already downloaded; not transcribed for time. Would give child-specific clothing for 1917-19 and a cleaner 1972-73 slope. |
