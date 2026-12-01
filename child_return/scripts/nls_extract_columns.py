#!/usr/bin/env python3
"""Stream selected columns out of the big CSV inside an NLS bulk zip.

Usage: python3 -I nls_extract_columns.py <bulk.zip> <member.csv> <selection.csv> <out.parquet>

The zip member is read as a stream (never extracted, nothing executed). The
header row holds reference numbers without the dot (R0155400 = R01554.00).
All values in these files are integers; they are stored as int64.
"""
import io, sys, zipfile
import pandas as pd

def main(zpath, member, sel_csv, out):
    want = list(pd.read_csv(sel_csv, dtype=str).csv_column)
    with zipfile.ZipFile(zpath) as z, z.open(member) as raw:
        f = io.TextIOWrapper(raw, encoding='latin-1', newline='')
        header = [h.strip('"') for h in f.readline().rstrip('\r\n').split(',')]
        pos = {h: i for i, h in enumerate(header)}
        assert len(pos) == len(header), 'duplicate column names'
        missing = [w for w in want if w not in pos]
        assert not missing, missing
        ix = [pos[w] for w in want]
        rows = []
        for line in f:
            v = line.rstrip('\r\n').split(',')
            assert len(v) == len(header), (len(v), len(header))
            rows.append([int(v[i]) for i in ix])
    df = pd.DataFrame(rows, columns=want, dtype='int64')
    df.to_parquet(out, index=False)
    print(df.shape)

if __name__ == '__main__':
    main(*sys.argv[1:5])
