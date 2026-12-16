#!/usr/bin/env python3
"""Filter a BLS QCEW quarterly single-file zip to agglvl_code in {70,71,74}.
Usage: qcew_filter.py <in.zip> <out.csv>. All columns kept; rows copied verbatim (no value edits)."""
import sys, zipfile, io, csv
KEEP={'70','71','74'}
zin, out = sys.argv[1], sys.argv[2]
n_in = n_out = 0
with zipfile.ZipFile(zin) as z:
    name = [n for n in z.namelist() if n.endswith('.csv')][0]
    with z.open(name) as raw, open(out, 'w', newline='') as fo:
        txt = io.TextIOWrapper(raw, encoding='utf-8', newline='')
        r = csv.reader(txt); w = csv.writer(fo, lineterminator='\n')
        hdr = next(r); w.writerow(hdr); i = hdr.index('agglvl_code')
        qi = hdr.index('qtr'); yi = hdr.index('year'); maxq = (0, 0)
        for row in r:
            n_in += 1
            if row[i].strip('"') in KEEP:
                w.writerow(row); n_out += 1
                maxq = max(maxq, (int(row[yi]), int(row[qi])))
print(f'{zin} member={name} rows_in={n_in} rows_out={n_out} latest={maxq[0]}Q{maxq[1]}')
