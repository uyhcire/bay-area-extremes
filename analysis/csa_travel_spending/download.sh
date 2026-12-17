#!/usr/bin/env bash
# Inputs for the CSA resident travel-spending estimate. All keyless.
# Usage: analysis/csa_travel_spending/download.sh [WORKDIR]   (default data/raw/csa_travel_spending, ~900 MB)
# Then, from WORKDIR (pip install shapely pyshp first):
#   python3 <repo>/analysis/csa_travel_spending/resident_air.py out/resident_air_by_airport.csv 2024_3 2024_4 2025_1 2025_2
#   python3 <repo>/analysis/csa_travel_spending/airport_csa.py
#   python3 <repo>/analysis/csa_travel_spending/csa_table.py
set -euo pipefail
W="${1:-data/raw/csa_travel_spending}"; mkdir -p "$W/db1b" "$W/ref/irs" "$W/ref/county" "$W/out"; cd "$W"
get() { [ -s "$2" ] || curl -fsSL --retry 4 --retry-delay 5 -o "$2" "$1"; }
# BTS DB1B 10% domestic ticket sample: itinerary (Ticket) and directional market (Market) tables
for q in 2024_3 2024_4 2025_1 2025_2; do
  for t in Ticket Market; do
    get "https://transtats.bts.gov/PREZIP/Origin_and_Destination_Survey_DB1B${t}_${q}.zip" "db1b/$(echo "$t" | tr 'A-Z' 'a-z')_${q}.zip"
  done
done
get "https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2023/delineation-files/list1_2023.xlsx" ref/list1_2023.xlsx
get "https://www2.census.gov/programs-surveys/popest/datasets/2020-2024/counties/totals/co-est2024-alldata.csv" ref/co-est2024-alldata.csv
get "https://davidmegginson.github.io/ourairports-data/airports.csv" ref/airports.csv
get "https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_county_5m.zip" ref/cb_2023_us_county_5m.zip
unzip -oq ref/cb_2023_us_county_5m.zip -d ref/county
get "https://www.irs.gov/pub/irs-soi/22incyallnoagi.csv" ref/irs/22incyallnoagi.csv
