#!/usr/bin/env python3
"""Task 5 - parse BLS Bulletin 648 vol. II (1940) "Family Expenditures in Selected Cities, 1935-36: Food",
CHICAGO white nonrelief native-born husband-wife families, by family type x income class:
  Table 2 panel B  (total expenditure)                       -> columns all, I..VII
  Table 3          (food: value of all food, food purchased, at home, away) -> by family type
Source text: pdftotext -layout of https://fraser.stlouisfed.org/files/docs/publications/bls/bls_0648_1940pt2.pdf

  Table 1 panels A/B (eligible families = population counts; families reporting = unweighted n)
Validation (no guess-repair): Table 1 rows kept only if family types I..VII add to the printed total; a Table 3 row is kept only if  purchased == at_home + away  (within $0.15).
Table 2 rows are kept only for income classes $500-$4,999 where 8 integer cells are present and each
family-type value lies within a plausible band around the income-class bounds (0.6x lower .. 1.8x upper).
Run: python3 -I task5_parse_bls648_chicago.py <t.txt> <out.csv>
"""
import re, sys, csv

CLASSES = [(500, 749), (750, 999), (1000, 1249), (1250, 1499), (1500, 1749), (1750, 1999), (2000, 2249),
           (2250, 2499), (2500, 2999), (3000, 3499), (3500, 3999), (4000, 4999)]
TYPES = ["I", "II", "III", "IV", "V", "VI", "VII"]


def label_class(s):
    m = re.match(r'^\s*\$?\s*([\d,\.]+)\s*[-~—]\s*[\$S8I1]?\s*([\d,\.Q^]+)', s)
    if not m:
        return None
    lo = re.sub(r'\D', '', m.group(1))
    if not lo:
        return None
    lo = int(lo)
    for c in CLASSES:
        if c[0] == lo or (lo == 3560 and c[0] == 3500):   # one OCR slip "$3,560-$3,999" in the scan
            return c, m.end()
    return None


def nums_money(s):
    s = re.sub(r'[_]{2,}|(\.\s?){3,}', ' ', s)
    s = re.sub(r'(\d)\.\s+(\d\d)(?!\d)', r'\1.\2', s)        # "347. 60" -> "347.60"
    s = re.sub(r'(\d)[,\.]\s?(\d{3}\.\d\d)', r'\1\2', s)     # "1,076.50" / "1.125.40" -> "1076.50"
    return [float(x) for x in re.findall(r'\d+\.\d\d(?!\d)', s)]


def nums_int(s):
    s = re.sub(r'[_]{2,}|(\.\s?){3,}', ' ', s)
    s = re.sub(r'(\d)[,\.]\s?(\d{3})(?!\d)', r'\1\2', s)
    return [int(x) for x in re.findall(r'(?<![\d\.])\d{3,5}(?![\d\.])', s)]


def main(path, out):
    L = open(path, errors='replace').read().split('\n')
    # ---- Table 2, Chicago: locate header then panel "B. Expenditure"
    t2 = next(i for i, s in enumerate(L) if 'CHICAGO, ILL.: WHITE FAMILIES' in s and
              any('Occupational group' in x for x in L[i:i + 4]) and any('A. Income' in x for x in L[i:i + 14]))
    b = next(i for i in range(t2, t2 + 120) if re.search(r'B\. Expenditure', L[i]))
    exp = {}
    for i in range(b + 1, b + 60):
        if 'See explanation of tables' in L[i]:
            break
        lc = label_class(L[i])
        if not lc:
            continue
        c, end = lc
        v = nums_int(L[i][end:])
        if len(v) >= 8 and all(0.6 * c[0] <= x <= 1.8 * c[1] for x in v[:8]):
            exp[c] = dict(zip(["all"] + TYPES, v[:8]))
    # ---- Table 1, Chicago: A. eligible families (population counts), B. families reporting on expenditures
    t1 = next(i for i, s in enumerate(L) if 'CHICAGO, ILL.: WHITE FAMILIES' in s and i < t2)
    pa = next(i for i in range(t1, t1 + 40) if re.search(r'A\. Total number of eligible', L[i]))
    pb = next(i for i in range(pa, pa + 60) if re.search(r'B\. Number of families reporting', L[i]))
    elig, rep = {}, {}
    for lo, hi, store in ((pa + 1, pb, elig), (pb + 1, pb + 40, rep)):
        for i in range(lo, hi):
            if 'See explanation of tables' in L[i]:
                break
            lc = label_class(L[i])
            if not lc:
                continue
            c, end = lc
            txt = re.sub(r'[_]{2,}|(\.\s?){3,}', ' ', L[i][end:])
            txt = re.sub(r'(\d),\s?(\d{3})(?!\d)', r'\1\2', txt)
            v = [int(x) for x in re.findall(r'(?<![\d\.\(])\d{1,5}(?![\d\.])', txt)]
            if len(v) >= 8 and sum(v[1:8]) == v[0]:            # family types I..VII must add to the printed total
                store[c] = dict(zip(["all"] + TYPES, v[:8]))
    # ---- Table 3, Chicago: sections by family type
    t3 = next(i for i, s in enumerate(L) if 'CHICAGO, ILL.: WHITE FAMILIES' in s and i > b and
              any('Food away from home' in x for x in L[i:i + 12]))
    food = {}
    cur = None
    for i in range(t3, t3 + 260):
        s = L[i]
        if re.search(r'PROVIDENCE', s):
            break
        m = re.match(r'^\s*F ?a ?m ?i ?l ?y\s+t ?y ?p ?e\s+([IV ]+?)\s*!?\s*$', s)
        if m:
            cur = m.group(1).replace(' ', ''); continue
        if re.match(r'^\s*A ?l ?l\s+f ?a ?m ?i ?l ?i ?e ?s\s*$', s):
            cur = 'all'; continue
        lc = label_class(s)
        if not lc or cur is None:
            continue
        c, end = lc
        v = nums_money(s[end:])
        if len(v) >= 4 and abs(v[1] - (v[2] + v[3])) <= 0.15:
            food[(cur, c)] = dict(food_value_all=v[0], food_purchased=v[1], food_home=v[2], food_away=v[3], src_line=i + 1)
    rows = []
    for (t, c), f in sorted(food.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        if c in exp and t in exp[c] and c in elig and c in rep:
            rows.append(dict(city='Chicago (white, native-born, nonrelief, husband-wife)', family_type=t,
                             income_lo=c[0], income_hi=c[1], total_expenditure=exp[c][t],
                             n_eligible_population=elig[c][t], n_reporting=rep[c][t], **f))
    with open(out, 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    from collections import Counter
    print('table1 classes validated (A,B)', len(elig), len(rep), 'table2 classes parsed', len(exp), 'table3 rows validated', len(food), 'merged cells', len(rows),
          dict(Counter(r['family_type'] for r in rows)))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
