#!/usr/bin/env python3
"""Select the NLSY79 variables needed for the person-year earnings file.

Usage: python3 -I nls_nlsy79_select.py <codebook_index.csv> <codebook.cdb> <out_selection.csv>

Nothing is taken from memory: every variable is located by its question name
(QNAME) and survey year in the index built from the codebook shipped in
nlsy79_all_1979-2022.zip, and its title is asserted to contain the expected
words. The output carries the codebook metadata (question text, universe,
min/max, notes) that feeds child_return/outputs/nls_variable_map.csv.
"""
import csv, re, sys
import pandas as pd
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # our own scripts dir (needed under python3 -I)
from nls_codebook_summary import summarize, COLS

ROUNDS = list(range(1979, 1995)) + list(range(1996, 2023, 2))

def pick(idx, year, names, must, concept, required=True):
    """first qname in `names` present for `year`; title must contain `must`."""
    sub = idx[idx.year == str(year)]
    for n in names:
        hit = sub[sub.qname == n]
        if len(hit) == 1:
            r = hit.iloc[0]
            assert re.search(must, r.title, re.I), (concept, year, n, r.title)
            return dict(concept=concept, survey_year=year, refnum=r.refnum, qname=r.qname)
        assert len(hit) == 0, (concept, year, n, len(hit))
    assert not required, ('missing', concept, year, names)
    return None

def main(index_csv, cdb, out):
    idx = pd.read_csv(index_csv, dtype=str).fillna('')
    assert sorted(int(y) for y in idx.year.unique() if y.isdigit()) == ROUNDS
    sel = []
    add = lambda r: sel.append(r) if r else None
    # --- fixed / cross-round
    for concept, year, names, must in [
        ('person_id', 1979, ['CASEID'], 'IDENTIFICATION CODE'),
        ('birth_year', 1979, ['Q1-3_A~Y'], 'DATE OF BIRTH - YEAR'),
        ('country_of_birth', 1979, ['FAM-2A'], 'COUNTRY OF BIRTH'),
        ('country_of_birth_1983', 1983, ['FAM-2A'], 'COUNTRY OF BIRTH'),
        ('mother_hgc', 1979, ['HGC-MOTHER'], "HIGHEST GRADE COMPLETED BY R'S MOTHER"),
        ('father_hgc', 1979, ['HGC-FATHER'], "HIGHEST GRADE COMPLETED BY R'S FATHER"),
        ('sample_id', 1979, ['SAMPLE_ID'], 'SAMPLE IDENTIFICATION CODE'),
        ('sex', 1979, ['SAMPLE_SEX'], 'SEX OF R'),
        ('race_screener', '78SCRN', ['SAMPLE_RACE'], 'RACIAL/ETHNIC COHORT'),
        ('own_hgc_ever', 'XRND', ['HGC_EVER'], 'HIGHEST GRADE EVER COMPLETED'),
        ('own_degree_ever', 'XRND', ['HIGHEST_DEGREE_EVER'], 'HIGHEST DEGREE EVER RECEIVED'),
        ('last_interview_round', 'XRND', ['LASTINT'], 'LAST INTERVIEW'),
    ]:
        add(pick(idx, year, names, must, concept))
    # --- per round
    for y in ROUNDS:
        yy = '%02d' % (y % 100)
        add(pick(idx, y, ['Q13-5_TRUNC_REVISED', 'Q13-5_TRUNC', 'Q13-5'], 'INCOME FROM WAGES AND SALARY IN PAST CALENDAR YEAR', 'wage'))
        if pick(idx, y, ['Q13-5_TRUNC_REVISED'], 'WAGES', 'x', required=False):
            add(pick(idx, y, ['Q13-5'], 'INCOME FROM WAGES AND SALARY IN PAST CALENDAR YEAR', 'wage_original_topcode'))
        add(pick(idx, y, ['Q13-9_TRUNC_REVISED', 'Q13-9_TRUNC', 'Q13-9'], 'INCOME FROM FARM OR BUSINESS IN PAST CALENDAR YEAR', 'selfemp'))
        if pick(idx, y, ['Q13-9_TRUNC_REVISED'], 'FARM', 'x', required=False):
            add(pick(idx, y, ['Q13-9'], 'INCOME FROM FARM OR BUSINESS IN PAST CALENDAR YEAR', 'selfemp_original_topcode'))
        if y <= 2016:
            add(pick(idx, y, ['Q13-6'], 'RECEIVED ANY INCOME FROM OWN FARM', 'gate_farm'))
            add(pick(idx, y, ['Q13-7'], 'RECEIVED ANY INCOME FROM OWN BUSINESS OR PRACTICE', 'gate_business'))
            add(pick(idx, y, ['Q13-3_TRUNC', 'Q13-3'], 'INCOME FROM MILITARY SERVICE', 'military_income'))
            add(pick(idx, y, ['Q13-2'], 'RECEIVED ANY INCOME FROM MILITARY SERVICE', 'gate_military', required=(y >= 1980)))
        else:  # 2018+: one select-all-that-apply item; no military income question
            add(pick(idx, y, ['Q13-6~000001'], 'RECEIVED ANY INCOME FROM OWN FARM', 'gate_farm'))
            add(pick(idx, y, ['Q13-6~000002'], 'RECEIVED ANY INCOME FROM OWN FARM', 'gate_business'))
            add(pick(idx, y, ['Q13-6~000003'], 'RECEIVED ANY INCOME FROM OWN FARM', 'gate_neither'))
            assert pick(idx, y, ['Q13-3_TRUNC', 'Q13-3'], 'MILITARY', 'x', required=False) is None
        add(pick(idx, y, ['RNI'], 'REASON FOR NONINTERVIEW', 'reason_noninterview', required=(y >= 1980)))
        add(pick(idx, y, ['SAMPWEIGHT'], 'SAMPLING WEIGHT', 'weight'))
        add(pick(idx, y, ['HGCREV' + yy], 'HIGHEST GRADE COMPLETED AS OF MAY 1', 'own_hgc_round', required=(y <= 2016)))
        add(pick(idx, y, ['CURDATE~Y'], 'DATE OF INTERVIEW - YEAR', 'interview_year', required=(y >= 1993)))
        add(pick(idx, y, ['PAST_CALENDAR_YEAR'], 'PAST CALENDAR YEAR', 'past_calendar_year', required=(y >= 2006)))
    s = pd.DataFrame(sel)
    assert s.refnum.is_unique
    meta = summarize(cdb, list(s.refnum))
    for c in COLS:
        if c not in ('refnum', 'qname'):
            s[c] = [meta[r].get(c, '') for r in s.refnum]
    s['csv_column'] = s.refnum.str.replace('.', '', regex=False)
    s.to_csv(out, index=False, quoting=csv.QUOTE_MINIMAL)
    print(s.groupby('concept').size().to_string())

if __name__ == '__main__':
    main(*sys.argv[1:4])
