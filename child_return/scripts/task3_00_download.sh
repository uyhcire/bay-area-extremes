#!/usr/bin/env bash
# Task 3 downloads (public files only, default curl client, no credentials).
# Each source goes into its own sub-directory of data/raw/child_return/task3/ (git-ignored).
# Downloaded SAS programs are parsed as text for column layouts only; nothing downloaded is executed.
set -euo pipefail
cd "$(dirname "$0")/../.."
R=data/raw/child_return/task3
H=https://ftp.cdc.gov/pub/Health_Statistics/NCHS
mkdir -p "$R"/{lmf,lmf_docs,hus,lit/nap4553}
get() { curl -sS -m 600 --retry 3 -o "$1" "$2"; }

# 1. NCHS public-use Linked Mortality Files (NHIS 1986-2018, follow-up to 2019-12-31) + read-in programs
for y in $(seq 1986 2018); do get "$R/lmf/NHIS_${y}_MORT_2019_PUBLIC.dat" "$H/datalinkage/linked_mortality/NHIS_${y}_MORT_2019_PUBLIC.dat"; done
for f in R_ReadInProgramAllSurveys.R Stata_ReadInProgramAllSurveys.do; do get "$R/lmf_docs/$f" "$H/datalinkage/linked_mortality/$f"; done

# 2. NHIS person files + SAS layouts (file names differ in case by year; 2004 sits in a sub-folder)
for y in $(seq 1986 2018); do
  mkdir -p "$R/nhis_person/$y" "$R/nhis_prog/$y"
  if [ "$y" = 2004 ]; then d="$H/Datasets/NHIS/2004/person"; p="$H/Program_Code/NHIS/2004/person"
  else d="$H/Datasets/NHIS/$y"; p="$H/Program_Code/NHIS/$y"; fi
  zip=$(curl -sS -m 60 "$d/" | grep -oi 'href="[^"]*person[^"]*\.zip"' | grep -vi 'csv\|PERSONNH' | head -1 | sed 's/^[^"]*"//; s/"$//')
  sas=$(curl -sS -m 60 "$p/" | grep -oi 'href="[^"]*personsx\.sas"' | head -1 | sed 's/^[^"]*"//; s/"$//')
  get "$R/nhis_person/$y/personsx.zip" "https://ftp.cdc.gov$zip"
  get "$R/nhis_prog/$y/personsx.sas" "https://ftp.cdc.gov$sas"
  (cd "$R/nhis_person/$y" && unzip -o -q personsx.zip)
done
# 2004 person file has no interview quarter -> household file
mkdir -p "$R/nhis_hh/2004" "$R/nhis_hh_prog/2004"
get "$R/nhis_hh/2004/househld.zip" "$H/Datasets/NHIS/2004/household/househld.zip"
get "$R/nhis_hh_prog/2004/househld.sas" "$H/Program_Code/NHIS/2004/household/househld.sas"
(cd "$R/nhis_hh/2004" && unzip -o -q househld.zip)

# 3. National death rates by sex and age, 1950-2016 (Health, United States 2017, Table 21)
get "$R/hus/h17_021.xlsx" "$H/Publications/Health_US/hus17tables/table021.xlsx"

# 4. Preston & Taubman 1994 (Demography of Aging, ch. 8): chapter HTML + page scan with Table 8-2
get "$R/lit/nap4553/ch9.html" "https://www.nationalacademies.org/read/4553/chapter/9"
get "$R/lit/nap4553/p286.gif" "https://nap.nationalacademies.org/books/4553/gif/286.gif"
