#!/usr/bin/env python3
"""Tasks 1 and 2: labor income by cohort x age x sex x education, and final attainment.

Inputs (all under data/raw/child_return/, built by scripts 01-03 and cps6279_*):
  ipums_usa_census/usa_census.parquet        1940-2000 1% census samples, ages 15-67
  ipums_usa_selfemp5060/usa_selfemp5060.parquet  INCBUSFM for 1950/1960 (optional)
  ipums_usa_acs_a|b/*.parquet                ACS 2001-2024
  cps_public/cps_asec_1980_2026.parquet      CEPR (1980-2018) + Census (2019-2026) ASEC
  cps_public/cps_asec_1962_1979.parquet      NBER raw files, harmonized (optional)
Outputs (child_return/outputs/):
  earnings_by_cohort_age.csv, attainment_by_cohort.csv, topcodes_by_year.csv,
  native_vs_all_census.csv, cps_vs_census_levels.csv

Conventions (see notes/methods_note.md):
  census + CPS: income year t = survey year - 1; age a = age at survey; birth year b = t - a
  ACS:          t = survey year; a = age at interview; b = t - a; deflator = mean CPI(t-1, t)
  cohort c = b in [c-2, c+2]; cells pool the birth years observed at that age.
"""
import os
from pathlib import Path
import duckdb, numpy as np, pandas as pd

RAW = Path("data/raw/child_return"); OUT = Path("child_return/outputs")
COHORTS = [1920, 1930, 1940, 1950, 1960]
EDUCS = ["lt_hs", "hs", "some_college", "ba_plus"]
CPI = pd.read_csv(OUT / "cpi_u.csv").set_index("year").cpi_u_1982_84_100
BASE = 321.9
con = duckdb.connect()


def educ_usa(educd):
    e = np.full(len(educd), None, dtype=object)
    e[(educd >= 2) & (educd <= 61)] = "lt_hs"          # incl. 12th grade, no diploma (1990+)
    e[(educd >= 62) & (educd <= 64) | (educd == 60)] = "hs"   # 060 = grade 12 (pre-1990 coding)
    e[(educd >= 65) & (educd <= 90)] = "some_college"
    e[(educd >= 100) & (educd < 999)] = "ba_plus"
    return e


def cap_adjust(x, cap, mult=1.5):
    """Replace values at/above a top-code with mult x top-code. Returns (adjusted, flag)."""
    tc = x >= cap
    return np.where(tc, mult * cap, x), tc


TOPCODES = []  # rows: source, survey_year, variable, topcode, treatment, share of persons 16-64 affected


def log_tc(source, year, var, cap, treatment, flag, w):
    TOPCODES.append(dict(source=source, survey_year=int(year), variable=var, topcode=cap, treatment=treatment,
                         n_cases_affected=int(flag.sum()),
                         share_of_persons_affected=float((w * flag).sum() / w.sum()) if w.sum() else np.nan))


