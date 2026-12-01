#!/usr/bin/env python3
"""Print full codebook blocks for given reference numbers.

Usage: python3 -I nls_codebook_show.py <codebook.cdb> REFNUM [REFNUM ...]
(REFNUM as in the codebook, e.g. R01554.00). Text parsing only.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # our own scripts dir (needed under python3 -I)
from nls_codebook_index import blocks, HEAD  # same directory (our own code)

def main(cdb, refs):
    want = set(refs)
    for b in blocks(cdb):
        m = HEAD.match(b[0]) if b else None
        if m and m.group(1) in want:
            print('\n'.join(b)); print('=' * 80)
            want.discard(m.group(1))
            if not want:
                break
    if want:
        print('NOT FOUND:', sorted(want))

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])
