#!/usr/bin/env python3
"""Census-microdata side tables from the usa_wages extract (IPUMS USA 1% samples 1940-1980).

1. data/raw/child_return/task4/census_scores.csv - mean income of fathers (men 30-54 with an
   own child in the household) by schooling class, used to score GSS parents (Task 4).
2. child_return/outputs/wage_ratio_and_household_workers_census.csv - female/male hourly wage
   ratio and wages of private-household / child-care workers (Task 6).
"""
import duckdb, numpy as np, pandas as pd
P = "data/raw/child_return/ipums_usa_wages/usa_wages.parquet"
CPI = pd.read_csv("child_return/outputs/cpi_u.csv").set_index("year").cpi_u_1982_84_100
con = duckdb.connect()
d = con.sql(f"""select YEAR, AGE, SEX, EDUCD, OCC1950, CLASSWKR, INCWAGE, INCTOT, FTOTINC, WKSWORK1, WKSWORK2,
                HRSWORK1, HRSWORK2, UHRSWORK, NCHILD, GQ,
                case when YEAR=1950 then SLWT else PERWT end w from '{P}'""").df()
d = d[d.w > 0]

# ---- 1. father income by schooling ----
f = d[(d.SEX == 1) & d.AGE.between(30, 54) & (d.NCHILD >= 1) & (d.YEAR <= 1970)].copy()
e = f.EDUCD
f["educ_cat"] = np.select([(e >= 2) & (e <= 25), e == 26, (e >= 30) & (e <= 50), e == 60, (e >= 65) & (e <= 90), (e >= 100) & (e < 999)],
                          ["elem_lt8", "elem_8", "hs_1to3", "hs_4", "coll_1to3", "coll_4plus"], default="")
f = f[f.educ_cat != ""]
rows = []
for y, g in f.groupby("YEAR"):
    if y == 1940:
        inc = g.INCWAGE.where(g.INCWAGE < 999998); name = "INCWAGE (wage and salary only; 1940 has no other amounts)"
    else:
        inc = g.FTOTINC.where(g.FTOTINC < 9999998); name = "FTOTINC (total family income)"
    g = g.assign(inc=inc)[inc.notna()]
    for k, x in g.groupby("educ_cat"):
        rows.append(dict(census_year=int(y), educ_cat=k, occ2010="", mean_income=np.average(x.inc, weights=x.w),
                         n=len(x), income_concept=name, income_year=int(y) - 1))
pd.DataFrame(rows).round(1).to_csv("data/raw/child_return/task4/census_scores.csv", index=False)
print(pd.DataFrame(rows).pivot(index="educ_cat", columns="census_year", values="mean_income").round(0))

# ---- 2. hourly wages ----
w = d[d.AGE.between(18, 64) & (d.INCWAGE > 0) & (d.INCWAGE < 999998) & (d.CLASSWKR == 2)].copy()
# weeks last year: exact (WKSWORK1) where given, else interval midpoints (WKSWORK2)
mid = {1: 7, 2: 20, 3: 33, 4: 43.5, 5: 48.5, 6: 51}
wk = w.WKSWORK1.where(w.WKSWORK1 > 0)
wk = wk.fillna(w.WKSWORK2.map(mid))
# hours: usual hours (1980), else hours last week exact (1940/50), else interval midpoints (1960/70)
hmid = {1: 7.5, 2: 22, 3: 32, 4: 37, 5: 40, 6: 44.5, 7: 54, 8: 65}
hr = w.UHRSWORK.where(w.UHRSWORK > 0)
hr = hr.fillna(w.HRSWORK1.where(w.HRSWORK1 > 0)).fillna(w.HRSWORK2.map(hmid))
w["hw"] = w.INCWAGE / (wk * hr)
w = w[w.hw.notna() & np.isfinite(w.hw) & (wk > 0) & (hr > 0)]
def wmed(x, wt):
    o = np.argsort(x.to_numpy()); c = np.cumsum(wt.to_numpy()[o]); return x.to_numpy()[o][np.searchsorted(c, c[-1] / 2)]
out = []
for y, g in w.groupby("YEAR"):
    y = int(y); t = y - 1; k = 321.9 / CPI[t]
    m, fz = g[g.SEX == 1], g[g.SEX == 2]
    def add(measure, val, n, unit="nominal $/hour"):
        out.append(dict(period=f"{t} (census {y})", measure=measure, value=round(val, 4), unit=unit,
                        value_2025usd=round(val * k, 2) if unit.startswith("nominal") else "", n_unweighted=n,
                        cpi_u=CPI[t], source=f"IPUMS USA {y} 1% sample; wage/salary workers 18-64 with positive wages; "
                        "hourly = INCWAGE / (weeks worked last year x hours)", flag=""))
    mm, fm = wmed(m.hw, m.w), wmed(fz.hw, fz.w)
    add("median hourly wage, men", mm, len(m)); add("median hourly wage, women", fm, len(fz))
    add("female-to-male ratio of median hourly wage", fm / mm, len(g), "ratio")
    add("female-to-male ratio of mean hourly wage (1st-99th pct trimmed)",
        np.average(fz.hw.clip(*fz.hw.quantile([.01, .99])), weights=fz.w) / np.average(m.hw.clip(*m.hw.quantile([.01, .99])), weights=m.w), len(g), "ratio")
    ph = g[g.OCC1950.isin([700, 710, 720])]   # private household: housekeepers, laundresses, workers n.e.c.
    add("median hourly wage, private household workers (OCC1950 700-720)", wmed(ph.hw, ph.w), len(ph))
    fy = ph[(ph.WKSWORK2 == 6) | (ph.WKSWORK1 >= 50)]
    add("median annual wage, private household workers working 50-52 weeks", wmed(fy.INCWAGE, fy.w), len(fy), "nominal $/year")
o = pd.DataFrame(out)
o.loc[o.n_unweighted < 100, "flag"] = "n_lt_100"
o.loc[o.period.str.contains("1939|1949|1959|1969"), "flag"] += ";hours are for the census reference week, weeks/wages for the prior year"
o.to_csv("child_return/outputs/wage_ratio_and_household_workers_census.csv", index=False)
print(o[["period", "measure", "value", "n_unweighted"]].to_string())
