#!/usr/bin/env python3
"""Build MANIFEST.csv for a fetch_all.sh output dir.

Usage: python3 -I build_manifest.py OUTDIR

One row per file: folder, filename, source URL, date/time retrieved, release /
"last updated" (BEA 'Last updated' footnote line when present, else the server
Last-Modified), latest period covered, row count. Files unpacked from a zip
share the zip's source row. Authored helper files get blank source columns.
"""
import csv, os, re, sys

out = sys.argv[1]
src = {}
sp = os.path.join(out, '_sources.tsv')
if os.path.exists(sp):
    for r in csv.DictReader(open(sp), delimiter='\t'):
        src.setdefault(r['folder'], []).append(r)

def source_for(folder, fn):
    rows = src.get(folder, [])
    for r in rows:
        if r['file'] == fn:
            return r
    for r in rows:  # zip member: pick the zip row
        if 'members unpacked' in r['file']:
            return r
    m = re.match(r'qcew_(\d{4})_', fn)
    if m:
        for r in rows:
            if f'/{m.group(1)}/csv/' in r['url']:
                return r
    return None

def rows_of(p):
    if p.endswith('.xlsx') or p.endswith('.zip') or p.endswith('.xml') or p.endswith('.html'):
        return ''
    with open(p, encoding='latin-1', newline='') as f:
        n = sum(1 for _ in csv.reader(f)) if p.endswith('.csv') else sum(1 for _ in f)
    return max(n - 1, 0)

def latest(p, fn):
    if p.endswith('.csv') and 'ALL_AREAS' in fn:
        return open(p, encoding='latin-1').readline().strip().split(',')[-1]
    if fn.startswith('qcew_') and fn.endswith('.csv'):
        with open(p, newline='') as f:
            r = csv.reader(f); h = next(r); yi, qi = h.index('year'), h.index('qtr')
            return max(f'{x[yi]}Q{x[qi]}' for x in r)
    if fn == 'NipaDataQ.txt':
        best = ''
        for l in open(p, encoding='latin-1'):
            m = re.search(r',(\d{4}Q\d),', l)
            if m and m.group(1) > best: best = m.group(1)
        return best
    return ''

def updated(p, fn, r):
    if p.endswith('.csv') and 'ALL_AREAS' in fn:
        for l in open(p, encoding='latin-1'):
            if l.startswith('"Last updated'): return l.strip().strip('"')
    return ('server last-modified: ' + r['server_last_modified']) if r and r['server_last_modified'] else ''

rows = []
for folder in sorted(d for d in os.listdir(out) if re.match(r'\d\d_', d)):
    for fn in sorted(os.listdir(os.path.join(out, folder))):
        p = os.path.join(out, folder, fn)
        r = source_for(folder, fn)
        rows.append([folder, fn, r['url'] if r else '', r['retrieved_utc'] if r else '',
                     updated(p, fn, r), latest(p, fn), rows_of(p)])
with open(os.path.join(out, 'MANIFEST.csv'), 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['folder', 'filename', 'source_url', 'retrieved_utc', 'release_or_last_updated', 'latest_period_covered', 'row_count'])
    w.writerows(rows)
print(f'{len(rows)} files -> {out}/MANIFEST.csv')
