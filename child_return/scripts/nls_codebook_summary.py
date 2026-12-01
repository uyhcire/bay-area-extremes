#!/usr/bin/env python3
"""Compact per-variable summary parsed from an NLS codebook (.cdb).

Usage: python3 -I nls_codebook_summary.py <codebook.cdb> <out.csv> REFNUM [...]
       (or `@file` with one REFNUM per line)

For each requested reference number writes: refnum, qname, year, title,
question text, universe, min, max, n_valid, refusal, dont_know, invalid_skip,
valid_skip, non_interview, notes (text after NOTE:/COMMENT:), and the raw
frequency/category lines. Text parsing only -- nothing in the download is run.
"""
import csv, re, sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # our own scripts dir (needed under python3 -I)
from nls_codebook_index import blocks, HEAD

NUM = r'(-?\d+(?:\.\d+)?)'

def parse(b):
    m = HEAD.match(b[0])
    out = dict(refnum=m.group(1), qname=m.group(2), year=m.group(3))
    txt = '\n'.join(b)
    # title: lines after "... VARIABLE" until blank line
    i = 1
    while i < len(b) and not b[i].strip().endswith('VARIABLE'):
        i += 1
    i += 1
    while i < len(b) and not b[i].strip():
        i += 1
    t = []
    while i < len(b) and b[i].strip():
        t.append(b[i].strip()); i += 1
    out['title'] = ' '.join(t)
    # free text between title and the frequency table / UNIVERSE
    q, cats, notes = [], [], []
    mode = 'q'
    for line in b[i:]:
        s = line.strip()
        if re.match(r'^-{5,}$', s):
            mode = 'post'; continue
        if s.startswith('UNIVERSE:'):
            mode = 'univ'; out['universe'] = s[9:].strip(); continue
        if s.startswith(('NOTE:', 'COMMENT:')):
            mode = 'note'; notes.append(s); continue
        if s.startswith(('Lead In:', 'Default Next Question:')):
            mode = 'end'; continue
        if s.startswith(('Refusal(', "Don't Know(", 'Invalid Skip(', 'TOTAL ==', 'Min:', 'Earliest', 'Latest')):
            mode = 'post'; continue
        if re.match(r'^\d+\s+-?\d', s) and mode in ('q', 'univ', 'cats', 'note'):
            # frequency / category line (count, then code or range)
            cats.append(re.sub(r'\s+', ' ', s)); continue
        if mode == 'q' and s and not s.startswith('ORIGINAL QUESTION NAME'):
            q.append(s)
        elif mode == 'univ' and s:
            out['universe'] += ' ' + s
        elif mode == 'note' and s:
            notes.append(s)
        elif mode == 'post' and s and not re.match(r'^\d+$', s):
            notes.append(s)
    out['question'] = ' '.join(q)
    out['notes'] = ' '.join(notes)
    out['categories'] = ' | '.join(cats)
    for key, pat in [('min', r'Min:\s+' + NUM), ('max', r'Max:\s+' + NUM),
                     ('refusal', r'Refusal\(-1\)\s+(\d+)'), ('dont_know', r"Don't Know\(-2\)\s+(\d+)"),
                     ('invalid_skip', r'Invalid Skip\(-3\)\s+(\d+)'),
                     ('valid_skip', r'VALID SKIP\(-4\)\s+(\d+)'),
                     ('non_interview', r'NON-INTERVIEW\(-5\)\s+(\d+)'),
                     ('n_asked', r'TOTAL =+>\s+(\d+)')]:
        mm = re.search(pat, txt)
        out[key] = mm.group(1) if mm else ''
    return out

COLS = ['refnum', 'qname', 'year', 'title', 'question', 'universe', 'min', 'max', 'n_asked',
        'refusal', 'dont_know', 'invalid_skip', 'valid_skip', 'non_interview', 'notes', 'categories']

def summarize(cdb, refs):
    want = set(refs); res = {}
    for b in blocks(cdb):
        m = HEAD.match(b[0]) if b else None
        if m and m.group(1) in want:
            res[m.group(1)] = parse(b)
            if len(res) == len(want):
                break
    return res

def main(cdb, out, refs):
    if len(refs) == 1 and refs[0].startswith('@'):
        refs = [l.strip() for l in open(refs[0][1:]) if l.strip()]
    res = summarize(cdb, refs)
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, COLS); w.writeheader()
        for r in refs:
            if r in res:
                w.writerow({k: res[r].get(k, '') for k in COLS})
            else:
                print('NOT FOUND', r)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
