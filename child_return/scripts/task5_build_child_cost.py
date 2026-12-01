#!/usr/bin/env python3
"""Task 5 - per-child cash cost by era -> child_return/outputs/child_cost_by_era.csv

No ICPSR microdata could be obtained without a login, so EVERY row is derived from published
tabulations fetched in this session (flag contains `published_tables_not_microdata`).
See child_return/notes/task5_child_cost_methods.md for sources, definitions and bias directions.

Inputs (all produced/fetched in this session):
  child_return/outputs/cpi_u.csv                                  shared deflator
  child_return/outputs/intermediate/task5_bls357_table3_cells.csv  (task5_parse_bls357.py)
  child_return/outputs/intermediate/task5_bls648_chicago_cells.csv (task5_parse_bls648_chicago.py)
  task5_transcribed.py                                            hand-transcribed table values
Run:  python3 -I child_return/scripts/task5_build_child_cost.py     (from the repo root)
"""
import csv, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import task5_transcribed as T   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, 'child_return', 'outputs')
INTER = os.path.join(OUT, 'intermediate')
PT = 'published_tables_not_microdata'

# ----------------------------------------------------------------------------- deflator
cpi = {int(r['year']): float(r['cpi_u_1982_84_100']) for r in csv.DictReader(open(os.path.join(OUT, 'cpi_u.csv')))}
CPI2025 = cpi[2025]


def defl(years):
    v = sum(cpi[y] for y in years) / len(years)
    return v, CPI2025 / v


rows = []
diag = []


def add(survey, year, band, nch, cost, share, method, cov, n_unw, cpi_years, flag, source, **extra):
    c, f = defl(cpi_years)
    r = dict(survey=survey, year=year, child_age_band=band, n_children=nch,
             cost_nominal='' if cost is None else round(cost, 2),
             cost_2025usd='' if cost is None else round(cost * f, 0),
             cost_as_share_of_mean_family_expenditure='' if share is None else round(share, 4),
             method=method, coverage_note=cov, n_unweighted=n_unw, cpi_u=round(c, 3),
             flag=flag, source=source,
             deflator_note='CPI-U mean of ' + '/'.join(map(str, cpi_years)) + '; 2025=%.1f' % CPI2025)
    r.update(extra)
    rows.append(r)


def wls(y, X, w):
    y, X, w = np.asarray(y, float), np.asarray(X, float), np.asarray(w, float)
    sw = np.sqrt(w)
    beta, *_ = np.linalg.lstsq(X * sw[:, None], y * sw, rcond=None)
    res = y - X @ beta
    dof = len(y) - X.shape[1]
    s2 = float((w * res ** 2).sum() / dof)
    cov = s2 * np.linalg.inv((X * w[:, None]).T @ X)
    return beta, np.sqrt(np.diag(cov)), res


def engel_share(delta_w, b):
    """Share of the with-children family's total spending 'attributable' to the children under the
    Engel criterion.  delta_w = upward shift of the food-share Engel curve relative to the reference
    household, b = d(food share)/d ln(total expenditure) (<0).  Equivalence ratio R = exp(-delta_w/b);
    share = 1 - 1/R."""
    R = math.exp(-delta_w / b)
    return 1 - 1 / R, R