def load_usa():
    frames = []
    cen = con.sql(f"""select YEAR, SERIAL, PERNUM, GQ, AGE, SEX, BPL, EDUCD, INCWAGE, INCBUS, INCFARM, INCBUS00,
                      case when YEAR=1950 then SLWT else PERWT end w
                      from '{RAW}/ipums_usa_census/usa_census.parquet'
                      where AGE between 16 and 64 and (YEAR-1-AGE) between 1918 and 1962
                        and ((YEAR-1-AGE) % 10) in (8, 9, 0, 1, 2)""").df()
    f5060 = RAW / "ipums_usa_selfemp5060/usa_selfemp5060.parquet"
    if f5060.exists():
        fm = con.sql(f"select YEAR, SERIAL, PERNUM, INCBUSFM from '{f5060}'").df()
        cen = cen.merge(fm.astype({"YEAR": "int64", "SERIAL": "int64", "PERNUM": "int64"}),
                        on=["YEAR", "SERIAL", "PERNUM"], how="left")
    else:
        cen["INCBUSFM"] = np.nan
    cen["acs"] = False
    frames.append(cen)
    for part in ("usa_acs_a", "usa_acs_b"):
        f = RAW / f"ipums_{part}/{part}.parquet"
        if f.exists():
            d = con.sql(f"""select YEAR, GQ, AGE, SEX, BPL, EDUCD, INCWAGE, INCBUS00, PERWT w
                            from '{f}' where AGE between 16 and 64 and (YEAR-AGE) between 1918 and 1962
                              and (cast(YEAR-AGE as integer) % 10) in (8, 9, 0, 1, 2)""").df()
            d["acs"] = True
            frames.append(d)
    d = pd.concat(frames, ignore_index=True)
    d = d[d.w > 0]
    yr = d.YEAR.astype(int)
    d["svy"] = yr
    d["t"] = np.where(d.acs, yr, yr - 1)
    d["a"] = d.AGE.astype(int)
    d["cpi_p"] = np.where(d.acs, (d.t.map(CPI) + (d.t - 1).map(CPI)) / 2, d.t.map(CPI))
    d["sex"] = np.where(d.SEX == 1, "M", "F")
    d["educ4"] = educ_usa(d.EDUCD.to_numpy())
    d["nat"] = (d.BPL < 100).astype(float)
    d["inst"] = d.GQ == 3
    wage = d.INCWAGE.where(d.INCWAGE < 999998)                  # 999998 = missing -> excluded
    wage = wage.where(d.INCWAGE != 999999, 0.0)                 # 999999 = N/A (not in universe) -> 0
    se = pd.Series(np.nan, index=d.index)
    tcw = pd.Series(False, index=d.index); tcs = pd.Series(False, index=d.index)
    for y in sorted(d.svy.unique()):
        m = (d.svy == y).to_numpy(); w = d.w[m]
        na0 = lambda s: s.where(s < 999998, 0.0)
        if y <= 1980:    # 1.5 x top-code; top-code = maximum recorded value (5001 in 1940 means $5,000+)
            cap = {1940: 5001, 1950: 10000, 1960: 25000, 1970: 50000, 1980: 75000}[y]
            adj, f = cap_adjust(wage[m], cap); wage[m] = adj; tcw[m] = f
            log_tc("census", y, "INCWAGE", cap, "1.5 x top-code", f.fillna(False), w)
            if y in (1950, 1960) and d.INCBUSFM[m].notna().any():
                adj, f = cap_adjust(na0(d.INCBUSFM[m]), cap); se[m] = adj; tcs[m] = f
                log_tc("census", y, "INCBUSFM", cap, "1.5 x top-code", f, w)
            elif y >= 1970:
                b, fb = cap_adjust(na0(d.INCBUS[m]), cap); fm_, ff = cap_adjust(na0(d.INCFARM[m]), cap)
                se[m] = b + fm_; tcs[m] = fb | ff
                log_tc("census", y, "INCBUS", cap, "1.5 x top-code", fb, w)
                log_tc("census", y, "INCFARM", cap, "1.5 x top-code", ff, w)
        elif y == 1990:  # IPUMS codes values above the top-code to state medians; brief asks 1.5 x pre-1996
            adj, f = cap_adjust(wage[m], 140000); wage[m] = adj; tcw[m] = f
            log_tc("census", y, "INCWAGE", 140000, "1.5 x top-code (replaces IPUMS state medians)", f.fillna(False), w)
            b, fb = cap_adjust(na0(d.INCBUS[m]), 90000); fm_, ff = cap_adjust(na0(d.INCFARM[m]), 54000)
            se[m] = b + fm_; tcs[m] = fb | ff
            log_tc("census", y, "INCBUS", 90000, "1.5 x top-code (replaces IPUMS state medians)", fb, w)
            log_tc("census", y, "INCFARM", 54000, "1.5 x top-code (replaces IPUMS state medians)", ff, w)
        else:            # 2000: state means above $175,000 / $126,000; ACS: state means above 99.5th pct
            se[m] = na0(d.INCBUS00[m])
            if y == 2000:
                f = wage[m] >= 175000; tcw[m] = f.fillna(False); fs = se[m] >= 126000; tcs[m] = fs
                log_tc("census", y, "INCWAGE", 175000, "published replacement (state mean) as delivered", f.fillna(False), w)
                log_tc("census", y, "INCBUS00", 126000, "published replacement (state mean) as delivered", fs, w)
            else:
                TOPCODES.append(dict(source="census", survey_year=int(y), variable="INCWAGE/INCBUS00",
                                     topcode=np.nan, treatment="ACS: values above the state 99.5th percentile "
                                     "are delivered as state means; cases not flagged in the file",
                                     n_cases_affected=np.nan, share_of_persons_affected=np.nan))
    d["wage"] = wage; d["se"] = se; d["tcw"] = tcw; d["tcs"] = tcs
    d["source"] = "census"
    return d[["source", "svy", "t", "a", "cpi_p", "sex", "educ4", "nat", "inst", "w", "wage", "se", "tcw", "tcs"]]


