#!/usr/bin/env python3
"""Validation tables for the NLS person-year earnings files.

Usage:
  python3 -I nls_validate.py <cps_profile.csv> <out_dir> <study_person_year.parquet> [...]

Writes into <out_dir>:
  nls_validation.csv            one row per study x income year: counts, weighted wage
                                statistics by sex, top-code shares, parental-schooling
                                missingness and (binned) distributions
  nls_validation_vs_cps.csv     study x sex x age: weighted mean wage for the 5-year birth
                                window vs child_return/outputs/earnings_by_cohort_age.csv
                                (educ_group = all, preferred = 1)
  nls_parent_educ_distribution.csv  person-level distribution of each parent's highest grade
  nls_attrition_by_parent_educ.csv  share interviewed by round and parental-schooling bin

Weights: the round's own sampling weight (weight_round) for income statistics,
the first-round weight (weight_base) for person-level distributions. Nothing is
imputed; means include true zeros and exclude missing (NaN) incomes.
"""
import sys
import numpy as np
import pandas as pd

BINS = [-1, 8, 11, 12, 15, 99]
LABS = ['0_8', '9_11', '12', '13_15', '16p']
COHORTS = {1920: (1918, 1922), 1930: (1928, 1932), 1940: (1938, 1942), 1950: (1948, 1952), 1960: (1958, 1962)}


def wmean(x, w):
    ok = x.notna() & w.notna() & (w > 0)
    return float(np.average(x[ok], weights=w[ok])) if ok.any() else np.nan


def pbin(s):
    return pd.cut(s, BINS, labels=LABS).astype(object).where(s.notna(), 'missing')


def by_income_year(L, key='income_year'):
    """key = 'income_year' (actual reference year) or 'income_year_nominal' (survey round - 1;
    one row per survey round, the right view for smoothness checks when a round's
    interviews straddle two calendar years and so two reference years)."""
    rows = []
    for (study, iy), d in L.groupby(['study', key]):
        i = d[d.interviewed == 1]
        r = dict(study=study, grouping='income_year' if key == 'income_year' else 'survey_round',
                 income_year=iy,
                 survey_years='|'.join(str(y) for y in sorted(d.survey_year.unique())),
                 n_interviewed=len(i), n_not_interviewed=int((d.interviewed == 0).sum()),
                 n_wage_valid=int(i.incwage.notna().sum()), n_se_valid=int(i.incse.notna().sum()),
                 share_wage_missing_among_interviewed=float(i.incwage.isna().mean()) if len(i) else np.nan)
        for sx in ('M', 'F'):
            s = i[i.sex == sx]
            r['n_wage_valid_' + sx] = int(s.incwage.notna().sum())
            r['wshare_pos_wage_' + sx] = wmean((s.incwage > 0).astype(float).where(s.incwage.notna()), s.weight_round)
            r['wmean_wage_' + sx] = wmean(s.incwage, s.weight_round)
            if 'incwage_incl_mil' in s:
                r['wmean_wage_incl_mil_' + sx] = wmean(s.incwage_incl_mil, s.weight_round)
            r['wmean_se_' + sx] = wmean(s.incse, s.weight_round)
            r['mean_age_' + sx] = float(s.age.mean()) if len(s) else np.nan
        v = i[i.incwage.notna()]
        r['share_topcoded_wage'] = float(v.topcoded_wage.mean()) if len(v) else np.nan
        v = i[i.incse.notna()]
        r['share_topcoded_se'] = float(v.topcoded_se.mean()) if len(v) else np.nan
        r['share_topcoded_se_among_positive'] = float(v.topcoded_se[v.incse > 0].mean()) if (v.incse > 0).any() else np.nan
        for who in ('father', 'mother'):
            col = who + '_educ_years'
            r['share_%s_educ_missing_interviewed' % who] = float(i[col].isna().mean()) if len(i) else np.nan
            r['share_%s_educ_missing_not_interviewed' % who] = float(d[d.interviewed == 0][col].isna().mean()) if (d.interviewed == 0).any() else np.nan
            r['wmean_%s_educ_years' % who] = wmean(i[col], i.weight_round)
            b = pbin(i[col])
            tot = i.weight_round.sum()
            for lab in LABS + ['missing']:
                r['wshare_%s_educ_%s' % (who, lab)] = float(i.weight_round[b == lab].sum() / tot) if tot > 0 else np.nan
        r['share_both_parents_educ_known_interviewed'] = float((i.father_educ_years.notna() & i.mother_educ_years.notna()).mean()) if len(i) else np.nan
        r['share_us_born_unknown_interviewed'] = float(i.us_born.isna().mean()) if len(i) else np.nan
        rows.append(r)
    return pd.DataFrame(rows)


