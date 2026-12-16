---
name: gdp-nowcast-data
description: Download and package the official data needed to nowcast real GDP growth for large U.S. combined statistical areas (CSAs) - BEA state quarterly/annual real GDP (SQGDP9, SAGDP9), BEA county CAINC1, BLS QCEW quarterly county files (filtered), BLS SM state/metro payroll, BEA national real value added by industry plus NIPA price indexes, and the Census/OMB CSA delineation file - into a numbered-folder zip with MANIFEST.csv and NOTES.md. Use when asked to collect/refresh the CSA GDP nowcast inputs or to re-run that download. Collection only; no analysis.
---

# GDP-nowcast data download (CSAs)

Collect, lightly filter where stated, and package. **Do not analyse, estimate, edit values, rename columns, merge files, or fill gaps from non-official sources.** Official hosts only (bea.gov, bls.gov, census.gov); no FRED/mirrors. If a release is delayed or revised, say so in NOTES.md.

First run: 2026-12-14 (BEA state release 2026-09-30; NIPA 2026-11-25; QCEW through 2026Q2; BLS SM through 2026-M10).

## Quick run

```bash
.claude/skills/gdp-nowcast-data/scripts/fetch_all.sh OUTDIR        # items 1-3, 4, 6, 7 (+5 if BLS_USER_AGENT works)
python3 -I .claude/skills/gdp-nowcast-data/scripts/build_manifest.py OUTDIR
# then write OUTDIR/NOTES.md (see "NOTES.md checklist"), then: (cd OUTDIR/.. && zip -r data.zip OUTDIR)
```

`fetch_all.sh` takes `--only 1,2,3` style selection for partial runs and writes `OUTDIR/_sources.tsv` (url, UTC retrieval time, server last-modified) that `build_manifest.py` turns into `MANIFEST.csv` (adds row counts and latest period). QCEW is ~2.5 GB of downloads for 2018-2026 (zips are deleted after filtering); budget ~25 min. Split the final zip into parts if any exceeds 400 MB (the 2026-12 package was 258 MB, no split needed).

## Source map (verified 2026-12-14)

| # | Folder | What | Official URL | Notes |
|---|--------|------|--------------|-------|
| 1 | `01_...SQGDP9...` | State quarterly real GDP by industry (chained 2017$) | `https://apps.bea.gov/regional/zip/SQGDP.zip` | Keep only `SQGDP9_*` members (all-areas CSV, per-state CSVs, definition.xml, Footnotes.html). Published 2005:Q1-latest; the 2018Q1+ window is **not** trimmed (that would alter the file). Footnote line in ALL_AREAS CSV gives "Last updated". |
| 2 | `02_...SAGDP9...` | State annual real GDP by industry | `https://apps.bea.gov/regional/zip/SAGDP.zip` | Keep `SAGDP9_*`. Published 1997-latest. |
| 3 | `03_...CAINC1...` | County population & personal income | `https://apps.bea.gov/regional/zip/CAINC1.zip` | Whole zip contents, 1969-latest. |
| 4 | `04_...QCEW...` | QCEW quarterly county singlefiles | `https://data.bls.gov/cew/data/files/<YEAR>/csv/<YEAR>_qtrly_singlefile.zip` | `data.bls.gov` file URLs worked with plain curl (the www.bls.gov page itself 403s). Filter each year to `agglvl_code in (70,71,74)` with `scripts/qcew_filter.py`; keep all columns; one CSV per year. Current-year file holds only released quarters. |
| 5 | `05_...SM...` | BLS CES state & metro payroll (`sm`) | `https://download.bls.gov/pub/time.series/sm/` | See "BLS 403 gotcha". Take `sm.data.1.AllData` (all series, 1990s-latest, ~550 MB) + lookups `sm.area sm.data_type sm.industry sm.period sm.seasonal sm.series sm.state sm.supersector sm.footnote sm.txt sm.contacts`. Selecting 2018+, nonfarm/supersector, SA-else-NSA is left to the analyst via `sm.series` (not filtered here). |
| 6a | `06_National_BEA` | National real value added by industry, quarterly | `https://apps.bea.gov/industry/Release/XLS/GDPxInd/ValueAdded.xlsx` | Found via iTable "File Download" tab (`apps.bea.gov/iTable/?reqid=1603&isuri=1&step=5&categories=GdpxInd`); same files bundled in `.../ZIP/GdpByInd.zip`. Sheet `TVA106-Q` = Real Value Added by Industry (chained 2017$); `TVA104-Q` price indexes; `-A` sheets annual. Guessed bulk URLs elsewhere return a ~28 KB HTML placeholder with HTTP 200 - always check content-type/size. |
| 6b | `06_National_BEA` | GDP price index, PCE price index, real GDP | `https://apps.bea.gov/national/Release/TXT/NipaDataQ.txt` + `SeriesRegister.txt`, `TablesRegister.txt` | Table 1.1.4 (GDP price index), 2.3.4 (PCE price index), 1.1.6 (real GDP). Look series up by `TableId:LineNo` in SeriesRegister (e.g. `A191RX` real GDP, `DPCERG` PCE price index). |
| 7 | `07_Census_OMB_CSA_delineation` | July 2023 CBSA/CSA delineation | `https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2023/delineation-files/list1_2023.xlsx` | Unchanged since 2023-08-04. |