def load_cps():
    frames = []
    f = RAW / "cps_public/cps_asec_1962_1979.parquet"
    if f.exists():
        d = pd.read_parquet(f)
        # 1962: income was asked of 6 of 8 rotation groups only -> keep the income sample
        d = d[~((d.year == 1962) & (d.income_sample == 0))].copy()
        # 1966 and 1967 weights sum to 271.6M and 90.3M (unexplained in the codebooks); rescale to the
        # 14+ population interpolated between 1964 (131.8M) and 1968 (140.1M) so pooled cells are not distorted
        for y, target in ((1966, 135.95e6), (1967, 138.0e6)):
            m = d.year == y
            d.loc[m, "wgt"] = d.loc[m, "wgt"] * target / d.loc[m & (d.wgt > 0), "wgt"].sum()
        ey = d.educ_years
        d["educ4"] = np.select([ey < 12, ey == 12, ey <= 15, ey >= 16], EDUCS, default=None)
        d.loc[ey.isna(), "educ4"] = None
        d["native"] = np.nan
        frames.append(d[["year", "age", "sex", "educ4", "native", "incwage", "incse_nonfarm", "incfarm", "wgt"]])
    frames.append(pd.read_parquet(RAW / "cps_public/cps_asec_1980_2026.parquet")[
        ["year", "age", "sex", "educ4", "native", "incwage", "incse_nonfarm", "incfarm", "wgt"]])
    d = pd.concat(frames, ignore_index=True)
    d = d[(d.age >= 16) & (d.age <= 65) & (d.wgt > 0)].reset_index(drop=True)
    d["svy"] = d.year.astype(int); d["t"] = d.svy - 1; d["a"] = d.age.astype(int)
    d["cpi_p"] = d.t.map(CPI)
    d["sex"] = np.where(d.sex == 1, "M", "F")
    d["nat"] = d.native; d["inst"] = False; d["w"] = d.wgt
    wage = d.incwage.copy(); tcw = pd.Series(False, index=d.index); tcs = pd.Series(False, index=d.index)
    nf = d.incse_nonfarm.copy(); fa = d.incfarm.copy()
    for y in sorted(d.svy.unique()):
        m = (d.svy == y).to_numpy(); w = d.w[m]
        if y <= 1988:    # single top-coded fields: top-code = maximum value when it is a mass point
            for name, s in (("incwage", wage), ("incse_nonfarm", nf), ("incfarm", fa)):
                cap = s[m].max()
                if (s[m] == cap).sum() >= 5:
                    adj, fl = cap_adjust(s[m], cap); s[m] = adj
                    (tcw if name == "incwage" else tcs)[m] |= fl
                    log_tc("CPS", y, name, cap, "1.5 x top-code", fl, w)
                else:
                    log_tc("CPS", y, name, cap, "maximum is not a mass point (<5 cases); no adjustment", s[m] > np.inf, w)
        elif y <= 1995:  # each field is the sum of two components, each top-coded at 99,999 (not separable here)
            for name, s in (("incwage", wage), ("incse_nonfarm", nf), ("incfarm", fa)):
                fl = (s[m] >= 99999).fillna(False); s[m] = np.where(fl, s[m] + 0.5 * 99999, s[m])
                (tcw if name == "incwage" else tcs)[m] |= fl
                log_tc("CPS", y, name, 99999, "total >= 99,999: one component assumed top-coded, +0.5 x 99,999", fl, w)
        else:
            TOPCODES.append(dict(source="CPS", survey_year=int(y), variable="incwage/incse_nonfarm/incfarm",
                                 topcode=np.nan, treatment="published replacement values (cell means 1996-2010; "
                                 "rank-proximity swap 2011+) as delivered", n_cases_affected=np.nan,
                                 share_of_persons_affected=np.nan))
    d["wage"] = wage
    d["se"] = nf.fillna(0) + fa.fillna(0)
    d.loc[nf.isna() & fa.isna(), "se"] = np.nan
    d["tcw"] = tcw; d["tcs"] = tcs; d["source"] = "CPS"
    return d[["source", "svy", "t", "a", "cpi_p", "sex", "educ4", "nat", "inst", "w", "wage", "se", "tcw", "tcs"]]