# ============================================================================= 1917-19
def do_1917():
    S = 'BLS Cost of Living in the United States 1917-19 (published tables, Bull. 357; not ICPSR 8299 microdata)'
    cov = ('White wage-earner / small-salaried husband-wife families WITH at least one child, no boarders, '
           '92 industrial centers, 1918-19. Not reweighted to national composition (no childless, rural, '
           'nonwhite, relief or high-income families in the published cells).')
    cells = [r for r in csv.DictReader(open(os.path.join(INTER, 'task5_bls357_table3_cells.csv')))
             if r['income_group'] != 'all']
    y = [float(r['food']) / float(r['total']) for r in cells]
    w = [float(r['n_families']) for r in cells]
    lnx = [math.log(float(r['total'])) for r in cells]
    per = [float(r['persons']) for r in cells]
    eam = [float(r['eam']) for r in cells]
    blocks = sorted({r['block_id'] for r in cells})
    D = [[1.0 if r['block_id'] == b else 0.0 for b in blocks] for r in cells]     # city-block fixed effects
    nfam = int(sum(w))
    xbar = xbar_all = T.B357_ALL['total']
    # (a) size only: w = FE + b ln x + g ln(persons)
    X = [d + [lx, math.log(p)] for d, lx, p in zip(D, lnx, per)]
    beta, se, _ = wls(y, X, w)
    b1, g1 = beta[-2], beta[-1]
    diag.append(('1917-19', 'model A: share = cityFE + b*ln(total) + g*ln(persons)',
                 'b=%.4f (se %.4f)  g=%.4f (se %.4f)  cells=%d families=%d' % (b1, se[-2], g1, se[-1], len(cells), nfam)))
    # (b) persons and equivalent adult males, linear in counts: w = FE + b ln x + c1*persons + c2*EAM
    X = [d + [lx, p, e] for d, lx, p, e in zip(D, lnx, per, eam)]
    beta, se, _ = wls(y, X, w)
    b2, c1, c2 = beta[-3], beta[-2], beta[-1]
    diag.append(('1917-19', 'model B: share = cityFE + b*ln(total) + c1*persons + c2*EAM',
                 'b=%.4f (se %.4f)  c1=%.4f (se %.4f)  c2=%.4f (se %.4f)' % (b2, se[-3], c1, se[-2], c2, se[-1])))
    src = T.B357_URL + ' Table 3 (pp. 6-68), Table 2 (p. 5), food scale p. 70'
    fl = PT + ';grouped_city_x_income_cells;reference_childless_couple_is_out_of_sample_extrapolation;cost_evaluated_at_all_family_mean_expenditure'
    # (c) linear in persons: w = FE + b ln x + c*persons  -> main spec for the all-ages rows
    X = [d + [lx, p] for d, lx, p in zip(D, lnx, per)]
    beta, se, _ = wls(y, X, w)
    b3, c3 = beta[-2], beta[-1]
    diag.append(('1917-19', 'model C: share = cityFE + b*ln(total) + c*persons',
                 'b=%.4f (se %.4f)  c=%.4f (se %.4f)' % (b3, se[-2], c3, se[-1])))
    shm, Rm = engel_share(c3, b3)
    diag.append(('1917-19', 'in-sample marginal cost of one more person at the sample mean (no extrapolation), model C',
                 'equivalence ratio %.3f; = %.1f%% of mean family expenditure = $%.2f nominal' % (Rm, 100 * (Rm - 1), (Rm - 1) * xbar_all)))
    # by number of children, all ages: model C (linear) main; model A (log size) as labelled alternative
    for k, lab in ((1, '1'), (2, '2'), (3, '3'), (4, '4+')):
        sh, R = engel_share(c3 * k, b3)
        shA, RA = engel_share(g1 * math.log((2 + k) / 2.0), b1)
        add(S, 1918, 'all', lab, sh * xbar / k, sh / k, 'engel', cov, nfam, [1918], fl + (';4plus_evaluated_at_exactly_4' if k == 4 else ''),
            src, cost_all_children_nominal=round(sh * xbar, 2), equivalence_ratio_vs_childless_couple=round(R, 3),
            alt_cost_nominal_log_family_size_spec=round(shA * xbar / k, 2))
    # by age band (model B): one child of the band added to a household; EAM weights from the bulletin's scale
    s = T.B357_FOOD_SCALE
    band_eam = {'0-5': (4 * s['child_0_3'] + 2 * s['child_4_6']) / 6,
                '6-11': (s['child_4_6'] + 4 * s['child_7_10'] + s['child_11_14']) / 6,
                '12-17': (3 * s['child_11_14'] + 3 * (s['adult_male_15plus'] + s['adult_female']) / 2) / 6}
    for band, e in band_eam.items():
        for k, lab in ((1, '1'), (2, '2'), (3, '3'), (4, '4+')):
            dw = k * (c1 + c2 * e)
            sh, R = engel_share(dw, b2)
            add(S, 1918, band, lab, sh * xbar / k, sh / k, 'engel', cov, nfam, [1918],
                fl + ';age_effect_identified_only_through_BLS_adult_male_equivalent_food_scale' + (';4plus_evaluated_at_exactly_4' if k == 4 else ''),
                src, cost_all_children_nominal=round(sh * xbar, 2), equivalence_ratio_vs_childless_couple=round(R, 3))
    # per capita (national 'all incomes' row): shared goods per capita, food by the bulletin's food scale
    A = T.B357_ALL
    shared = (A['rent'] + A['fuel_light'] + A['furniture'] + A['misc']) / A['persons']
    cloth = A['clothing'] / A['persons']
    food_per_eam = A['food'] / A['eam']
    for band, e in band_eam.items():
        c = shared + cloth + food_per_eam * e
        add(S, 1918, band, 'all', c, c / A['total'], 'per_capita', cov + ' Mean family size 4.9 persons.', A['n_families'], [1918],
            PT + ';clothing_split_per_capita_not_child_specific;food_by_BLS_1918_consumption_scale;rent_fuel_means_exclude_301_families',
            T.B357_URL + ' Table 2 (p. 5) all-incomes row; food scale p. 70',
            component_shared_per_capita=round(shared, 2), component_food=round(food_per_eam * e, 2), component_clothing=round(cloth, 2))


