#!/usr/bin/env bash
#
# Download the official inputs for the CSA GDP-nowcast package into OUTDIR,
# one numbered folder per item (see ../SKILL.md). Collection only: no value
# edits, no renamed columns, no merged files. The only alteration is the QCEW
# row filter (agglvl_code 70/71/74) in qcew_filter.py.
#
# Usage:
#   fetch_all.sh OUTDIR [--only 1,2,3,4,5,6,7] [--qcew-years 2018-2026]
#
# Item 5 (BLS SM) is fetched only if BLS_USER_AGENT is set to a descriptive
# client string with contact info (BLS asks automated clients to identify
# themselves). Without it the item is skipped; see SKILL.md for the browser
# fallback. This script never disguises its client.
#
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="${1:?usage: fetch_all.sh OUTDIR [--only 1,2,...] [--qcew-years A-B]}"; shift
ONLY="1,2,3,4,5,6,7"; YEARS="2018-2026"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --only) ONLY="$2"; shift 2;;
    --qcew-years) YEARS="$2"; shift 2;;
    *) echo "unknown arg $1" >&2; exit 2;;
  esac
done
want() { [[ ",$ONLY," == *",$1,"* ]]; }
mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd)"
SRC="$OUT/_sources.tsv"
[[ -f "$SRC" ]] || printf 'folder\tfile\turl\tretrieved_utc\tserver_last_modified\n' > "$SRC"

D1=01_BEA_SQGDP9_state_quarterly_real_GDP;  D2=02_BEA_SAGDP9_state_annual_real_GDP
D3=03_BEA_CAINC1_county_pop_income;         D4=04_BLS_QCEW_quarterly_county
D5=05_BLS_SM_state_metro_payroll;           D6=06_National_BEA
D7=07_Census_OMB_CSA_delineation
for d in $D1 $D2 $D3 $D4 $D5 $D6 $D7; do mkdir -p "$OUT/$d"; done

# fetch URL DEST_PATH FOLDER [extra curl args...]; logs to _sources.tsv.
# Rejects HTML bodies (BEA serves a ~28 KB HTML placeholder with HTTP 200 for unknown paths).
fetch() {
  local url="$1" dest="$2" folder="$3"; shift 3
  local hdr; hdr="$(mktemp)"
  curl -fSL --retry 4 --retry-delay 3 -m 3000 -D "$hdr" -o "$dest" "$@" "$url"
  if grep -qi '^content-type: *text/html' "$hdr" && [[ "$dest" != *.htm* ]]; then
    echo "ERROR: $url returned HTML, not data" >&2; rm -f "$dest" "$hdr"; return 1
  fi
  local lm; lm="$(grep -i '^last-modified:' "$hdr" | tail -1 | cut -d: -f2- | tr -d '\r' | sed 's/^ *//')"
  printf '%s\t%s\t%s\t%s\t%s\n' "$folder" "$(basename "$dest")" "$url" "$(date -u +%FT%TZ)" "$lm" >> "$SRC"
  rm -f "$hdr"
}

# Fetch a BEA regional zip into a tmp dir, keep only members matching a glob.
bea_zip() {  # name glob folder
  local name="$1" glob="$2" folder="$3" tmp; tmp="$(mktemp -d)"
  fetch "https://apps.bea.gov/regional/zip/$name.zip" "$tmp/$name.zip" "$folder"
  if [[ -n "$glob" ]]; then unzip -qo "$tmp/$name.zip" "$glob" -d "$OUT/$folder"
  else unzip -qo "$tmp/$name.zip" -d "$OUT/$folder"; fi
  rm -rf "$tmp"
  # The zip itself is the retrieved object; members share its source row.
  sed -i.bak "s#\t$name.zip\t#\t$name.zip (members unpacked)\t#" "$SRC" && rm -f "$SRC.bak"
}

want 1 && bea_zip SQGDP 'SQGDP9_*' $D1
want 2 && bea_zip SAGDP 'SAGDP9_*' $D2
want 3 && bea_zip CAINC1 ''        $D3

if want 4; then
  Y0="${YEARS%-*}"; Y1="${YEARS#*-}"
  cp "$HERE/qcew_filter.py" "$OUT/$D4/"
  for ((y=Y0; y<=Y1; y++)); do
    tmp="$(mktemp -d)"
    fetch "https://data.bls.gov/cew/data/files/$y/csv/${y}_qtrly_singlefile.zip" "$tmp/$y.zip" $D4
    python3 -I "$HERE/qcew_filter.py" "$tmp/$y.zip" "$OUT/$D4/qcew_${y}_filtered_agglvl_70_71_74.csv" | tee -a "$OUT/$D4/filter_run_log.txt"
    rm -rf "$tmp"
  done
fi

if want 5; then
  if [[ -z "${BLS_USER_AGENT:-}" ]]; then
    echo "SKIP item 5: set BLS_USER_AGENT to a descriptive client string with contact info, or use the browser fallback in SKILL.md" >&2
  else
    for f in sm.txt sm.contacts sm.area sm.data_type sm.footnote sm.industry sm.period sm.seasonal sm.series sm.state sm.supersector sm.data.1.AllData; do
      fetch "https://download.bls.gov/pub/time.series/sm/$f" "$OUT/$D5/$f" $D5 -A "$BLS_USER_AGENT" \
        || { echo "FAILED item 5 file $f (403? see SKILL.md browser fallback)" >&2; break; }
    done
  fi
fi

if want 6; then
  B=https://apps.bea.gov
  fetch $B/industry/Release/XLS/GDPxInd/ValueAdded.xlsx "$OUT/$D6/ValueAdded.xlsx" $D6
  for f in NipaDataQ.txt SeriesRegister.txt TablesRegister.txt; do
    fetch $B/national/Release/TXT/$f "$OUT/$D6/$f" $D6
  done
fi

want 7 && fetch https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2023/delineation-files/list1_2023.xlsx "$OUT/$D7/list1_2023.xlsx" $D7

echo "Done. Next: python3 -I $HERE/build_manifest.py $OUT ; write $OUT/NOTES.md ; zip."
