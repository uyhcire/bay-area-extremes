#!/usr/bin/env bash
# Download the public NLSY79 "full data set" zip published by nlsinfo.org (no login) and
# extract ONLY the text codebook / dictionary / tagset next to it. The 6.7 GB .csv and .dat
# stay inside the zip and are read as a stream by nls_extract_columns.py.
# Nothing in the download is executed (the bundled .sas / .R programs are never run).
#
# Usage: child_return/scripts/nls_download.sh            (from the repo root)
# Source page: https://www.nlsinfo.org/accessing-data-cohorts
# The original cohorts (Older Men, Mature Women, Young Men, Young Women) are NOT published
# as bulk zips ("Currently unavailable" on that page); they exist only in the NLS Investigator.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
D="$ROOT/data/raw/child_return/nls/nlsy79"
ZIP_NAME="nlsy79_all_1979-2022.zip"
mkdir -p "$D/bulk_zip" "$D/extracted" "$D/derived"
if [ ! -s "$D/bulk_zip/$ZIP_NAME" ]; then
  curl -fSL --retry 3 -o "$D/bulk_zip/$ZIP_NAME" "https://nlsinfo.org/cohort-data/$ZIP_NAME"
fi
python3 -I - "$D/bulk_zip/$ZIP_NAME" "$D/extracted" <<'PY'
import sys, zipfile
z = zipfile.ZipFile(sys.argv[1])
for n in z.namelist():
    if n.endswith(('.cdb', '.sdf', '.NLSY79')):
        assert '/' not in n and '\\' not in n and '..' not in n, n
        z.extract(n, sys.argv[2])
        print('extracted', n)
PY
S="$ROOT/child_return/scripts"
CDB="$D/extracted/nlsy79_all_1979-2022.cdb"
python3 -I "$S/nls_codebook_index.py" "$CDB" "$D/derived/codebook_index.csv"
python3 -I "$S/nls_nlsy79_select.py" "$D/derived/codebook_index.csv" "$CDB" "$D/derived/selection.csv"
python3 -I "$S/nls_extract_columns.py" "$D/bulk_zip/$ZIP_NAME" nlsy79_all_1979-2022.csv "$D/derived/selection.csv" "$D/derived/nlsy79_selected_wide.parquet"
python3 -I "$S/nls_nlsy79_build.py" "$D/derived/selection.csv" "$D/derived/nlsy79_selected_wide.parquet" \
  "$ROOT/data/raw/child_return/nls/nlsy79_person_year.parquet" "$D/derived/variable_map_rows.csv"
cp "$D/derived/variable_map_rows.csv" "$ROOT/child_return/outputs/nls_variable_map.csv"
python3 -I "$S/nls_validate.py" "$ROOT/child_return/outputs/earnings_by_cohort_age.csv" "$ROOT/child_return/outputs" \
  "$ROOT/data/raw/child_return/nls/nlsy79_person_year.parquet"