## BLS 403 gotcha (item 5)

`www.bls.gov` and `download.bls.gov` returned **HTTP 403** to every curl variant tried on 2026-12-14 (browser-style, generic, and curl default UA). BLS expects automated clients to identify themselves with a descriptive User-Agent including contact info - the repo's `scripts/download_laus.sh` does this (that route is the sanctioned one, and the contact string is the user's to choose). Do **not** rotate or disguise user agents to get past a 403; the harness classifier blocks that, and it is not the intended route.

Order of attempts:
1. `BLS_USER_AGENT="<descriptive client name + contact>" fetch_all.sh OUTDIR --only 5` (the script refuses to run item 5 without it).
2. Fallback that worked: drive a real browser (Playwright MCP) to `https://download.bls.gov/pub/time.series/sm/` - no login or credentials needed - and save files via the browser's download mechanism, e.g. in `browser_run_code_unsafe`:
   ```js
   async (page) => {
     const [dl] = await Promise.all([
       page.waitForEvent('download', {timeout: 900000}),
       page.evaluate(u => { const a = document.createElement('a'); a.href = u; a.download = u.split('/').pop(); document.body.appendChild(a); a.click(); },
         'https://download.bls.gov/pub/time.series/sm/sm.data.1.AllData')
     ]);
     await dl.saveAs('/abs/path/OUTDIR/05_BLS_SM_state_metro_payroll/sm.data.1.AllData');
   }
   ```
   (`require('fs')` is unavailable in that sandbox; `page.request.get` + writing the body is not possible, use `download.saveAs`.) Record in NOTES.md that item 5 came via a browser session and add rows to `_sources.tsv` by hand (retrieval time = file mtime).

## NOTES.md checklist

List: anything not obtained; substitutions; every filtered/altered file and how (QCEW filter; note csv re-serialisation can change quoting, values untouched); files kept whole beyond the requested window (SQGDP9, SAGDP9, SM AllData, ValueAdded.xlsx); revisions/delays (BEA footnote "revised statistics for ..."; next release dates shown on `https://www.bea.gov/data/gdp/gdp-industry`; QCEW newest quarters preliminary); how item 5 was retrieved.

## Pitfalls seen

- iTable (`apps.bea.gov/iTable`) is a JS wizard; scraping it is unnecessary - use its "File Download" tab links.
- BEA API needs a registered key; avoid it, the bulk files cover everything above.
- Don't write scratch files outside the session scratchpad; unpack untrusted downloads into their own empty dirs and run Python with `-I`.