def load_cps_ipums():
    """IPUMS CPS ASEC 1962-2026 (extract `cps` in 01_submit_ipums_extracts.py)."""
    d = con.sql(f"""select YEAR, ASECWT, HFLAG, AGE, SEX, BPL, EDUC, INCWAGE, INCBUS, INCFARM, INCLONGJ, OINCWAGE
                    from '{RAW}/ipums_cps/cps.parquet' where AGE between 16 and 65 and ASECWT > 0""").df()
    d["svy"] = d.YEAR.astype(int); d["t"] = d.svy - 1; d["a"] = d.AGE.astype(int)
    d["cpi_p"] = d.t.map(CPI)
    d["sex"] = np.where(d.SEX == 1, "M", "F")
    d["nat"] = np.where(d.BPL.isna(), np.nan, (d.BPL == 9900).astype(float))   # BPL asked from 1994; 9900 = U.S.
    d["inst"] = False
    d["w"] = np.where(d.svy == 2014, d.ASECWT / 2, d.ASECWT)   # 2014: two subsamples, each weighted to the population
    e = d.EDUC
    d["educ4"] = np.select([(e >= 2) & (e <= 71), (e == 72) | (e == 73), (e >= 80) & (e <= 100), (e >= 110) & (e < 999)],
                           EDUCS, default=None)
    d.loc[e.isna(), "educ4"] = None                           # 1963 has no education item
    niu = lambda s_: s_.where(s_ < 99999990)
    wage, nf, fa = niu(d.INCWAGE), niu(d.INCBUS), niu(d.INCFARM)
    # 1962 and 1963: income was not asked of every rotation group -> drop persons without an income record
    d = d[wage.notna()].copy(); wage, nf, fa = wage[d.index], nf[d.index], fa[d.index]
    d = d.reset_index(drop=True); wage = wage.reset_index(drop=True); nf = nf.reset_index(drop=True); fa = fa.reset_index(drop=True)
    tcw = pd.Series(False, index=d.index); tcs = pd.Series(False, index=d.index)
    for y in sorted(d.svy.unique()):
        m = (d.svy == y).to_numpy(); w = d.w[m]
        if y <= 1987:
            for name, s_ in (("INCWAGE", wage), ("INCBUS", nf), ("INCFARM", fa)):
                cap = s_[m].max()
                if (s_[m] == cap).sum() >= 5:
                    adj, fl = cap_adjust(s_[m], cap); s_[m] = adj
                    (tcw if name == "INCWAGE" else tcs)[m] |= fl
                    log_tc("CPS", y, name, cap, "1.5 x top-code", fl, w)
                else:
                    log_tc("CPS", y, name, cap, "maximum is not a mass point (<5 cases); no adjustment", s_[m] > np.inf, w)
        elif y <= 1995:
            # INCWAGE = longest-job earnings (when that job was wage/salary) + other wage income,
            # each top-coded at 99,999: add 0.5 x 99,999 for each component at its cap
            lj, ow = d.INCLONGJ[m].where(d.INCLONGJ[m] < 99999990, 0), d.OINCWAGE[m].where(d.OINCWAGE[m] < 99999990, 0)
            lj_is_wage = np.isclose(wage[m], lj + ow) & (lj > 0)
            ncap = ((lj >= 99999) & lj_is_wage).astype(int) + (ow >= 99999).astype(int)
            wage[m] = wage[m] + 0.5 * 99999 * ncap; tcw[m] = ncap > 0
            log_tc("CPS", y, "INCWAGE", 99999, "+0.5 x 99,999 per top-coded component (INCLONGJ, OINCWAGE)", ncap > 0, w)
            for name, s_ in (("INCBUS", nf), ("INCFARM", fa)):
                fl = (s_[m] >= 99999).fillna(False); s_[m] = np.where(fl, s_[m] + 0.5 * 99999, s_[m]); tcs[m] |= fl
                log_tc("CPS", y, name, 99999, "total >= 99,999: one component assumed top-coded, +0.5 x 99,999", fl, w)
        else:
            TOPCODES.append(dict(source="CPS", survey_year=int(y), variable="INCWAGE/INCBUS/INCFARM",
                                 topcode=np.nan, treatment="published replacement values (cell means 1996-2010; "
                                 "rank-proximity swap 2011+) as delivered by IPUMS", n_cases_affected=np.nan,
                                 share_of_persons_affected=np.nan))
    d["wage"] = wage
    d["se"] = nf.fillna(0) + fa.fillna(0)
    d.loc[nf.isna() & fa.isna(), "se"] = np.nan
    d["tcw"] = tcw; d["tcs"] = tcs; d["source"] = "CPS"
    return d[["source", "svy", "t", "a", "cpi_p", "sex", "educ4", "nat", "inst", "w", "wage", "se", "tcw", "tcs"]]