def vs_cps(L, cps):
    c = cps[(cps.educ_group == 'all') & (cps.preferred == 1) & cps.sex.isin(['M', 'F'])]
    rows = []
    for study, d in L.groupby('study'):
        for coh, (lo, hi) in COHORTS.items():
            x = d[d.birth_year.between(lo, hi) & (d.interviewed == 1)]
            if x.empty:
                continue
            nby = x.birth_year.nunique()
            for (sx, age), s in x.groupby(['sex', 'age']):
                ref = c[(c.cohort == coh) & (c.sex == sx) & (c.age == age)]
                r = dict(study=study, cohort=coh, sex=sx, age=int(age), n_birth_years_in_study=nby,
                         n_birth_years_in_cell=s.birth_year.nunique(), n_wage_valid=int(s.incwage.notna().sum()),
                         income_year_min=int(s.income_year.min()), income_year_max=int(s.income_year.max()),
                         nls_wmean_wage=wmean(s.incwage, s.weight_round),
                         nls_wmean_wage_us_born=wmean(s.incwage[s.us_born == 1], s.weight_round[s.us_born == 1]),
                         nls_wshare_pos_wage=wmean((s.incwage > 0).astype(float).where(s.incwage.notna()), s.weight_round))
                if 'incwage_incl_mil' in s:
                    r['nls_wmean_wage_incl_mil'] = wmean(s.incwage_incl_mil, s.weight_round)
                if 'sample_type' in s and (s.sample_type == 'cross_sectional').any():
                    cs = s[s.sample_type == 'cross_sectional']
                    r['nls_wmean_wage_incl_mil_cross_sectional_only'] = wmean(cs.get('incwage_incl_mil', cs.incwage), cs.weight_round)
                if len(ref) == 1:
                    q = ref.iloc[0]
                    r.update(cps_mean_wage_nominal=q.mean_wage_nominal, cps_source=q.source, cps_year=q.year,
                             cps_n=q.n_unweighted, cps_flag=q.flag,
                             ratio_nls_to_cps=r['nls_wmean_wage'] / q.mean_wage_nominal if q.mean_wage_nominal else np.nan)
                    if 'nls_wmean_wage_incl_mil' in r:
                        r['ratio_nls_incl_mil_to_cps'] = r['nls_wmean_wage_incl_mil'] / q.mean_wage_nominal if q.mean_wage_nominal else np.nan
                rows.append(r)
    return pd.DataFrame(rows)


def parent_dist(L):
    P = L.drop_duplicates(['study', 'person_id'])
    rows = []
    for study, d in P.groupby('study'):
        tot = d.weight_base.sum()
        for who in ('father', 'mother'):
            for raw, s in d.groupby(who + '_educ_raw'):
                yrs = s[who + '_educ_years'].iloc[0]
                rows.append(dict(study=study, parent=who, raw_code=raw, educ_years=yrs, n_persons=len(s),
                                 share_unweighted=len(s) / len(d), share_weighted_base=s.weight_base.sum() / tot))
    return pd.DataFrame(rows)


def attrition(L):
    L = L.copy()
    L['father_bin'] = pbin(L.father_educ_years)
    L['mother_bin'] = pbin(L.mother_educ_years)
    rows = []
    for who in ('father', 'mother'):
        g = L.groupby(['study', 'survey_year', who + '_bin'])
        t = g.agg(n_persons=('interviewed', 'size'), n_interviewed=('interviewed', 'sum'),
                  n_wage_valid=('incwage', 'count')).reset_index().rename(columns={who + '_bin': 'educ_bin'})
        t['parent'] = who
        t['share_interviewed'] = t.n_interviewed / t.n_persons
        if 'sample_type' in L:
            cs = L[L.sample_type == 'cross_sectional'].groupby(['study', 'survey_year', who + '_bin']).interviewed.mean()
            t['share_interviewed_cross_sectional_only'] = [cs.get((a, b, c), np.nan) for a, b, c in zip(t.study, t.survey_year, t.educ_bin)]
        rows.append(t)
    return pd.concat(rows, ignore_index=True)


def main(cps_csv, outdir, *files):
    L = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    cps = pd.read_csv(cps_csv)
    if 'income_year_nominal' not in L:
        L['income_year_nominal'] = L['income_year']
    L['income_year_nominal'] = L['income_year_nominal'].fillna(L['income_year']).astype(int)
    pd.concat([by_income_year(L), by_income_year(L, 'income_year_nominal')], ignore_index=True).to_csv(
        outdir + '/nls_validation.csv', index=False)
    vs_cps(L, cps).to_csv(outdir + '/nls_validation_vs_cps.csv', index=False)
    parent_dist(L).to_csv(outdir + '/nls_parent_educ_distribution.csv', index=False)
    attrition(L).to_csv(outdir + '/nls_attrition_by_parent_educ.csv', index=False)
    print('validation written for', sorted(L.study.unique()))


if __name__ == '__main__':
    main(*sys.argv[1:])
