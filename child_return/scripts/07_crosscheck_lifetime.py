#!/usr/bin/env python3
"""Task 1g: compare summed age profiles with published lifetime earnings.

Guvenen, Kaplan, Song & Weidner (2021 WP / AEJ:Applied 2022), Appendix C Tables C.8, C.9, C.13:
  mean annualized lifetime earnings, ages 25-55, CPI-deflated, 2013 dollars, by year the cohort
  turned 25 (parsed from the PDF into benchmark_gksw_lifetime_earnings.csv).
Tamborini, Kim & Sakamoto (2015, Demography 52:1383), Table 4: net 50-year (ages 20-69) median
  lifetime earnings by education, 2009 dollars (transcribed in benchmark_tamborini_table4.csv).
"""
import numpy as np, pandas as pd
O = "child_return/outputs/"
CPI = pd.read_csv(O + "cpi_u.csv").set_index("year").cpi_u_1982_84_100
e = pd.read_csv(O + "earnings_by_cohort_age.csv")
e = e[e.preferred == 1]
g = pd.read_csv(O + "benchmark_gksw_lifetime_earnings.csv")
rows = []
for c in (1930, 1940, 1950, 1960):
    for sex in ("M", "F", "all"):
        x = e[(e.cohort == c) & (e.sex == sex) & (e.educ_group == "all") & e.age.between(25, 55)]
        if x.empty: continue
        bm = g[(g.sex == sex) & g.birth_year.between(c - 2, c + 2)]
        k = 321.9 / CPI[2013] * 1000
        mine = x.mean_wage_2025usd.mean()
        per_earner = (x.mean_wage_2025usd / x.share_with_earnings).mean()
        rows.append(dict(cohort=c, sex=sex, ages_observed_25_55=x.age.nunique(), ages_missing=31 - x.age.nunique(),
            sources_used="+".join(sorted(x.source.unique())),
            this_study_mean_wage_25_55_2025usd=round(mine),
            this_study_wage_plus_selfemp_25_55_2025usd=round((x.mean_wage_2025usd + x.mean_selfemp_2025usd).mean()),
            this_study_wage_per_person_with_earnings_2025usd=round(per_earner),
            gksw_mean_annualized_2025usd=round(bm.mean_annualized_lifetime_earnings_k2013usd_cpi.mean() * k) if len(bm) else "",
            gksw_birth_years_available=f"{bm.birth_year.min()}-{bm.birth_year.max()}" if len(bm) else "none (GKSW start with birth year 1932)",
            gap_unconditional_pct=round(100 * (mine / (bm.mean_annualized_lifetime_earnings_k2013usd_cpi.mean() * k) - 1), 1) if len(bm) else "",
            gap_per_earner_pct=round(100 * (per_earner / (bm.mean_annualized_lifetime_earnings_k2013usd_cpi.mean() * k) - 1), 1) if len(bm) else "",
            note="GKSW: SSA records, wage/salary earners with >=15 years above a minimum-earnings threshold who survive to 55; "
                 "this study: all native-born persons incl. zero earners, survey-reported. Mean taken over observed ages only."))
pd.DataFrame(rows).to_csv(O + "crosscheck_gksw.csv", index=False)
print(pd.DataFrame(rows).drop(columns="note").to_string())

t = pd.read_csv(O + "benchmark_tamborini_table4.csv")
rows = []
for c in (1940, 1950, 1960):
    for sex in ("M", "F"):
        x = e[(e.cohort == c) & (e.sex == sex) & e.educ_group.isin(["lt_hs", "hs", "some_college", "ba_plus"]) & e.age.between(20, 64)].copy()
        x["tot"] = x.mean_wage_2025usd_final_educ + x.mean_selfemp_2025usd_final_educ.fillna(0)
        s = x.groupby("educ_group").agg(total=("tot", "sum"), n_ages=("age", "nunique"))
        for ed in s.index:
            tb = t[(t.sex == sex) & (t.educ_group == ed)].iloc[0]
            rows.append(dict(cohort=c, sex=sex, educ_group=ed, ages_observed_20_64=int(s.n_ages[ed]),
                this_study_sum_mean_earnings_20_64_2025usd=round(s.total[ed]),
                this_study_ratio_to_hs=round(s.total[ed] / s.total["hs"], 3),
                tks_A_median_2009usd=tb.col_A_net_50yr_2009usd, tks_A_ratio_to_hs=round(tb.col_A_net_50yr_2009usd / t[(t.sex == sex) & (t.educ_group == "hs")].col_A_net_50yr_2009usd.iloc[0], 3),
                tks_B_median_2009usd=tb.col_B_net_50yr_2009usd, tks_B_ratio_to_hs=round(tb.col_B_net_50yr_2009usd / t[(t.sex == sex) & (t.educ_group == "hs")].col_B_net_50yr_2009usd.iloc[0], 3),
                tks_B_in_2025usd_cpi_u=round(tb.col_B_net_50yr_2009usd * 321.9 / CPI[2009]),
                note="TKS: medians, regression-adjusted (net), ages 20-69, synthetic over birth cohorts 1932-69 using 1982-2008 "
                     "earnings; A = attached workers, B = includes zero earners. This study: sum over ages 20-64 of cell means "
                     "(final-education basis). Levels are not like-for-like (mean vs median); compare the ratios to hs."))
pd.DataFrame(rows).to_csv(O + "crosscheck_tamborini.csv", index=False)
print(pd.DataFrame(rows).drop(columns="note").to_string())