def add_cohort(d):
    d = d.copy()
    d["b"] = d.t - d.a
    d["cohort"] = (np.round(d.b / 10) * 10).astype(int)
    d = d[(np.abs(d.b - d.cohort) <= 2) & d.cohort.isin(COHORTS)]
    return d


def cells(d, by):
    """Weighted cell statistics; incomes converted to 2025 dollars person by person."""
    d = d.copy()
    k = BASE / d.cpi_p
    wv = d.w * d.wage.notna(); sv = d.w * d.se.notna()
    sef = d.se.clip(lower=0)
    d = d.assign(
        _w=d.w, _wv=wv, _sv=sv,
        _wage=(d.w * d.wage.fillna(0) * k), _sef=(d.w * sef.fillna(0) * k), _seu=(d.w * d.se.fillna(0) * k),
        _pos=d.w * ((d.wage.fillna(0) > 0) | (d.se.fillna(0) > 0)),
        _t=d.w * d.t, _cpi=d.w * d.cpi_p, _tcw=d.w * d.tcw, _tcs=d.w * d.tcs,
        _natunk=d.w * d.nat.isna(), _inst=d.w * d.inst, _n=1)
    g = d.groupby(by, observed=True)
    s = g[["_w", "_wv", "_sv", "_wage", "_sef", "_seu", "_pos", "_t", "_cpi", "_tcw", "_tcs", "_natunk", "_inst", "_n"]].sum()
    o = pd.DataFrame(index=s.index)
    o["n_unweighted"] = s._n.astype(int)
    o["weight_sum"] = s._w
    o["mean_wage_2025usd"] = s._wage / s._wv
    o["mean_selfemp_2025usd"] = (s._sef / s._sv).where(s._sv > 0)
    o["mean_selfemp_unfloored_2025usd"] = (s._seu / s._sv).where(s._sv > 0)
    o["share_with_earnings"] = s._pos / s._w
    o["year"] = np.round(s._t / s._w).astype(int)
    o["year_min"] = g.t.min(); o["year_max"] = g.t.max(); o["n_birth_years"] = g.b.nunique()
    o["cpi_u_used"] = s._cpi / s._w
    o["deflator_to_2025usd"] = BASE / o.cpi_u_used
    o["mean_wage_nominal"] = o.mean_wage_2025usd / o.deflator_to_2025usd
    o["mean_selfemp_nominal"] = o.mean_selfemp_2025usd / o.deflator_to_2025usd
    o["mean_selfemp_unfloored_nominal"] = o.mean_selfemp_unfloored_2025usd / o.deflator_to_2025usd
    o["share_topcoded_wage"] = s._tcw / s._w
    o["share_topcoded_selfemp"] = s._tcs / s._w
    o["share_nativity_unknown"] = s._natunk / s._w
    o["share_institutional"] = s._inst / s._w
    return o.reset_index()


