#!/usr/bin/env bash
# Task 4a: re-fetch the open documents transcribed in
# child_return/inputs/task4a_child_mortality_by_parent_schooling_transcribed.csv.
# Each download goes in its own directory under data/raw/child_return/task4a/ (git-ignored).
# Honest, generic User-Agent; no logins; no personal information.
set -uo pipefail
B="$(cd "$(dirname "$0")/../.." && pwd)/data/raw/child_return/task4a"
UA="research-data-fetch/1.0 (academic research script)"
get() { mkdir -p "$B/$1"; curl -sS -L -A "$UA" --retry 3 -o "$B/$1/$2" -w "%{http_code} $1/$2\n" "$3"; }

# NCHS Series 22 No. 14 (1964-66 NNS/NIMS: infant mortality by parents' education and income)
get nchs_sr22_014 sr22_014acc.pdf https://www.cdc.gov/nchs/data/series/sr_22/sr22_014acc.pdf
# Preston & Haines, Fatal Years (NBER open chapters; c11543 = ch.3 holds the literacy tables)
for c in c11539 c11540 c11541 c11542 c11543 c11544 c11545 c11546 c11547 c11548; do
  get "fatal_years/$c" "$c.pdf" "https://www.nber.org/system/files/chapters/$c/$c.pdf"
done
# Woodbury 1925, Children's Bureau Pub. 142 (public domain scan, Internet Archive)
get woodbury1925 causalfactorsini00unit.pdf https://archive.org/download/causalfactorsini00unit/causalfactorsini00unit.pdf
get woodbury1925 causalfactorsini00unit_djvu.txt https://archive.org/download/causalfactorsini00unit/causalfactorsini00unit_djvu.txt
# Health, United States, 1995 (Table 21: linked birth/infant death files by mother's education)
get nchs_hus95 hus95.pdf https://www.cdc.gov/nchs/data/hus/hus95.pdf
# Checked, nothing by parents' schooling transcribed:
get nber_h0085 h0085.pdf https://www.nber.org/system/files/working_papers/h0085/h0085.pdf
get nchs_sr03_004 sr03_004acc.pdf https://www.cdc.gov/nchs/data/series/sr_03/sr03_004acc.pdf
get nchs_sr22_013 sr22_013acc.pdf https://www.cdc.gov/nchs/data/series/sr_22/sr22_013acc.pdf
get ipums_chsurv chsurv.html https://usa.ipums.org/usa-action/variables/CHSURV
get ipums_chborn chborn.html https://usa.ipums.org/usa-action/variables/CHBORN
# PMC page scans (AJPH back issues). The PMC article pages and PDFs sit behind a bot challenge for
# script clients, which was NOT circumvented; the article pages were read with the session's WebFetch
# tool, which listed these per-page PNG scans on the NCBI CDN (served to a plain client).
pmc() { get "$1/p$2" "p$2.png" "https://cdn.ncbi.nlm.nih.gov/pmc/blobs/$3.png"; }
i=539; for h in 1f85f7d66558/amjph00653-0029 4b064ce5784c/amjph00653-0030 e2a05d92d937/amjph00653-0031 \
  f357921e6ab8/amjph00653-0032 42a3f9d2cfc0/amjph00653-0033 73c3b490275c/amjph00653-0034 \
  0692e20c9dc5/amjph00653-0035 16186935ef0e/amjph00653-0036 5e8510ef3119/amjph00653-0037; do
  pmc mare1982 $i "363f/1650137/$h"; i=$((i+1)); done          # Mare 1982, PMC1650137
get mare1982/erratum_p1106 p1106.png https://cdn.ncbi.nlm.nih.gov/pmc/blobs/a80d/1650187/f6eb60ebe1fe/amjph00657-0036.png
i=505; for h in 693f66ef37d7/amjph00515-0043 0a828624c2ed/amjph00515-0044 8413d2adf006/amjph00515-0045 \
  43bbb7b4b0a8/amjph00515-0046 c594bc493f74/amjph00515-0047 597c6c744768/amjph00515-0048 \
  48b8fae2f26b/amjph00515-0049 b2806463fd0a/amjph00515-0050; do
  pmc singh_yu1996_child $i "f0c4/1380550/$h"; i=$((i+1)); done  # Singh & Yu 1996a, PMC1380550
i=560; for h in b088ce2ddbb9/amjph00515-0098 eb3afa05f369/amjph00515-0099 0359117b8045/amjph00515-0100 \
  277f75f13a32/amjph00515-0101 1e2c259f359e/amjph00515-0102; do
  pmc singh_yu1996_youth $i "452f/1380561/$h"; i=$((i+1)); done  # Singh & Yu 1996b, PMC1380561
# Rochester 1923, Children's Bureau Pub. 119 (Baltimore; infant mortality by mother's literacy)
get rochester1923 infantmortalityr00roch.pdf https://archive.org/download/infantmortalityr00roch/infantmortalityr00roch.pdf
get rochester1923 infantmortalityr00roch_djvu.txt https://archive.org/download/infantmortalityr00roch/infantmortalityr00roch_djvu.txt
