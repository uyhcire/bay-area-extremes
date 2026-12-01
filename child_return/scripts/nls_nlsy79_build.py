#!/usr/bin/env python3
"""Build the NLSY79 person x survey-round earnings file keyed by parents' schooling.

Usage:
  python3 -I nls_nlsy79_build.py <selection.csv> <selected_wide.parquet> \
      <out_person_year.parquet> <out_variable_map_rows.csv>

Inputs come from nls_nlsy79_select.py (variables located in the codebook that
ships with nlsy79_all_1979-2022.zip) and nls_extract_columns.py. No value is
imputed, smoothed or top-code adjusted; values are delivered as recorded.

Missing-value codes (codebook, every variable block): -1 refusal, -2 don't
know, -3 invalid skip, -4 valid skip, -5 non-interview.

One row per person x survey round (30 rounds: 1979-1994 annual, 1996-2022
biennial), including rounds where the respondent was not interviewed
(`interviewed` = 0, incomes NaN).
"""
import os, sys
import numpy as np
import pandas as pd

MISS = {-1: 'refused', -2: 'dont_know', -3: 'invalid_skip', -4: 'valid_skip', -5: 'noninterview'}


def col(sel, concept, year=None):
    s = sel[sel.concept == concept]
    if year is not None:
        s = s[s.survey_year == str(year)]
    assert len(s) <= 1, (concept, year)
    return s.iloc[0] if len(s) else None


def topcode_flag(x, rule_text, qname):
    """Flag top-coded values of one income variable (x = valid values >= 0, NaN otherwise).

    NLSY79 top-codes by replacing the top group with ONE shared value (the group
    average, or 75,001 / 100,001 in the original 1982-88 variables), which is
    then the maximum of the variable. A value is flagged when it equals the
    maximum AND the codebook entry documents top-coding (a NOTE mentioning
    topcode/truncation, or TRUNC in the question name) AND at least two
    respondents share that maximum. Returns (flag, topcode_value or NaN, n_at_value).
    """
    documented = ('TRUNC' in qname.upper()) or ('TOPCODE' in rule_text.upper()) or ('TRUNCAT' in rule_text.upper())
    v = x.dropna()
    if not documented or v.empty:
        return pd.Series(0, index=x.index), np.nan, 0
    mx = v.max()
    n = int((v == mx).sum())
    if n < 2:
        return pd.Series(0, index=x.index), np.nan, n
    return (x == mx).astype(int), float(mx), n