def all_cells(d):
    """Cells for sex in M/F/all x educ in 4 groups/all."""
    out = []
    for sex_all in (False, True):
        for ed_all in (False, True):
            x = d if not ed_all else d.assign(educ4="all")
            x = x if not sex_all else x.assign(sex="all")
            x = x[x.educ4.notna()]
            out.append(cells(x, ["source", "cohort", "a", "sex", "educ4"]))
    return pd.concat(out, ignore_index=True).rename(columns={"a": "age", "educ4": "educ_group"})


def attainment(usa):
    """Task 2: shares at 45-54 (final) and at 28-32 (the nearest census to ages 25-29)."""
    rows = []
    spec = {1920: (1970, 1950), 1930: (1980, 1960), 1940: (1990, 1970), 1950: (2000, 1980), 1960: ("acs", 1990)}
    u = usa[(usa.nat == 1) & usa.educ4.notna()]
    for c, (late, early) in spec.items():
        for label, sel in (("final", late), ("early", early)):
            if sel == "acs":
                x = u[(u.cohort == c) & u.svy.between(2008, 2012)]; src = "ACS 2008-2012 1-year samples (IPUMS USA)"
            else:
                x = u[(u.cohort == c) & (u.svy == sel)]
                src = f"{sel} census 1% (IPUMS USA)" + ("; sample-line weight" if sel == 1950 else "")
            win = f"{x.a.min()}-{x.a.max()}"
            for sex in ("M", "F", "all"):
                xs = x if sex == "all" else x[x.sex == sex]
                tot = xs.w.sum()
                for e in EDUCS:
                    xe = xs[xs.educ4 == e]
                    rows.append(dict(cohort=c, sex=sex, age_window=win, educ_group=e, share=xe.w.sum() / tot,
                                     n_unweighted=len(xe), source=src, window_role=label,
                                     n_unweighted_total=len(xs),
                                     flag="n_lt_100" if len(xe) < 100 else ""))
    return pd.DataFrame(rows)


