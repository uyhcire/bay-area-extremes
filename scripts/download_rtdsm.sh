#!/usr/bin/env bash
#
# Download the Philadelphia Fed Real-Time Data Set for Macroeconomists (RTDSM):
# real GDP and its expenditure components AS PUBLISHED at each quarterly
# "vintage" since 1965Q4. No API key required.
#
# Usage:
#   scripts/download_rtdsm.sh [SERIES ...]
#
# Each workbook has one row per observation quarter (DATE = "1947:Q1") and one
# column per vintage (e.g. ROUTPUT25Q2 = the data as it stood mid-May 2025).
# The last non-empty cell in a vintage column is the FIRST print of the prior
# quarter. Levels are real, billions, annual rate, in that vintage's base year.
#
# Default series: routput (GNP before 1992, GDP after), rcon (consumption),
# rinvbf / rinvresid (business / residential fixed investment), rinvchi (change
# in private inventories), rex / rimp (exports / imports), rg (government).
#
# Catalog: https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/real-time-data-set-full-time-series-history
#
set -euo pipefail

OUTDIR="data/raw/philly_rtdsm"
mkdir -p "$OUTDIR"
UA="bay-area-extremes/1.0 (research)"
BASE="https://www.philadelphiafed.org/-/media/frbp/assets/surveys-and-data/real-time-data/data-files/xlsx"

if [ "$#" -gt 0 ]; then SERIES=("$@"); else
  SERIES=(routput rcon rinvbf rinvresid rinvchi rex rimp rg)
fi

for s in "${SERIES[@]}"; do
  out="${OUTDIR}/${s}QvQd.xlsx"
  echo "Downloading ${s}"
  curl -fSL -A "$UA" --retry 4 --retry-delay 2 -o "$out" "${BASE}/${s}qvqd.xlsx"
done

echo "Done -> ${OUTDIR}"
ls -l "$OUTDIR"
