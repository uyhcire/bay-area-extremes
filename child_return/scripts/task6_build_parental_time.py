#!/usr/bin/env python3
"""Task 6 - parental time before 1965 -> child_return/outputs/parental_time_by_era.csv
                                         child_return/outputs/parental_time_wage_inputs.csv
Every number is transcribed from a document fetched in this session (text layer or page image);
nothing is computed from microdata (AHTUS not available) and nothing is from memory.
Derived cells are simple arithmetic on published regression coefficients and are flagged.
Run: python3 -I child_return/scripts/task6_build_parental_time.py
"""
import csv, os
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'child_return', 'outputs')

RAMEY = 'Ramey (2009) JEH 69(1), https://econweb.ucsd.edu/~vramey/research/Home_Production_published.pdf'
BIANCHI = ('Bianchi, Robinson & Milkie (2006) Changing Rhythms of American Family Life, publisher tables file '
           'https://www.russellsage.org/sites/default/files/bianchi_tables_figures_1.pdf')
HSUS = ('Historical Statistics of the U.S., Colonial Times to 1970, ch. G, series G 372-415 (pp. 304-305), '
        'https://www2.census.gov/library/publications/1975/compendia/hist_stats_colonial-1970/hist_stats_colonial-1970p1-chG.pdf')

# ---- transcriptions -------------------------------------------------------------------------
# Ramey Table 4 col (3): 1920s housewives (Wilson's Oregon farm/town diaries 1926-27; 442 obs in 25 cells),
# dependent variable = weekly hours of home production INCLUDING child care
R4 = dict(constant=44.08, per_child=1.86, youngest_under1=16.90, youngest_1_5=6.94, elem_educ=6.13)
# Ramey p. 22 equation on 1965 AHTUS housewives 18-64: 43.42 + 5.39*(youngest<5) + 3.36*(#children) + 1.47*(<=8 yrs educ)
R65 = dict(constant=43.42, youngest_under5=5.39, per_child=3.36)
# Ramey Table 3: "Care of children and adults", hours/week
R3 = {'1920s farm housewives (USDA 1944; n=559; household 4.3 persons)': 3.9,
      '1920s town housewives (Wilson; n=154; 1.83 children, 2.24 adults)': 7.2,
      '1965 housewives (AHTUS; n=536; 1.87 children, 2.18 adults)': 8.5}
# Ramey Table 5A (married nonemployed women 18-64, total home production) and Table 7 (employed men 18-64)
R5A_MARRIED = {1920: 55.6, 1930: 54.0, 1940: 52.5, 1950: 52.3, 1960: 52.5, 1965: 51.8, 1975: 43.5}
R7_EMPLOYED_MEN = {1920: 3.0, 1930: 5.0, 1940: 6.5, 1950: 8.1, 1960: 9.6, 1965: 10.4, 1975: 11.1}
# Bianchi et al. Table 4.1 (primary child care), Table 5.1 / 5A.1 / 5A.2 (housework), Table 4.4
B_CC = {('mother', 'married', 1965): (10.6, 358), ('mother', 'married', 1975): (8.8, 278),
        ('mother', 'single', 1965): (7.5, 59), ('mother', 'single', 1975): (8.0, 91),
        ('mother', 'all', 1965): (10.2, 417), ('mother', 'all', 1975): (8.6, 369),
        ('father', 'married', 1965): (2.6, 326), ('father', 'married', 1975): (2.7, 239),
        ('father', 'all', 1965): (2.5, None), ('father', 'all', 1975): (2.6, None)}
B_HW = {('mother', 'married', 1965): 34.5, ('mother', 'married', 1975): 25.2, ('mother', 'single', 1965): 16.8,
        ('mother', 'single', 1975): 19.0, ('mother', 'all', 1965): 31.9, ('mother', 'all', 1975): 23.6,
        ('father', 'married', 1965): 4.4, ('father', 'married', 1975): 5.6, ('father', 'all', 1965): 4.4,
        ('father', 'all', 1975): 6.0}
B_44_1975 = {'employed mothers': 6.0, 'nonemployed mothers': 10.7}     # primary child care, n=369 mothers in total

rows = []
def add(period, parent, band, n, prim, hw, source, flag, page, **x):
    r = dict(period=period, parent=parent, child_age_band=band, n_children=n,
             hours_per_week_primary='' if prim is None else prim,
             hours_per_week_child_related_housework='' if hw is None else round(hw, 2),
             source=source, flag=flag, page_or_table=page)
    r.update(x); rows.append(r)

# ---------------- 1920s
for lab, v in list(R3.items())[:2]:
    add('1920s', 'mother', 'all', 'all', v, None, RAMEY,
        'published_tabulation;nonrepresentative_diary_sample;category_is_care_of_children_AND_adults;housewives_only'
        + (';includes_0.7h_care_of_nonhousehold_members' if 'Wilson' in lab else ''), 'Table 3, p. 14: ' + lab,
        n_unweighted=559 if 'farm' in lab else 154)