def main(sel_csv, wide_pq, out_pq, out_map):
    sel = pd.read_csv(sel_csv, dtype=str).fillna('')
    w = pd.read_parquet(wide_pq)
    g = lambda r: w[r.csv_column]
    rounds = sorted(int(y) for y in sel[sel.concept == 'wage'].survey_year)

    # ---------------- person-level ----------------
    p = pd.DataFrame({'person_id': g(col(sel, 'person_id'))})
    assert p.person_id.is_unique
    p['study'] = 'NLSY79'
    sexraw = g(col(sel, 'sex'))
    assert set(sexraw.unique()) <= {1, 2}                     # codebook: 1 MALE, 2 FEMALE
    p['sex'] = sexraw.map({1: 'M', 2: 'F'})
    by = g(col(sel, 'birth_year'))
    assert by.between(57, 64).all()                           # codebook: 2-digit year 57..64
    p['birth_year'] = 1900 + by
    cob79 = g(col(sel, 'country_of_birth'))                   # 1 IN THE US, 2 IN OTHER COUNTRY
    cob83 = g(col(sel, 'country_of_birth_1983'))              # 1 IN THE US, 0 IN OTHER COUNTRY
    us = pd.Series(np.nan, index=p.index)
    us[cob79 == 1] = 1.0; us[cob79 == 2] = 0.0
    src = pd.Series(np.where(us.notna(), '1979', ''), index=p.index)
    fill = us.isna() & cob83.isin([0, 1])
    us[fill] = cob83[fill].astype(float); src[fill] = '1983'
    p['us_born'] = us; p['us_born_source'] = src
    p['country_of_birth_raw_1979'] = cob79
    p['country_of_birth_raw_1983'] = cob83
    for who in ('father', 'mother'):
        raw = g(col(sel, who + '_hgc'))                       # 0..20 grades, 95 UNGRADED, negatives missing
        p[who + '_educ_raw'] = raw
        p[who + '_educ_years'] = raw.where(raw.between(0, 20)).astype(float)
    sid = g(col(sel, 'sample_id'))
    p['sample_id_raw'] = sid
    p['sample_type'] = np.select([sid.between(1, 8), sid.between(9, 14), sid.between(15, 20)],
                                 ['cross_sectional', 'supplemental', 'military'], 'unknown')
    assert (p.sample_type != 'unknown').all()
    # codebook SAMPLE_ID labels: 9/12 = supplemental poor white (male/female), 10/13 black, 11/14 hispanic
    p['sample_subtype'] = sid.map({**{i: 'cross_sectional' for i in range(1, 9)},
                                   9: 'sup_poor_white', 12: 'sup_poor_white', 10: 'sup_black', 13: 'sup_black',
                                   11: 'sup_hispanic', 14: 'sup_hispanic', **{i: 'military' for i in range(15, 21)}})
    p['race_screener_raw'] = g(col(sel, 'race_screener'))     # 1 HISPANIC, 2 BLACK, 3 NON-BLACK NON-HISPANIC
    hgc = g(col(sel, 'own_hgc_ever'))                         # 0..20, 93 PRE-K, 94 K, 95 UNGRADED
    deg = g(col(sel, 'own_degree_ever'))                      # 1 HS diploma or equiv ... 8 other; -4 valid skip
    last = g(col(sel, 'last_interview_round'))
    p['last_interview_round'] = last
    p['own_hgc_ever_raw'] = hgc
    p['own_degree_ever_raw'] = deg
    hy = hgc.where(hgc.between(0, 20)).astype(float)
    hy[hgc.isin([93, 94])] = 0.0
    # "final" attainment = cumulative HGC_EVER / HIGHEST_DEGREE_EVER, kept only when the
    # last interview that could have updated it was at or after age 30 (LASTINT - birth year)
    p['final_educ_age'] = last - p.birth_year
    ok30 = p.final_educ_age >= 30
    p['own_educ_years_final'] = hy.where(ok30)
    p['own_degree_final_raw'] = deg.where(ok30).astype(float)
    e4 = pd.Series(pd.NA, index=p.index, dtype='object')
    byyears = pd.cut(hy, [-1, 11, 12, 15, 99], labels=['lt_hs', 'hs', 'some_college', 'ba_plus']).astype(object)
    e4[:] = byyears                                           # fallback: years of school
    e4[deg == 1] = np.where(hy[deg == 1] >= 13, 'some_college', 'hs')   # HS diploma or equivalent (GED)
    e4[deg == 2] = 'some_college'                             # associate
    e4[deg.between(3, 7)] = 'ba_plus'                         # BA, BS, MA, PhD, professional
    e4[(deg == 1) & hy.isna()] = 'hs'
    p['own_educ4_final'] = e4.where(ok30)
    p['own_educ4_rule'] = np.select([deg.between(1, 7), hy.notna()], ['degree', 'years_only'], 'unknown')
    wb = col(sel, 'weight', 1979)
    p['weight_base'] = g(wb) / 100.0                          # 2 implied decimal places (codebook)

    # ---------------- person x round ----------------
    out, maprows = [], []
    for y in rounds:
        d = pd.DataFrame({'person_id': p.person_id, 'survey_year': y})
        rni = col(sel, 'reason_noninterview', y)
        wraw = g(col(sel, 'wage', y))
        if rni is None:                                       # 1979: everyone interviewed, no RNI variable
            assert y == 1979 and (wraw != -5).all()
            d['interviewed'] = 1
            d['noninterview_reason_raw'] = np.nan
        else:
            r = g(rni)
            d['interviewed'] = (r == -4).astype(int)          # RNI valid skip = interviewed
            d['noninterview_reason_raw'] = r.where(r > 0).astype(float)
            assert ((wraw == -5) == (d.interviewed == 0)).all(), y
        wt = g(col(sel, 'weight', y)) / 100.0
        assert ((wt > 0) == (d.interviewed == 1)).all(), y    # weight is 0 for non-respondents
        d['weight_round'] = wt

        # income reference year
        pcy = col(sel, 'past_calendar_year', y)
        iy = pd.Series(y - 1, index=d.index)
        if pcy is not None:
            v = g(pcy)
            iy = iy.where(~(v > 0), v)
            d['income_year_source'] = np.where(v > 0, 'PAST_CALENDAR_YEAR', 'survey_year_minus_1')
        else:
            d['income_year_source'] = 'survey_year_minus_1'
        d['income_year'] = iy.astype(int)
        cy = col(sel, 'interview_year', y)
        if cy is not None:
            iv = g(cy).where(g(cy) > 0).astype(float)
            d['interview_year'] = iv.where(~(iv < 100), iv + 1900)   # the 1993 round stores a 2-digit year (93)
        else:
            d['interview_year'] = np.nan

        # wages
        d['incwage'] = wraw.where(wraw >= 0).astype(float)
        d['incwage_missing_reason'] = wraw.map(MISS).where(wraw < 0, '')
        # farm / business
        sraw = g(col(sel, 'selfemp', y))
        assert sraw.min() >= -5, y                            # no negative (loss) amounts exist in the file
        gf, gb = g(col(sel, 'gate_farm', y)), g(col(sel, 'gate_business', y))
        gn = col(sel, 'gate_neither', y)
        if gn is None:
            none = (gf == 0) & (gb == 0)
        else:
            none = (g(gn) == 1) & (gf == 0) & (gb == 0)
        se = sraw.where(sraw >= 0).astype(float)
        se[(sraw == -4) & none] = 0.0                         # asked, reported no farm/business income
        d['incse'] = se
        d['incse_missing_reason'] = np.where(se.notna(), '', np.where(
            sraw.isin([-1, -2, -3, -5]), sraw.map(MISS),
            np.where((gf == -4) | (gb == -4), 'valid_skip',
                     # gate answered yes but the amount item was skipped (-4): left NaN, not 0
                     np.where((gf == 1) | (gb == 1), 'gate_yes_amount_skipped', 'gate_missing'))))
        # military pay (asked separately and excluded from the wage question)
        m = col(sel, 'military_income', y)
        if m is not None:
            mraw = g(m)
            mi = mraw.where(mraw >= 0).astype(float)
            gm = col(sel, 'gate_military', y)
            if gm is not None:
                mi[(mraw == -4) & (g(gm) == 0)] = 0.0
            else:                                             # 1979: universe = served in past year; others skip
                mi[(mraw == -4) & (wraw != -4)] = 0.0
            d['incmil'] = mi
            d['incwage_incl_mil'] = d.incwage + d.incmil
        else:                                                 # 2018+: no military-income question
            d['incmil'] = np.nan
            d['incwage_incl_mil'] = d.incwage
        # top-code flags (primary variables)
        for name, concept, src in [('wage', 'wage', 'incwage'), ('se', 'selfemp', 'incse')]:
            r = col(sel, concept, y)
            raw = g(r)
            f, tc, n = topcode_flag(raw.where(raw >= 0).astype(float), r.notes, r.qname)
            d['topcoded_' + name] = f.where(d[src].notna(), 0).astype(int)
            d['topcode_value_' + name] = tc
        # original (pre-revision) top-coded variables, 1982-2000
        for name, concept in [('incwage_orig', 'wage_original_topcode'), ('incse_orig', 'selfemp_original_topcode')]:
            r = col(sel, concept, y)
            if r is None:
                d[name] = np.nan
            else:
                raw = g(r)
                d[name] = raw.where(raw >= 0).astype(float)
        hr = col(sel, 'own_hgc_round', y)
        d['own_hgc_round_raw'] = g(hr).astype(float) if hr is not None else np.nan
        out.append(d)

        # variable-map rows
        for concept in ['wage', 'wage_original_topcode', 'selfemp', 'selfemp_original_topcode', 'gate_farm',
                        'gate_business', 'gate_neither', 'military_income', 'gate_military',
                        'reason_noninterview', 'weight', 'own_hgc_round', 'interview_year', 'past_calendar_year']:
            r = col(sel, concept, y)
            if r is None:
                continue
            rule = ''
            if concept in ('wage', 'selfemp'):
                nm = 'wage' if concept == 'wage' else 'se'
                tc = d['topcode_value_' + nm].iloc[0]
                nflag = int(d['topcoded_' + nm].sum())
                nvalid = int(d['incwage' if nm == 'wage' else 'incse'].notna().sum())
                if nflag:
                    rule = ('Codebook: %s || In data: %d of %d valid values share the maximum %d (flagged top-coded).'
                            % (r.notes or 'question name carries _TRUNC (no note text)', nflag, nvalid, tc))
                else:
                    rule = ('Codebook: %s || In data: no shared maximum; max %s; none flagged.'
                            % (r.notes or 'no truncation note for this year', r['max']))
            elif concept in ('wage_original_topcode', 'selfemp_original_topcode', 'military_income'):
                rule = 'Codebook: %s || max in data %s' % (r.notes or 'no note', r['max'])
            maprows.append(dict(study='NLSY79', survey_year=y, concept=concept, reference_number=r.refnum,
                                variable_name=r.qname, question_text=(r.title + ' -- ' + r.question).strip(' -'),
                                universe=r.universe, topcode_rule=rule,
                                codes=r.categories[:600], source_file='nlsy79_all_1979-2022.zip :: nlsy79_all_1979-2022.cdb / .csv'))

    for concept in ['person_id', 'birth_year', 'country_of_birth', 'country_of_birth_1983', 'mother_hgc', 'father_hgc',
                    'sample_id', 'sex', 'race_screener', 'own_hgc_ever', 'own_degree_ever', 'last_interview_round']:
        r = col(sel, concept)
        maprows.append(dict(study='NLSY79', survey_year=r.survey_year, concept=concept, reference_number=r.refnum,
                            variable_name=r.qname, question_text=(r.title + ' -- ' + r.question).strip(' -'),
                            universe=r.universe, topcode_rule='', codes=r.categories[:600],
                            source_file='nlsy79_all_1979-2022.zip :: nlsy79_all_1979-2022.cdb / .csv'))

    L = pd.concat(out, ignore_index=True).merge(p, on='person_id', how='left')
    L['age'] = L.income_year - L.birth_year
    L['income_year_nominal'] = L.survey_year - 1
    front = ['study', 'person_id', 'sex', 'birth_year', 'us_born', 'father_educ_years', 'mother_educ_years',
             'father_educ_raw', 'mother_educ_raw', 'own_educ_years_final', 'own_degree_final_raw', 'own_educ4_final',
             'income_year', 'age', 'survey_year', 'interviewed', 'incwage', 'incse', 'topcoded_wage', 'topcoded_se',
             'weight_round', 'weight_base', 'sample_type']
    L = L[front + [c for c in L.columns if c not in front]]
    L = L.sort_values(['person_id', 'survey_year']).reset_index(drop=True)
    assert not L.duplicated(['person_id', 'survey_year']).any()
    L.to_parquet(out_pq, index=False)
    pd.DataFrame(maprows).to_csv(out_map, index=False)
    print(L.shape, 'persons', L.person_id.nunique(), 'rounds', L.survey_year.nunique())
    print('dup person x income_year rows:', int(L[L.interviewed == 1].duplicated(['person_id', 'income_year'], keep=False).sum()))


if __name__ == '__main__':
    main(*sys.argv[1:5])