# ============================================================================= 1935-36
def do_1935():
    S = 'Study of Consumer Purchases 1935-36 (published tables, BLS Bull. 648 vol. II, Chicago only; not ICPSR 8908 microdata)'
    cov = ('Chicago only: white, native-born, NONRELIEF husband-wife families, income $500-$4,999; family types I '
           '(couple), II (1 child <16), III (2 children <16), VI (3-4 children <16). Relief families, broken '
           'families, foreign-born and nonwhite families excluded. One city; cells weighted by Chicago eligible-family counts, not national.')
    cells = [r for r in csv.DictReader(open(os.path.join(INTER, 'task5_bls648_chicago_cells.csv')))
             if r['family_type'] in ('I', 'II', 'III', 'VI')]
    y = [float(r['food_purchased']) / float(r['total_expenditure']) for r in cells]
    lnx = [math.log(float(r['total_expenditure'])) for r in cells]
    wt = [float(r['n_eligible_population']) for r in cells]
    X = [[1.0, lx, r['family_type'] == 'II', r['family_type'] == 'III', r['family_type'] == 'VI'] for r, lx in zip(cells, lnx)]
    beta, se, _ = wls(y, X, wt)
    b = beta[1]
    nrep = {t: sum(int(r['n_reporting']) for r in cells if r['family_type'] == t) for t in ('I', 'II', 'III', 'VI')}
    cellrng = (min(int(r['n_reporting']) for r in cells), max(int(r['n_reporting']) for r in cells))
    diag.append(('1935-36', 'share = a + b*ln(total) + d_II + d_III + d_VI (type x income cell means, Chicago; weights = eligible-family population counts, Table 1A)',
                 'b=%.4f (se %.4f) d_II=%.4f (%.4f) d_III=%.4f (%.4f) d_VI=%.4f (%.4f) cells=%d; families reporting by type %s; per-cell n range %d-%d' %
                 (b, se[1], beta[2], se[2], beta[3], se[3], beta[4], se[4], len(cells), nrep, cellrng[0], cellrng[1])))
    src = 'https://fraser.stlouisfed.org/files/docs/publications/bls/bls_0648_1940pt2.pdf Tables 1, 2 and 3, Chicago white families'
    for j, (t, k, lab) in enumerate((('II', 1, '1'), ('III', 2, '2'), ('VI', 3.5, '3-4'))):
        sh, R = engel_share(beta[2 + j], b)
        sub = [r for r in cells if r['family_type'] == t]
        xbar = sum(float(r['total_expenditure']) * float(r['n_eligible_population']) for r in sub) / sum(float(r['n_eligible_population']) for r in sub)
        add(S, 1936, 'all (<16)', lab, sh * xbar / k, sh / k, 'engel', cov + ' Cost evaluated at the population-weighted mean '
            'expenditure of this family type in the $500-$4,999 range ($%.0f).' % xbar, nrep[t] + nrep['I'], [1935, 1936],
            PT + ';single_city;every_type_x_income_cell_under_100_obs(%d-%d);n_unweighted_is_families_reporting_in_this_type_plus_reference_type' % cellrng
            + (';per_child_divisor_3.5_assumed_midpoint_of_3_to_4' if t == 'VI' else ''),
            src, cost_all_children_nominal=round(sh * xbar, 2), equivalence_ratio_vs_childless_couple=round(R, 3))
    # per capita, pure: 1934-36 wage-earner survey (a different BLS survey) all-family means
    H = T.HSUS_1934_WAGE
    c = (H['total'] - H['tobacco']) / H['family_size']
    add('BLS Money Disbursements of Wage Earners and Clerical Workers 1934-36 (HSUS series G 515-533; NOT the 1935-36 Study of Consumer Purchases)',
        1935, 'all', 'all', c, c / H['total'], 'per_capita',
        'Employed white-collar/wage-earner families of 2+ in cities of 50,000+, 1934-36, no relief; mean family size 3.6 '
        '(children per family not published in this table).', H['n_sample'], [1934, 1935, 1936],
        PT + ';pure_per_capita_all_categories_except_tobacco;no_child_specific_food_or_clothing;different_survey_than_SCP_1935_36',
        T.HSUS_URL + ' series G 515-533 (p. 320)')