F20 = ('published_regression_coefficients_Ramey_Table4_col3;INCLUDES_primary_child_care_not_additional_to_it;'
       'housewives_only;Oregon_farm_and_town_white_women_1926-27;grouped_data_442_obs_25_cells;linear_in_number_of_children')
for band, extra in (('0 (youngest under 1)', R4['youngest_under1']), ('1-5 (youngest)', R4['youngest_1_5']), ('6-17 (youngest 6+)', 0.0)):
    for n, lab in ((1, '1'), (2, '2'), (3, '3'), (4, '4+')):
        add('1920s', 'mother', band, lab, None, extra + R4['per_child'] * n, RAMEY, F20 + (';4plus_evaluated_at_4' if n == 4 else ''),
            'Table 4 col. (3), p. 17: 1.86/child + 16.90 (youngest <1) or 6.94 (youngest 1-5); childless constant 44.08',
            total_home_production_hours_per_week=round(R4['constant'] + extra + R4['per_child'] * n, 2), n_unweighted=442)
add('1920s', 'father', 'all', 'all', None, None, RAMEY,
    'no_child_specific_estimate;total_is_all_housework_of_employed_men_18-64_not_fathers;text_says_employed_husbands_2_to_3_hours',
    'Table 7 (1920 row) and pp. 27-28', total_home_production_hours_per_week=R7_EMPLOYED_MEN[1920])

# ---------------- 1930s and 1950s: no child-specific diary tabulation fetched; Ramey's own series holds the 1920s coefficients fixed
for period, yr in (('1930s', 1930), ('1950s', 1950)):
    add(period, 'mother', 'all', 'all', None, None, RAMEY,
        'blank_no_child_specific_tabulation_for_period;total_is_Ramey_regression_based_estimate_married_nonemployed_women_18-64',
        'Table 5A col. (1), %d row' % yr, total_home_production_hours_per_week=R5A_MARRIED[yr])
    for band, extra in (('0 (youngest under 1)', R4['youngest_under1']), ('1-5 (youngest)', R4['youngest_1_5']), ('6-17 (youngest 6+)', 0.0)):
        for n, lab in ((1, '1'), (2, '2'), (3, '3'), (4, '4+')):
            add(period, 'mother', band, lab, None, None, RAMEY,
                'IMPUTED_COLUMN_ONLY:1920s_coefficients_carried_forward_unchanged_(Ramey_assumes_constant_coefficients_1900-1960);not_an_observation_for_this_period',
                'Table 4 col. (3) applied to ' + period,
                imputed_child_related_home_production_1920s_coefficients=round(extra + R4['per_child'] * n, 2))
    add(period, 'father', 'all', 'all', None, None, RAMEY,
        'no_child_specific_estimate;total_is_all_housework_of_employed_men_18-64_not_fathers'
        + (';from_Lundberg_et_al_1931_per_Ramey' if yr == 1930 else ';Ramey_interpolates_between_1930_and_1965'),
        'Table 7 (%d row), p. 29' % yr, total_home_production_hours_per_week=R7_EMPLOYED_MEN[yr])

# ---------------- 1965 and 1975: Bianchi et al. published AHTUS-source tabulations
for (parent, grp, yr), (v, n) in B_CC.items():
    add(str(yr), parent, 'all (<18)', 'all', v, None, BIANCHI,
        'published_tabulation;%s_%ss_with_children_under_18;primary_activity_only' % (grp, parent)
        + (';cell_under_100_obs' if n is not None and n < 100 else '') + (';sample_size_not_printed_for_all-fathers_column' if n is None else ''),
        'Table 4.1 (married, single) / Tables 5A.1-5A.2 (all)', total_home_production_hours_per_week='',
        total_housework_hours_per_week=B_HW.get((parent, grp, yr), ''), n_unweighted='' if n is None else n)
for lab, v in B_44_1975.items():
    add('1975', 'mother', 'all (<18)', 'all', v, None, BIANCHI, 'published_tabulation;' + lab.replace(' ', '_') + ';primary_activity_only',
        'Table 4.4', n_unweighted='')
add('1965', 'mother', 'all', 'all', R3['1965 housewives (AHTUS; n=536; 1.87 children, 2.18 adults)'], None, RAMEY,
    'published_tabulation;category_is_care_of_children_AND_adults;married_nonemployed_women_incl_those_without_children',
    'Table 3, p. 14 (1965 housewives, AHTUS)', n_unweighted=536, total_home_production_hours_per_week=51.8)
F65 = ('published_regression_coefficients_Ramey_p22;INCLUDES_primary_child_care_not_additional_to_it;nonemployed_married_women_18-64_(housewives);'
       '1965_data_distinguish_only_youngest_under_5;R2_0.128')
