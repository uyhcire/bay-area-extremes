"""Katz-Murphy regression: college premium on a time trend and relative supply of college labour.

  python3 analysis/katz_murphy.py     # -> analysis/output/{relative_supply_longrun,katz_murphy_fit}.csv

  premium_t = a + g*t - (1/sigma) * ln(C_t / H_t) + e_t

Premium: adjusted median premium, BA+ vs exactly high school (college_premium_longrun.csv).
Relative supply, wage & salary workers aged 18-64 in the outgoing rotation groups, weighted by
earnings weight x usual weekly hours:
  C (college equivalents)     = BA + advanced + half of some-college
  H (high-school equivalents) = high school + less than high school + half of some-college
NBER May CPS 1973-78 (one month a year), NBER MORG 1979-2024, Census basic monthly ORG extract 2025+ (2015-24 from both as a cross-check).
"""
import glob, os, sys
import numpy as np, pandas as pd, statsmodels.api as sm

MORG, OUT = "data/raw/nber_morg", "analysis/output"


def shares(edu, w, year, source):
    s = pd.Series(w).groupby(np.asarray(edu)).sum()
    C, H = s[3] + s[4] + 0.5 * s[2], s[1] + s[0] + 0.5 * s[2]
    return {"year": year, "source": source, "ln_rel_supply": np.log(C / H), "college_equiv_share": C / (C + H),
            "ba_share": (s[3] + s[4]) / s.sum()}


def morg(year):
    it = pd.read_stata(f"{MORG}/morg{year % 100:02d}.dta", iterator=True, convert_categoricals=False)
    have = it.variable_labels()
    d = it.read(columns=[c for c in ("age", "gradeat", "gradecp", "grade92", "class", "class94", "uhourse", "hourslw", "earnwt") if c in have])
    cls = d["class94"].between(1, 5) if "class94" in d else d["class"].between(1, 4)
    hours = d.uhourse.where(d.uhourse > 0, d.hourslw)
    d = d[d.age.between(18, 64) & cls & (d.earnwt > 0) & (hours > 0)]
    if "grade92" in d:
        e = d.grade92; edu = np.select([e <= 38, e == 39, e <= 42, e == 43], [0, 1, 2, 3], 4)
    else:
        yrs = d.gradeat - (d.gradecp == 2); edu = np.select([yrs < 12, yrs == 12, yrs < 16, yrs < 18], [0, 1, 2, 3], 4)
    return shares(edu, (d.earnwt * hours[d.index]).values, year, "nber_morg")


def may(year):
    """NBER May CPS extract: wage & salary workers with usual hours (1973-78; 1979 as a cross-check)."""
    d = pd.read_stata(f"data/raw/nber_may/cpsmay{year % 100:02d}.dta", convert_categoricals=False,
                      columns=["x67", "x72", "x73", "x108", "x185", "x80"])
    d = d[d.x67.between(18, 64) & (d.x108 == 1) & (d.x185 > 0) & (d.x80 > 0)]
    yrs = d.x72 - 1 - (d.x73 == 2)
    return shares(np.select([yrs < 12, yrs == 12, yrs < 16, yrs < 18], [0, 1, 2, 3], 4), (d.x80 * d.x185).values, year, "nber_may")


def census():
    d = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob("data/raw/cps_org/cps_org_*.parquet"))], ignore_index=True)
    hours = d.pehrusl1.where(d.pehrusl1 > 0, d.pehract1)
    d = d[d.prtage.between(18, 64) & d.pemlr.isin([1, 2]) & d.peio1cow.between(1, 5) & (d.pworwgt > 0) & (hours > 0)]
    e = d.peeduca; d = d.assign(edu=np.select([e <= 38, e == 39, e <= 42, e == 43], [0, 1, 2, 3], 4), wh=d.pworwgt * hours[d.index])
    return [shares(g.edu, g.wh.values, int(y), "census_basic") for y, g in d.groupby("hryear4")]


def fit(d, cols, label):
    m = sm.OLS(d.premium, sm.add_constant(d[cols])).fit(cov_type="HAC", cov_kwds={"maxlags": 2})
    row = {"spec": label, "n": len(d), "r2": round(m.rsquared, 3)}
    for c in cols:
        row[c] = f"{m.params[c]:.3f} ({m.bse[c]:.3f})"
    if "ln_rel_supply" in cols:
        row["sigma"] = round(-1 / m.params["ln_rel_supply"], 2)
    return m, row


if __name__ == "__main__":
    s = pd.DataFrame([may(y) for y in range(1973, 1980)] + [morg(y) for y in range(1979, 2025)] + census())
    s.to_csv(f"{OUT}/relative_supply_longrun.csv", index=False)
    print(s[s.year.isin([1979, 2015, 2024])].round(4).to_string(index=False))
    pick = lambda f: pd.concat([f[(f.source == "nber_may") & (f.year < 1979)], f[f.source == "nber_morg"],
                                f[(f.source == "census_basic") & (f.year > 2024)]]).set_index("year")
    s = pick(s); p = pick(pd.read_csv(f"{OUT}/college_premium_longrun.csv"))
    d = pd.DataFrame({"premium": p.adj, "ln_rel_supply": s.ln_rel_supply})
    d["t"] = d.index.values - 1973
    d["t_post92"] = np.clip(d.index.values - 1992, 0, None)
    d["t_post16"] = np.clip(d.index.values - 2016, 0, None)
    rows = []
    for cols, lab, sub in ((["t", "ln_rel_supply"], "1973-2026 linear trend", d),
                           (["t", "t_post92", "ln_rel_supply"], "1973-2026 trend break 1992", d),
                           (["t", "t_post92", "t_post16", "ln_rel_supply"], "1973-2026 breaks 1992, 2016", d),
                           (["t", "ln_rel_supply"], "1973-2016 linear trend", d.loc[:2016]),
                           (["t", "t_post92", "ln_rel_supply"], "1973-2016 trend break 1992", d.loc[:2016]),
                           (["t", "ln_rel_supply"], "1979-2026 linear trend (annual files only)", d.loc[1979:]),
                           (["t", "t_post92", "ln_rel_supply"], "1979-2026 trend break 1992 (annual files only)", d.loc[1979:])):
        m, row = fit(sub, cols, lab); rows.append(row)
        if lab.startswith("1973-2016"):
            d["fit_" + ("break" if "t_post92" in cols else "linear")] = m.predict(sm.add_constant(d[cols]))
    pd.set_option("display.width", 250); print(pd.DataFrame(rows).fillna("").to_string(index=False))
    # Implied relative demand at imposed elasticities: ln D = sigma * premium + ln(C/H)
    for sig in (1.4, 2.5):
        d[f"ln_demand_s{sig}"] = sig * d.premium + d.ln_rel_supply
    d.to_csv(f"{OUT}/katz_murphy_fit.csv")
    per = [(1973, 1979), (1979, 1992), (1992, 2005), (2005, 2016), (2016, 2026)]
    g = lambda c, a, b: 100 * (d[c][b] - d[c][a]) / (b - a)
    print(pd.DataFrame([{"period": f"{a}-{b}", "premium": g("premium", a, b), "supply": g("ln_rel_supply", a, b),
                         "demand_s1.4": g("ln_demand_s1.4", a, b), "demand_s2.5": g("ln_demand_s2.5", a, b)} for a, b in per]).round(2).to_string(index=False))
    print(d.loc[[1973, 1979, 1992, 2016, 2022, 2026], ["premium", "ln_rel_supply", "fit_linear", "fit_break"]].round(3).to_string())
