#!/usr/bin/env bash
# Task 4 raw downloads (all key-free, no login). Each source goes in its own directory under
# data/raw/child_return/task4/ (git-ignored). Nothing downloaded is executed.
# After this, run:  python3 -I child_return/scripts/task4_parental_resources.py
set -euo pipefail
RAW="data/raw/child_return/task4"
get() { mkdir -p "$RAW/$1"; curl -fsSL --retry 3 -o "$RAW/$1/$(basename "$2")" "$2"; }

# 1. GSS 1972-2024 cumulative file, Release 3a (Stata) - NORC
get gss_cumulative "https://gss.norc.org/content/dam/gss/get-the-data/documents/stata/GSS_stata.zip"
(cd "$RAW/gss_cumulative" && unzip -o -q GSS_stata.zip)

# 2. GSS 1972-2022 cumulative (Release 2a) as repackaged in the public R data package kjhealy/gssr, commit a12f56b.
#    Used ONLY for SIBS, which the 2024 releases top-code at 6. The .rda is read as data with pyreadr (no R code is run).
if [ ! -d "$RAW/gssr_repo/.git" ]; then
  GIT_LFS_SKIP_SMUDGE=1 git clone --depth 1 https://github.com/kjhealy/gssr "$RAW/gssr_repo"
  git -C "$RAW/gssr_repo" config remote.origin.promisor true
  git -C "$RAW/gssr_repo" config remote.origin.partialclonefilter blob:none
  git -C "$RAW/gssr_repo" fetch --filter=blob:none --depth=80 origin
fi
mkdir -p "$RAW/gssr_2022r2a"
git -C "$RAW/gssr_repo" show a12f56b:data/gss_all.rda > "$RAW/gssr_2022r2a/gss_all_a12f56b.rda"

# 3. Historical Statistics of the United States, Colonial Times to 1970, Part 1, chapter H (scan, no text layer;
#    Series H 648-663 on printed p.381 = PDF p.50 was transcribed by eye into child_return/inputs/).
get hsus1970 "https://www2.census.gov/library/publications/1975/compendia/hist_stats_colonial-1970/hist_stats_colonial-1970p1-chH.pdf"

# 4. USDA child-expenditure reports (tier tables transcribed into child_return/inputs/).
get usda_crc2015 "https://www.fns.usda.gov/sites/default/files/crc2015_March2017.pdf"
get usda_crc2007 "https://ageconsearch.umn.edu/record/45852/files/crc2007.pdf"
get usda_mp1411_edwards1981 "https://ageconsearch.umn.edu/record/327292/files/mp1411.pdf"
get usda_fer1970 "https://ageconsearch.umn.edu/record/325537/files/1970-19.pdf"   # read, not used (cost levels only)