for band, extra in (('0-4 (youngest under 5)', R65['youngest_under5']), ('5-17 (youngest 5+)', 0.0)):
    for n, lab in ((1, '1'), (2, '2'), (3, '3'), (4, '4+')):
        add('1965', 'mother', band, lab, None, extra + R65['per_child'] * n, RAMEY, F65 + (';4plus_evaluated_at_4' if n == 4 else ''),
            'equation on p. 22: 43.42 + 5.39*(youngest<5) + 3.36*(# children)',
            total_home_production_hours_per_week=round(R65['constant'] + extra + R65['per_child'] * n, 2))
add('1975', 'mother', 'all', 'all', None, None, '', 'blank_no_fetched_tabulation_of_housework_by_presence_or_number_of_children_for_1975', '')
for yr in (1965, 1975):
    add(str(yr), 'father', 'all', 'all', None, None, '', 'blank_no_fetched_tabulation_of_fathers_housework_by_presence_or_number_of_children', '')

lead = ['period', 'parent', 'child_age_band', 'n_children', 'hours_per_week_primary', 'hours_per_week_child_related_housework',
        'source', 'flag', 'page_or_table']
extra = ['n_unweighted', 'total_home_production_hours_per_week', 'total_housework_hours_per_week',
         'imputed_child_related_home_production_1920s_coefficients']
with open(os.path.join(OUT, 'parental_time_by_era.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=lead + extra, restval=''); w.writeheader(); w.writerows(rows)
print(len(rows), 'time rows')

# ---------------- wage inputs (HSUS G 372-415, read from page images at 300 dpi)
M = {1939: 1419, 1955: 4458, 1960: 5662, 1965: 6814, 1970: 9373}     # G 394 white male year-round full-time, median wage/salary income
Fm = {1939: 863, 1955: 2870, 1960: 3410, 1965: 3960, 1970: 5490}     # G 406 white female year-round full-time
PH_YRFT = {1939: 339, 1960: 1133, 1965: 1150, 1970: 2101}            # G 414 female private household workers, year-round full-time
PH_ALL = {1939: 296, 1950: 448, 1955: 502, 1960: 473, 1965: 555, 1970: 527}   # G 392 all female private household workers
W = []
def wadd(period, measure, value, unit, source, flag):
    W.append(dict(period=period, measure=measure, value=value, unit=unit, source=source, flag=flag))
NOT_HOURLY = 'ANNUAL_median_wage_or_salary_income_NOT_hourly;white_workers_only_(source_has_no_all-races_total);transcribed_from_page_image'
for period, yr in (('1930s', 1939), ('1950s', 1955), ('1965', 1965), ('1975', 1970)):
    wadd(period, 'female_to_male_ratio_median_annual_wage_salary_year_round_full_time_white_%d' % yr, round(Fm[yr] / M[yr], 3), 'ratio',
         HSUS + ' G 406 / G 394', NOT_HOURLY + (';1970_is_latest_year_in_source_used_for_1975' if yr == 1970 else '')
         + (';1939_used_for_1930s' if yr == 1939 else ''))
for period, yr in (('1930s', 1939), ('1950s', 1960), ('1965', 1965), ('1975', 1970)):
    wadd(period, 'median_annual_wage_salary_female_private_household_workers_year_round_full_time_%d' % yr, PH_YRFT[yr], 'nominal USD per year',
         HSUS + ' G 414', 'ANNUAL_not_hourly;median;includes_all_private_household_occupations_not_only_child_care;transcribed_from_page_image'
         + (';1955_cell_suppressed_(<100_cases)_so_1960_used_for_1950s;third_digit_3_vs_8_ambiguous_in_scan_(1,133_or_1,183)' if yr == 1960 else '')
         + (';1970_used_for_1975' if yr == 1970 else '') + (';1939_used_for_1930s' if yr == 1939 else ''))
for period, yr in (('1930s', 1939), ('1950s', 1955), ('1965', 1965), ('1975', 1970)):
    wadd(period, 'median_annual_wage_salary_all_female_private_household_workers_incl_part_year_%d' % yr, PH_ALL[yr], 'nominal USD per year',
         HSUS + ' G 392', 'ANNUAL_not_hourly;median;all_workers_including_part-time_and_part-year;transcribed_from_page_image'
         + (';1970_used_for_1975' if yr == 1970 else '') + (';1939_used_for_1930s' if yr == 1939 else ''))
wadd('1920s', 'female_to_male_hourly_wage_ratio', '', 'ratio', '', 'blank_no_open_source_fetched_(Goldin_1990_not_openly_available;HSUS_series_starts_1939)')
wadd('1920s', 'wage_private_household_or_child_care_workers', '', 'nominal USD', '', 'blank_no_open_source_fetched_(HSUS_ch_D_scan_has_no_text_layer;not_transcribed)')
for p in ('1930s', '1950s', '1965', '1975'):
    wadd(p, 'female_to_male_hourly_wage_ratio', '', 'ratio', '', 'blank_only_annual_income_ratios_fetched;hourly_needs_census_or_CPS_microdata')
with open(os.path.join(OUT, 'parental_time_wage_inputs.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['period', 'measure', 'value', 'unit', 'source', 'flag']); w.writeheader(); w.writerows(W)
print(len(W), 'wage rows')
