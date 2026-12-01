#!/usr/bin/env python3
"""Index an NLS Investigator codebook (.cdb) into one row per variable.

Usage: python3 -I nls_codebook_index.py <codebook.cdb> <out_index.csv>

The .cdb is plain text: blocks separated by a line of 80 dashes. The first
line of each block is `REFNUM  [QUESTION_NAME]   Survey Year: YYYY`; the
variable title follows after the PRIMARY/SECONDARY VARIABLE line. The file is
treated as untrusted data (text parsing only; nothing is executed).
"""
import csv, re, sys

HEAD = re.compile(r'^([A-Z]\d{5}\.\d{2})\s+\[(.+?)\]\s+Survey Year:\s*(\S+)')

def blocks(path):
    cur = []
    with open(path, encoding='latin-1') as f:
        for line in f:
            if line.startswith('-' * 60):
                if cur:
                    yield cur
                cur = []
            else:
                cur.append(line.rstrip('\n'))
    if cur:
        yield cur

def main(cdb, out):
    n = 0
    with open(out, 'w', newline='') as fo:
        w = csv.writer(fo)
        w.writerow(['refnum', 'qname', 'year', 'title', 'block_no'])
        for i, b in enumerate(blocks(cdb)):
            m = HEAD.match(b[0]) if b else None
            if not m:
                continue
            title = ''
            for line in b[1:]:
                s = line.strip()
                if not s or s.endswith('VARIABLE'):
                    continue
                title = s
                break
            w.writerow([m.group(1), m.group(2), m.group(3), title, i])
            n += 1
    print('variables indexed:', n)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