def final_basis(e, att):
    """Earnings by FINAL education at ages < 30 via a rank-preserving map from education at that age.

    Within cohort x sex x age, persons are ranked by education observed at that age; the top
    f_ba of the cohort is assigned to final ba_plus, the next f_sc to some_college, and so on
    (ties split proportionally). From age 30 the observed-education value is carried over.
    """
    fin = att[att.window_role == "final"].set_index(["cohort", "sex", "educ_group"]).share
    cols = ["mean_wage_2025usd", "mean_selfemp_2025usd", "share_with_earnings"]
    res = {}
    base = e[e.educ_group.isin(EDUCS) & e.sex.isin(["M", "F"])]
    for (src, c, a, s), g in base.groupby(["source", "cohort", "age", "sex"]):
        g = g.set_index("educ_group").reindex(EDUCS)
        if a >= 30:
            for k in EDUCS:
                res[(src, c, a, s, k)] = [g.loc[k, x] for x in cols] + [g.loc[k, "weight_sum"]]
            continue
        p = (g.weight_sum.fillna(0) / g.weight_sum.sum()).to_numpy()
        f = np.array([fin[(c, s, k)] for k in EDUCS])
        cp = np.concatenate([[0], np.cumsum(p)]); cf = np.concatenate([[0], np.cumsum(f)])
        for j, k in enumerate(EDUCS):
            ov = np.array([max(0.0, min(cp[i + 1], cf[j + 1]) - max(cp[i], cf[j])) for i in range(4)])
            vals = []
            for x in cols:
                m = g[x].to_numpy(dtype=float)
                ok = (ov > 0) & ~np.isnan(m)
                vals.append(np.nan if not ok.any() or np.isnan(m[ov > 0]).any() else float((ov[ok] * m[ok]).sum() / ov[ok].sum()))
            res[(src, c, a, s, k)] = vals + [f[j] * g.weight_sum.sum()]
    r = pd.DataFrame.from_dict(res, orient="index", columns=[x + "_final_educ" for x in cols] + ["_wf"])
    r.index = pd.MultiIndex.from_tuples(r.index, names=["source", "cohort", "age", "sex", "educ_group"])
    r = r.reset_index()
    # sex = all: weight the two sexes by their (final-group) population
    def comb(g):
        o = {}
        for x in cols:
            v = g[x + "_final_educ"]; w = g._wf.where(v.notna())
            o[x + "_final_educ"] = (v * w).sum() / w.sum() if w.sum() > 0 and v.notna().all() else np.nan
        return pd.Series(o)
    ra = r.groupby(["source", "cohort", "age", "educ_group"]).apply(comb, include_groups=False).reset_index()
    ra["sex"] = "all"
    r = pd.concat([r.drop(columns="_wf"), ra], ignore_index=True)
    return e.merge(r, on=["source", "cohort", "age", "sex", "educ_group"], how="left")