# ============================================================================= 1950
def do_1950():
    S = 'BLS Survey of Consumer Expenditures 1950 (published: BLS equivalence scale in Bull. 1570-2 Table 2; no microdata, Wharton volumes not fetched)'
    cov = ('Urban families, 1950. BLS scale = income needed for equal food share of after-tax income (Engel); '
           'age of oldest child 6-15 only; husband-wife families. Dollars = share x mean current-consumption '
           'expenditure of ALL urban families of 2+ ($4,119, HSUS G 626).')
    base = T.BLS_SCALE_1950[(0, 'none')]
    xbar = T.HSUS_1950_ALL['total']
    for (k, band), v in T.BLS_SCALE_1950.items():
        if k == 0:
            continue
        sh = 1 - base / v
        kk = 4 if k == '4+' else k
        add(S, 1950, '6-15 (oldest child)', str(k), sh * xbar / kk, sh / kk, 'engel', cov, '', [1950],
            PT + ';BLS_published_scale_not_recomputed;scale_is_income_based_not_expenditure_based;cost_evaluated_at_all_urban_family_mean_expenditure'
            + (';4plus_divided_by_4' if k == '4+' else ''),
            T.B1570_URL + ' Table 2 p. 8 (1950 column); ' + T.HSUS_URL + ' series G 626',
            cost_all_children_nominal=round(sh * xbar, 2), equivalence_ratio_vs_childless_couple=round(v / base, 3))
    H = T.HSUS_1950_WAGE
    c = (H['total'] - H['alcohol'] - H['tobacco']) / H['family_size']
    add('BLS Survey of Consumer Expenditures 1950 (HSUS series G 495-514, wage- and clerical-worker families)', 1950, 'all', 'all',
        c, c / H['total'], 'per_capita',
        'City wage- and clerical-worker families of 2+ persons, 1950; mean family size 3.4 (children per family not published in this table).',
        H['n_sample'], [1950], PT + ';pure_per_capita_all_categories_except_alcohol_tobacco;no_child_specific_food_or_clothing',
        T.HSUS_URL + ' series G 495-514 (p. 320)')


