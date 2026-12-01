#!/usr/bin/env python3
"""Task 5 - parse BLS Bulletin 357 (1924), Table 3: average expenditure by city x income group, 1917-19.

Input : text produced by `pdftotext -layout bls_0357_1924.pdf` (FRASER scan, OCR text layer)
        https://fraser.stlouisfed.org/files/docs/publications/bls/bls_0357_1924.pdf
Output: CSV of city x income-group cells that pass an internal arithmetic check
        (food/total and clothing/total must reproduce the printed per-cent row within 0.06 pt).
Cells that fail the check are NOT repaired by guesswork; they are written to a reject file.
Run:  python3 -I task5_parse_bls357.py <t.txt> <out.csv> <rejects.csv>
"""
import re, sys, csv

S = r'[,\.]? ?'
LABELS = [
    (r'^\W*.?.?nder \$ ?900', 'under_900'),
    (r'^\W*\$ ?[89]00 and .?nder \$ ?[1l]' + S + r'200', '900_1200'),
    (r'^\W*\$ ?[1l]' + S + r'200 and .?nder \$ ?[1l]' + S + r'500', '1200_1500'),
    (r'^\W*\$ ?[1l]' + S + r'500 and .?nder \$ ?[1l]' + S + r'800', '1500_1800'),
    (r'^\W*\$ ?[1l]' + S + r'800 and .?nder \$ ?2' + S + r'-?100', '1800_2100'),
    (r'^\W*\$ ?2' + S + r'100 and .?nder \$ ?2' + S + r'500', '2100_2500'),
    (r'^\W*\$ ?2' + S + r'500 and over', '2500_plus'),
    (r'^\W*A ?ll incomes', 'all'),
]
CITY = re.compile(r"^\s*([A-Z][A-Z \.\-\']+,\s*[A-Z][A-Za-z\. ]{1,14}\.?)\s*$")

def clean(s):
    s = re.sub(r'[_\.]{3,}', ' ', s)            # dot leaders
    s = s.replace('—', ' ').replace('$', ' ')
    s = re.sub(r'(\d)\. (\d\d)(?!\d)', r'\1.\2', s)   # "143. 55" -> "143.55"
    s = re.sub(r'(\d), ?(\d{3})', r'\1\2', s)          # "1, 524.96" -> "1524.96"
    return s

def parse(path):
    """Rows come in blocks: dollar rows (7 income groups + 'all'), then per-cent rows for the same groups.
    Validation: a dollar row is accepted only if food/total and clothing/total reproduce the printed
    per-cent figures of the matching per-cent row (each within 0.06 percentage point). Rent and fuel are
    not used (their averages exclude families with combined rent+fuel, and carry glued footnote digits)."""
    seq = []           # (kind, label, tokens, line_no, raw, city)
    city = None
    in_t3 = False
    for ln, raw in enumerate(open(path, errors='replace'), 1):
        line = raw.rstrip('\n')
        if not in_t3:
            # skip everything before Table 3 (Table 2 is the national summary by income group)
            if re.search(r'T ?able 3', line): in_t3 = True
            continue
        if re.search(r'ANALYSIS OF GENERAL TABLES', line): break
        m = CITY.match(line)
        if m and 'COST OF' not in line and 'TABLE' not in line.upper() and 'EXPENDITURES' not in line:
            city = re.sub(r'\s+', '', m.group(1)).replace(',', ', ')
            continue
        st = line.strip()
        lab = None
        for pat, name in LABELS:
            mm = re.match(pat, st)
            if mm:
                lab = name; rest = st[mm.end():]; break
        if lab is None:
            continue
        toks = re.findall(r'\d+\.\d+|\d+', clean(rest))
        if len(toks) >= 10 and '.' not in toks[0] and re.fullmatch(r'\d{1,2}\.\d', toks[1]) and re.fullmatch(r'\d\.\d\d', toks[2]):
            seq.append(('D', lab, toks, ln, st, city))
        else:
            pct = [t for t in toks if re.fullmatch(r'\d{1,3}\.\d', t)]
            if len(pct) >= 5 and len(toks) < 20:
                seq.append(('P', lab, pct, ln, st, city))
    rows, rejects = [], []
    i = 0
    block = 0
    while i < len(seq):
        if seq[i][0] != 'D':
            i += 1; continue
        j = i
        while j < len(seq) and seq[j][0] == 'D': j += 1
        k = j
        while k < len(seq) and seq[k][0] == 'P': k += 1
        dblock, pblock = seq[i:j], seq[j:k]
        block += 1
        pmap = {}
        for _, lab, pct, ln, st, c in pblock:
            pmap.setdefault(lab, pct)
        for _, lab, toks, ln, st, c in dblock:
            n = int(toks[0]); persons = float(toks[1]); eam = float(toks[2])
            money = [float(t) for t in toks[3:] if re.fullmatch(r'\d+\.\d\d', t)]
            rec = None
            pct = pmap.get(lab)
            if pct and len(money) >= 5:
                food, cloth = money[0], money[1]
                for total in money[3:9]:
                    if total <= food + cloth: continue
                    fs, cs = 100 * food / total, 100 * cloth / total
                    for a in range(0, min(2, len(pct) - 1)):
                        if abs(fs - float(pct[a])) <= 0.06 and abs(cs - float(pct[a + 1])) <= 0.06:
                            rec = dict(city=c, income_group=lab, n_families=n, persons=persons, eam=eam, block_id=block,
                                       food=food, clothing=cloth, total=total, food_pct_printed=float(pct[a]), src_line=ln)
                            break
                    if rec: break
            if rec: rows.append(rec)
            else: rejects.append(dict(city=c, income_group=lab, src_line=ln, raw=re.sub(r'\s+', ' ', st)[:300]))
        i = k
    return rows, rejects

if __name__ == '__main__':
    rows, rej = parse(sys.argv[1])
    with open(sys.argv[2], 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    with open(sys.argv[3], 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['city', 'income_group', 'src_line', 'raw']); w.writeheader(); w.writerows(rej)
    cells = [r for r in rows if r['income_group'] != 'all']
    print('accepted rows', len(rows), 'of which income cells', len(cells), 'cities', len({r['city'] for r in rows}),
          'families in accepted income cells', sum(r['n_families'] for r in cells), 'rejects', len(rej))