def main():
    usa_all = add_cohort(load_usa())
    # IPUMS CPS when the extract is present (default); CPS_ROUTE=public forces the key-free public files
    use_ipums = (RAW / "ipums_cps/cps.parquet").exists() and os.environ.get("CPS_ROUTE", "ipums") != "public"
    cps_all = add_cohort(load_cps_ipums() if use_ipums else load_cps())
    usa_all = usa_all[usa_all.a.between(16, 64)]; cps_all = cps_all[cps_all.a.between(16, 64)]

    att = attainment(usa_all)
    att.to_csv(OUT / "attainment_by_cohort.csv", index=False)

    usa = usa_all[usa_all.nat == 1]                         # native-born only
    cps = cps_all[cps_all.nat != 0]                         # drop known foreign-born; pre-1994 unknown kept
    e = pd.concat([all_cells(cps), all_cells(usa)], ignore_index=True)
    e = final_basis(e, att)

    # flags
    f = pd.Series("", index=e.index)
    def add(mask, text):
        f[mask] = f[mask].where(f[mask] == "", f[mask] + ";") + text
    add(e.n_unweighted < 100, "n_lt_100")
    add((e.source == "census") & (e.year == 1939), "census1940_wage_only_no_selfemp_amounts")
    add((e.source == "census") & (e.year == 1949), "census1950_sample_line_weight")
    add((e.source == "census") & e.mean_selfemp_2025usd.isna() & (e.year != 1939), "selfemp_not_available")
    add((e.source == "CPS") & (e.share_nativity_unknown > 0), "cps_includes_foreign_born_pre1994")
    add(e.n_birth_years < 5, "partial_birth_window")
    add((e.age < 30) & e.educ_group.isin(EDUCS), "educ_as_observed_at_age_not_final")
    add((e.source == "census") & (e.year_min >= 2001), "acs_rolling_12mo_reference")
    e["flag"] = f
    cps_label = ("CPS ASEC, IPUMS CPS" if use_ipums else
                 "CPS ASEC, public files (NBER raw 1962-79; CEPR 1980-2018; Census 2019+)")
    e["source_detail"] = np.where(e.source == "CPS", cps_label,
        np.where(e.year_min >= 2001, "ACS 1-year, IPUMS USA", "decennial census 1%, IPUMS USA"))
    # preferred source per cell: CPS where a CPS cell exists, else census
    key = ["cohort", "age", "sex", "educ_group"]
    has_cps = e[(e.source == "CPS")].set_index(key).n_birth_years
    e["preferred"] = [int(s == "CPS" or k not in has_cps.index) for s, k in zip(e.source, map(tuple, e[key].to_numpy()))]

    order = ["cohort", "age", "year", "sex", "educ_group", "n_unweighted", "mean_wage_nominal", "mean_selfemp_nominal",
             "share_with_earnings", "mean_wage_2025usd", "mean_selfemp_2025usd", "source", "flag",
             "mean_selfemp_unfloored_nominal", "mean_selfemp_unfloored_2025usd",
             "mean_wage_2025usd_final_educ", "mean_selfemp_2025usd_final_educ", "share_with_earnings_final_educ",
             "cpi_u_used", "deflator_to_2025usd", "year_min", "year_max", "n_birth_years",
             "share_topcoded_wage", "share_topcoded_selfemp", "share_nativity_unknown", "share_institutional",
             "preferred", "source_detail"]
    e["sex"] = pd.Categorical(e.sex, ["M", "F", "all"]); e["educ_group"] = pd.Categorical(e.educ_group, EDUCS + ["all"])
    e = e.sort_values(["cohort", "source", "sex", "educ_group", "age"])[order]
    num = e.select_dtypes("float").columns
    e[num] = e[num].round(4)
    e.to_csv(OUT / "earnings_by_cohort_age.csv", index=False)

    pd.DataFrame(TOPCODES).to_csv(OUT / "topcodes_by_year.csv", index=False)

    # native-born vs all persons, census/ACS (bias check for pre-1994 CPS cells)
    na = cells(usa_all.assign(educ4="all", sex="all"), ["cohort", "a"])[["cohort", "a", "n_unweighted", "mean_wage_2025usd"]]
    nn = cells(usa.assign(educ4="all", sex="all"), ["cohort", "a"])[["cohort", "a", "n_unweighted", "mean_wage_2025usd", "year"]]
    m = nn.merge(na, on=["cohort", "a"], suffixes=("_native", "_all_persons"))
    m["native_to_all_ratio"] = m.mean_wage_2025usd_native / m.mean_wage_2025usd_all_persons
    m["native_share_unweighted"] = m.n_unweighted_native / m.n_unweighted_all_persons
    m.rename(columns={"a": "age"}).round(4).to_csv(OUT / "native_vs_all_census.csv", index=False)

    # CPS vs census levels where both exist
    k = ["cohort", "age", "sex", "educ_group"]
    a_ = e[e.source == "CPS"][k + ["year", "n_unweighted", "mean_wage_2025usd", "mean_selfemp_2025usd"]]
    b_ = e[e.source == "census"][k + ["year", "n_unweighted", "mean_wage_2025usd", "mean_selfemp_2025usd"]]
    cmp_ = a_.merge(b_, on=k, suffixes=("_cps", "_census"))
    cmp_["wage_ratio_cps_to_census"] = cmp_.mean_wage_2025usd_cps / cmp_.mean_wage_2025usd_census
    cmp_["selfemp_ratio_cps_to_census"] = cmp_.mean_selfemp_2025usd_cps / cmp_.mean_selfemp_2025usd_census
    cmp_.round(4).to_csv(OUT / "cps_vs_census_levels.csv", index=False)

    print("rows", len(e), "| cells n<100:", (e.n_unweighted < 100).sum())
    print(e.groupby(["source", "cohort"]).age.agg(["min", "max", "nunique"]))


if __name__ == "__main__":
    main()