# ============================================================================= 1960-61
def do_1960():
    S = 'BLS Survey of Consumer Expenditures 1960-61 (published: BLS revised equivalence scale, Bull. 1570-2; not ICPSR 9035 microdata)'
    xbar = T.HSUS_1960_ALL['total']
    cov0 = ('Urban husband-wife families with own children only, 1960-61. BLS scale = income needed for equal food '
            'share of after-tax income (Engel, elasticity 0.5), graphically smoothed by BLS. Dollars = share x mean '
            'current-consumption expenditure of ALL urban families of 2+ ($5,954, HSUS G 605). ')
    for (k, band), (young, mid) in T.BLS_SCALE_1960.items():
        if k == 0:
            continue
        # pair each child-age class with the head-age class where it is typical and where BLS prints a value
        col, head = ((young, 'head under 35') if band == 'under6' else (mid, 'head 35-54'))
        base = T.BLS_SCALE_1960[(0, 'none')][0 if band == 'under6' else 1]
        if col is None:
            col, head = ((mid, 'head 35-54') if band == 'under6' else (young, 'head under 35'))
            base = T.BLS_SCALE_1960[(0, 'none')][1 if band == 'under6' else 0]
        sh = 1 - base / col
        kk = 4 if k == '4+' else k
        lab = {'under6': '0-5 (oldest child)', '6-15': '6-15 (oldest child)', '16-17': '16-17 (oldest child)'}[band]
        add(S, 1961, lab, str(k), sh * xbar / kk, sh / kk, 'engel', cov0 + 'Scale column used: ' + head + '.', '', [1960, 1961],
            PT + ';BLS_published_scale_not_recomputed;BLS_graphically_smoothed;scale_is_income_based_not_expenditure_based;cost_evaluated_at_all_urban_family_mean_expenditure'
            + (';4plus_divided_by_4' if k == '4+' else ''),
            T.B1570_URL + ' Table 1 p. 4; ' + T.HSUS_URL + ' series G 605',
            cost_all_children_nominal=round(sh * xbar, 2), equivalence_ratio_vs_childless_couple=round(col / base, 3))
    # USDA per-capita estimates (Pennock 1970), urban, by region; component sums
    S2 = 'BLS/USDA Survey of Consumer Expenditures 1960-61 (published USDA estimates, Pennock 1970 Table 1C; not microdata)'
    bands = {'0-5': range(0, 6), '6-11': range(6, 12), '12-17': range(12, 18)}
    reg_band = {}
    for reg, blocks in T.PENNOCK_1C.items():
        by_age = {}
        for ages, printed, comp in blocks:
            for a in ages:
                by_age[a] = (printed, sum(comp), comp)
        assert sorted(by_age) == list(range(18)), reg
        tot = T.PENNOCK_1C_TOTALS[reg]
        colsum = [sum(by_age[a][2][j] for a in range(18)) for j in range(7)]
        ok_cols = all(abs(colsum[j] - tot[j + 1]) <= 2 for j in range(7))
        maxrow = max(abs(by_age[a][0] - by_age[a][1]) for a in range(18))
        diag.append(('1960-61 Pennock ' + reg, 'transcription checks',
                     'component column sums match printed 18-yr totals: %s; sum printed rows=%d vs printed total=%d; max |printed row - component sum|=%d'
                     % (ok_cols, sum(by_age[a][0] for a in range(18)), tot[0], maxrow)))
        assert ok_cols, (reg, colsum, tot)
        for band, ages in bands.items():
            c = sum(by_age[a][1] for a in ages) / 6.0
            comp = [sum(by_age[a][2][j] for a in ages) / 6.0 for j in range(7)]
            reg_band[(reg, band)] = (c, comp)
            inc = T.PENNOCK_T5_URBAN[reg][1]
            add(S2, 1961, band, 'all (1-5)', c, None, 'per_capita',
                'Urban %s region; husband-wife families with 1-5 children and no others, at the spending level of the USDA '
                'LOW-COST food plan; 1961 prices. USDA method: food from food plans, clothing from individual records, medical by '
                'survey shares, housing/transportation/other per capita. Share of expenditure not published (cost = %.1f%% of this '
                "region's mean disposable family income $%d for this band)." % (reg, 100 * c / inc, inc), '', [1961],
                PT + ';USDA_published_estimate_not_recomputed;low_cost_food_plan_level;regional'
                + (';north_central_age6_printed_total_915_but_components_sum_941_component_sum_used' if reg == 'North Central' and band == '6-11' else ''),
                T.PENNOCK_URL + ' Table 1C (pp. 16-17), Table 5', component_food=round(comp[0], 2), component_clothing=round(comp[1], 2),
                component_shared_per_capita=round(comp[2] + comp[5] + comp[6], 2))
    for band in bands:
        c = sum(reg_band[(r, band)][0] for r in T.PENNOCK_1C) / 4.0
        comp = [sum(reg_band[(r, band)][1][j] for r in T.PENNOCK_1C) / 4.0 for j in range(7)]
        add(S2, 1961, band, 'all (1-5)', c, c / xbar, 'per_capita',
            'UNWEIGHTED mean of the four urban regional estimates (no regional population weights fetched). Low-cost food plan level; '
            'husband-wife families with 1-5 children; 1961 prices. Share denominator = mean current-consumption expenditure of all urban '
            'families of 2+ ($5,954, HSUS G 605), a different population.', '', [1961],
            PT + ';USDA_published_estimate_not_recomputed;low_cost_food_plan_level;unweighted_mean_of_4_regions;share_denominator_from_different_table',
            T.PENNOCK_URL + ' Table 1C; ' + T.HSUS_URL + ' series G 605', component_food=round(comp[0], 2),
            component_clothing=round(comp[1], 2), component_shared_per_capita=round(comp[2] + comp[5] + comp[6], 2))


# ============================================================================= 1972-73
def do_1972():
    S = 'BLS Consumer Expenditure Survey 1972-73 (published tables, Bull. 1992; not ICPSR 9034 microdata)'
    for name, tab, cols in (('Table 10', T.T10, T.T10_COLS), ('Table 2', T.T2, T.T2_COLS)):
        for j, c in enumerate(cols):
            s = sum(tab[i][j] for i in T.SUM_ITEMS)
            assert abs(s - tab['total'][j]) <= 0.06, (name, c, s, tab['total'][j])
    diag.append(('1972-73', 'transcription check', 'all 9 columns of Table 10 and 7 columns of Table 2: 13 component rows add to printed total within $0.06'))
    assert abs(sum(T.T1['universe_000']) - 67447) == 0
    # pooled grouped regression over three partitions of the same population
    y, X, w = [], [], []
    for tab, skip in ((T.T1, []), (T.T2, [0]), (T.T10, [0, 1])):
        for j in range(len(tab['total'])):
            if j in skip:
                continue
            y.append(tab['food'][j] / tab['total'][j])
            X.append([1.0, math.log(tab['total'][j]), math.log(tab['family_size'][j])])
            w.append(tab['universe_000'][j])
    beta, se, _ = wls(y, X, w)
    b, g = beta[1], beta[2]
    diag.append(('1972-73', 'share = a + b*ln(total) + g*ln(family size); pooled cells of Tables 1 (12 income classes), 2 (6 sizes), 10 (7 types), weights = universe counts',
                 'b=%.4f (se %.4f) g=%.4f (se %.4f) cells=%d' % (b, se[1], g, se[2], len(y))))
    src = T.B1992_URL + ' Tables 1, 2, 10'
    covA = ('All US urban+rural consumer units 1972-73 (integrated diary+interview). Husband-wife families classified by age of OLDEST '
            'child; reference = husband-wife only (mean head age 54, so the reference is older than the parents). ')
    ref = T.T10_COLS.index('hw_only')
    a_ref = T.T10['food'][ref] / T.T10['total'][ref] - b * math.log(T.T10['total'][ref])
    for col, band in (('hw_oldest_under6', '0-5 (oldest child)'), ('hw_oldest_6_17', '6-17 (oldest child)')):
        j = T.T10_COLS.index(col)
        a_t = T.T10['food'][j] / T.T10['total'][j] - b * math.log(T.T10['total'][j])
        sh, R = engel_share(a_t - a_ref, b)
        k = T.T10['children_u18'][j]
        x = T.T10['total'][j]
        add(S, 1973, band, 'all (mean %.1f)' % k, sh * x / k, sh / k, 'engel',
            covA + 'Mean %.1f children under 18, family size %.1f, head age %d.' % (k, T.T10['family_size'][j], T.T10['age_head'][j]),
            '', [1972, 1973], PT + ';engel_slope_from_pooled_published_cells;reference_couples_older_than_parents_biases_estimate_DOWN;universe_%d_thousand_units' % T.T10['universe_000'][j]
            + (';near_zero_result_is_an_artifact_of_the_reference_group_do_not_use_as_level' if col == 'hw_oldest_under6' else ''),
            src, cost_all_children_nominal=round(sh * x, 2), equivalence_ratio_vs_childless_couple=round(R, 3))
    covB = ('All US urban+rural consumer units 1972-73. Family-SIZE effect from the pooled regression; a family of 2+k persons is '
            'treated as a couple with k children (published size classes also contain other adults). ')
    for k, lab, col in ((1, '1', '3'), (2, '2', '4'), (3, '3', '5'), (4, '4+', '6plus')):
        sh, R = engel_share(g * math.log((2 + k) / 2.0), b)
        j = T.T2_COLS.index(col)
        x = T.T2['total'][j]
        add(S, 1973, 'all', lab, sh * x / k, sh / k, 'engel',
            covB + 'Evaluated at mean expenditure of %s-person units ($%.2f; mean %.1f children under 18).' % (col, x, T.T2['children_u18'][j]),
            '', [1972, 1973], PT + ';engel_slope_from_pooled_published_cells;family_size_used_as_proxy_for_number_of_children'
            + (';4plus_evaluated_at_exactly_4_with_6plus_class_expenditure' if k == 4 else ''),
            src, cost_all_children_nominal=round(sh * x, 2), equivalence_ratio_vs_childless_couple=round(R, 3))

    # per capita
    def percap(tab, j):
        n = tab['family_size'][j]
        kids = tab['children_u18'][j]
        shared = (tab['housing'][j] + tab['transport'][j] + tab['personal_care'][j] + tab['recreation'][j]
                  + tab['reading'][j] + tab['misc'][j] + tab['health'][j] + tab['dry_cleaning'][j]) / n
        food = tab['food'][j] / n
        cloth = (tab['clothing'][j] - tab['clothing_children_under2'][j]) / n + tab['clothing_children_under2'][j] / kids
        educ = tab['education'][j] / kids
        return shared + food + cloth + educ, shared, food, cloth, educ
    fl = (PT + ';food_split_per_capita_not_child_specific;clothing_age2plus_split_per_capita;infant_clothing_and_education_assigned_to_children;'
          'health_per_capita;alcohol_tobacco_insurance_gifts_excluded')
    for col, band in (('hw_oldest_under6', '0-5 (oldest child)'), ('hw_oldest_6_17', '6-17 (oldest child)')):
        j = T.T10_COLS.index(col)
        c, sh_, fo, cl, ed = percap(T.T10, j)
        add(S, 1973, band, 'all (mean %.1f)' % T.T10['children_u18'][j], c, c / T.T10['total'][j], 'per_capita',
            'All US husband-wife families by age of oldest child, 1972-73; mean family size %.1f, %.1f children under 18.'
            % (T.T10['family_size'][j], T.T10['children_u18'][j]), '', [1972, 1973], fl + ';universe_%d_thousand_units' % T.T10['universe_000'][j],
            T.B1992_URL + ' Table 10 (pp. 90-95)', component_shared_per_capita=round(sh_, 2), component_food=round(fo, 2),
            component_clothing=round(cl, 2), component_education=round(ed, 2))
    for lab, col in (('2 (mean 1.7)', '4'), ('3 (mean 2.5)', '5'), ('4+ (mean 4.2)', '6plus')):
        j = T.T2_COLS.index(col)
        c, sh_, fo, cl, ed = percap(T.T2, j)
        add(S, 1973, 'all', lab, c, c / T.T2['total'][j], 'per_capita',
            'All US consumer units of %s persons, 1972-73 (ALL unit types of that size, not only couples with children); mean %.1f children under 18.'
            % (col, T.T2['children_u18'][j]), '', [1972, 1973], fl + ';family_size_class_used_as_proxy_for_number_of_children',
            T.B1992_URL + ' Table 2 (pp. 36-41)', component_shared_per_capita=round(sh_, 2), component_food=round(fo, 2),
            component_clothing=round(cl, 2), component_education=round(ed, 2))


do_1917(); do_1935(); do_1950(); do_1960(); do_1972()

lead = ['survey', 'year', 'child_age_band', 'n_children', 'cost_nominal', 'cost_2025usd',
        'cost_as_share_of_mean_family_expenditure', 'method', 'coverage_note', 'n_unweighted', 'cpi_u', 'flag', 'source']
extra = ['deflator_note', 'cost_all_children_nominal', 'equivalence_ratio_vs_childless_couple', 'component_shared_per_capita',
         'component_food', 'component_clothing', 'component_education', 'alt_cost_nominal_log_family_size_spec']
with open(os.path.join(OUT, 'child_cost_by_era.csv'), 'w', newline='') as f:
    wr = csv.DictWriter(f, fieldnames=lead + extra, restval='')
    wr.writeheader(); wr.writerows(rows)
with open(os.path.join(INTER, 'task5_regression_diagnostics.csv'), 'w', newline='') as f:
    wr = csv.writer(f); wr.writerow(['survey', 'item', 'result']); wr.writerows(diag)
for d in diag:
    print(' | '.join(d))
print(len(rows), 'rows written')
for r in rows:
    print(r['year'], r['method'], '|', r['child_age_band'], '|', r['n_children'], '|', r['cost_nominal'], r['cost_2025usd'],
          r['cost_as_share_of_mean_family_expenditure'])
