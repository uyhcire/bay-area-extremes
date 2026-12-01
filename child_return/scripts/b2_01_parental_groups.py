#!/usr/bin/env python3
"""Brief 2, Tasks 1, 5a, 6: parental groups from the census, parents read from their own records.

Input : data/raw/child_return/ipums_usa_parents/usa_parents.parquet (extract `usa_parents`)
        data/raw/child_return/ipums_usa_wages/usa_wages.parquet     (all-worker hourly wage)
Output: child_return/outputs/parental_groups_by_cohort.csv          (Task 1)
        child_return/outputs/parental_time_by_parental_group.csv    (Task 5a; 5b not obtainable)
        child_return/outputs/child_spending_by_parental_group.csv   (Task 6)
        child_return/outputs/parental_group_cutpoints.csv           (cut points, tie splits)
        data/raw/child_return/brief2/census_child_groups.parquet    (child-level, for later tasks)

Cohort observation points (age at census; birth year = census year - age, +/- 1):
  1920: 18-22 in 1940 (selective: only those still at home)   1930: 8-12 in 1940
  1940: 8-12 in 1950 (one sample-line parent only) ; alternative 18-22 in 1960 (both parents, selective)
  1950: 8-12 in 1960                                           1960: 8-12 in 1970
"""
import duckdb, numpy as np, pandas as pd

RAW = "data/raw/child_return"; OUT = "child_return/outputs/"
CPI = pd.read_csv(OUT + "cpi_u.csv").set_index("year").cpi_u_1982_84_100
E_MAIN, E_LO, E_HI = 0.483, 0.358, 0.610            # USDA income elasticity of child spending (brief 1, Task 4)
SPEC = [  # cohort, census year, ages, label, primary
    (1920, 1940, (18, 22), "1940 census, ages 18-22", True),
    (1930, 1940, (8, 12), "1940 census, ages 8-12", True),
    (1940, 1950, (8, 12), "1950 census, ages 8-12", True),
    (1940, 1960, (18, 22), "1960 census, ages 18-22", False),
    (1950, 1960, (8, 12), "1960 census, ages 8-12", True),
    (1960, 1970, (8, 12), "1970 census, ages 8-12", True),
]
GROUPS = {"thirds": ["bottom_third", "middle_third", "top_third"],
          "fixed": ["lt_hs", "hs", "any_college"], "father": ["lt_hs", "hs", "any_college"],
          "mother": ["lt_hs", "hs", "any_college"]}


def years(educd):
    """Years of school completed from IPUMS EDUCD (1940-1970 coding)."""
    m = {2: 0, 11: 0, 12: 0, 65: 12, 14: 1, 15: 2, 16: 3, 17: 4, 22: 5, 23: 6, 25: 7, 26: 8, 30: 9, 40: 10, 50: 11, 60: 12,
         70: 13, 80: 14, 90: 15, 100: 16, 110: 17, 111: 17, 112: 18, 113: 19}
    return educd.map(m)


def fixed3(y):
    return pd.Series(np.select([y < 12, y == 12, y > 12], ["lt_hs", "hs", "any_college"], default="unknown"), index=y.index)


def wq(x, w, q):
    x, w = np.asarray(x, float), np.asarray(w, float)
    ok = ~np.isnan(x) & (w > 0)
    if ok.sum() == 0: return np.nan
    o = np.argsort(x[ok]); c = np.cumsum(w[ok][o]); return x[ok][o][min(np.searchsorted(c, q * c[-1]), ok.sum() - 1)]


def wmean(x, w):
    ok = x.notna() & (w > 0)
    return np.average(x[ok], weights=w[ok]) if ok.any() else np.nan


def hourly(inc, wk1, wk2, hr1, hr2, classwkr):
    """wage income / (weeks last year x hours); wage/salary workers with positive wages only."""
    mid = {1: 7, 2: 20, 3: 33, 4: 43.5, 5: 48.5, 6: 51}
    hmid = {1: 7.5, 2: 22, 3: 32, 4: 37, 5: 40, 6: 44.5, 7: 54, 8: 65}
    wk = wk1.where(wk1 > 0).fillna(wk2.map(mid)); hr = hr1.where(hr1 > 0).fillna(hr2.map(hmid))
    ok = (inc > 0) & (inc < 999998) & (classwkr == 2) & (wk > 0) & (hr > 0)
    return (inc / (wk * hr)).where(ok)


def topcode(inc, year):
    cap = {1940: 5001, 1950: 10000, 1960: 25000, 1970: 50000}[year]
    x = inc.where(inc < 999998)
    return x.where(~(x >= cap), 1.5 * cap)


def load(year, a0, a1):
    d = duckdb.connect().sql(f"select * from '{RAW}/ipums_usa_parents/usa_parents.parquet' "
                             f"where YEAR={year} and AGE between {a0} and {a1} and BPL<100 and GQ in (1,2,5)").df()
    d["mom"] = d.MOMLOC > 0; d["pop"] = d.POPLOC > 0
    d["ym"] = years(d.EDUCD_MOM).where(d.mom); d["yf"] = years(d.EDUCD_POP).where(d["pop"])
    if year == 1950:
        # schooling and income are sample-line items: exactly one person per household carries them.
        # A child is usable when a parent is the sample-line person; weight = that parent's SLWT, halved
        # when both parents are present (either could have been drawn). Only that parent's schooling is seen.
        slm = d.mom & (d.SLWT_MOM > 0); slf = d["pop"] & (d.SLWT_POP > 0)
        npar = d.mom.astype(int) + d["pop"].astype(int)
        wp = d.mom | d["pop"]
        def rescaled(raw, mask):          # scale usable children up to the PERWT total of the children they stand for
            raw = pd.Series(raw, index=d.index).where(mask, 0.0)
            return raw * d.PERWT[mask].sum() / raw.sum()
        d["w"] = rescaled(np.where(slm, d.SLWT_MOM, np.where(slf, d.SLWT_POP, 0.0)) / npar.clip(lower=1), wp)
        d.loc[~wp, "w"] = d.PERWT                             # no parent present: person weight
        d["ym"] = d.ym.where(slm); d["yf"] = d.yf.where(slf)
        d["sl_parent"] = np.where(slm, "mother", np.where(slf, "father", "none"))
        # weights for the father-only / mother-only definitions: children whose father (mother) is the
        # sample-line person stand for all children with a father (mother) present; the rest keep PERWT
        d["w_fdef"] = rescaled(np.where(slf, d.SLWT_POP, 0.0), d["pop"]); d.loc[~d["pop"], "w_fdef"] = d.PERWT
        d["w_mdef"] = rescaled(np.where(slm, d.SLWT_MOM, 0.0), d.mom); d.loc[~d.mom, "w_mdef"] = d.PERWT
        d["w_f"] = np.where(slf, d.SLWT_POP, 0.0); d["w_m"] = np.where(slm, d.SLWT_MOM, 0.0)
        # 1950 family income was collected only when the sample-line person headed the family: it exists
        # for sample-line fathers and for sample-line mothers with no father present, not for wives
        fam = np.where(slf, d.FTOTINC_POP, np.where(slm & ~d["pop"], d.FTOTINC_MOM, np.nan))
        d["faminc"] = pd.Series(fam, index=d.index).where(lambda s: s < 9999998)
        d["faminc_concept"] = ("FTOTINC (total family income), available only where the sample-line parent is the "
                               "father, or the mother with no father present")
    else:
        d["w"] = d.PERWT; d["w_f"] = d.PERWT * d["pop"]; d["w_m"] = d.PERWT * d.mom; d["sl_parent"] = "all"
        d["w_fdef"] = d.PERWT; d["w_mdef"] = d.PERWT
        if year == 1940:
            wf = topcode(d.INCWAGE_POP, year).where(d["pop"]); wm = topcode(d.INCWAGE_MOM, year).where(d.mom)
            d["faminc"] = (wf.fillna(0) + wm.fillna(0)).where((d.mom | d["pop"]) & ~(wf.isna() & wm.isna()))
            d["faminc_concept"] = "father's + mother's wage and salary income (1940 has no other amounts)"
        else:
            d["faminc"] = d.FTOTINC.where(d.FTOTINC < 9999998)
            d["faminc_concept"] = "FTOTINC (total family income)"
    d["wage_f"] = topcode(d.INCWAGE_POP, year).where(d["pop"]); d["wage_m"] = topcode(d.INCWAGE_MOM, year).where(d.mom)
    d["hw_f"] = hourly(d.INCWAGE_POP, d.WKSWORK1_POP, d.WKSWORK2_POP, d.HRSWORK1_POP, d.HRSWORK2_POP, d.CLASSWKR_POP).where(d["pop"])
    d["hw_m"] = hourly(d.INCWAGE_MOM, d.WKSWORK1_MOM, d.WKSWORK2_MOM, d.HRSWORK1_MOM, d.HRSWORK2_MOM, d.CLASSWKR_MOM).where(d.mom)
    d["mom_emp"] = (d.EMPSTAT_MOM == 1).where(d.mom)
    d["sibship"] = 1 + d.NSIBS
    # better-schooled parent: the higher of the two; the known one if only one is known
    d["ybest"] = d[["ym", "yf"]].max(axis=1)
    d["with_parent"] = d.mom | d["pop"]
    return d


def thirds_weights(y, w):
    """Fractional membership in thirds of children ranked by y; ties at a cut are split in proportion."""
    t = pd.DataFrame({"y": y, "w": w}).dropna().groupby("y").w.sum().sort_index()
    cum = t.cumsum() / t.sum(); lo = cum.shift(fill_value=0.0)
    fr = {}
    for v in t.index:
        a, b = lo[v], cum[v]
        fr[v] = [max(0, min(b, hi) - max(a, lw)) / (b - a) for lw, hi in ((0, 1 / 3), (1 / 3, 2 / 3), (2 / 3, 1.0000001))]
    cuts = [min(v for v in t.index if cum[v] >= q - 1e-12) for q in (1 / 3, 2 / 3)]
    return fr, cuts


def assign(d, definition, fr=None):
    """Long frame: one row per child x group with fractional weight share `f`."""
    key = {"thirds": d.ybest, "fixed": d.ybest, "father": d.yf, "mother": d.ym}[definition]
    d = d.copy(); d["w"] = {"thirds": d.w, "fixed": d.w, "father": d.w_fdef, "mother": d.w_mdef}[definition]
    d = d[d.w > 0]; key = key[d.index]
    parts = []
    known = key.notna() & d.with_parent
    if definition == "thirds":
        F = np.array([fr.get(v, [np.nan] * 3) for v in key[known]])
        for j, g in enumerate(GROUPS["thirds"]):
            x = d[known].copy(); x["f"] = F[:, j]; x["parental_group"] = g; parts.append(x[x.f > 0])
    else:
        x = d[known].copy(); x["f"] = 1.0; x["parental_group"] = fixed3(key[known]); parts.append(x)
    u = d[~known & d.with_parent].copy(); u["f"] = 1.0; u["parental_group"] = "unknown"; parts.append(u)
    n = d[~d.with_parent].copy(); n["f"] = 1.0; n["parental_group"] = "no_parent_in_household"; parts.append(n)
    return pd.concat(parts, ignore_index=True)


def main():
    rows1, rows5, rows6, cuts_out, child_frames = [], [], [], [], []
    allw = duckdb.connect().sql(f"select * from '{RAW}/ipums_usa_wages/usa_wages.parquet' where YEAR<=1970 and AGE between 18 and 64").df()
    allw["w"] = np.where(allw.YEAR == 1950, allw.SLWT, allw.PERWT)
    allw["hw"] = hourly(allw.INCWAGE, allw.WKSWORK1, allw.WKSWORK2, allw.HRSWORK1, allw.HRSWORK2, allw.CLASSWKR)
    allw["yrs"] = years(allw.EDUCD)
    fam_factor = {1: 1.27, 2: 1.0}      # USDA 2015 per-child adjustment: one child +27%, three or more -24%
    for cohort, year, (a0, a1), label, primary in SPEC:
        d = load(year, a0, a1)
        cpi = CPI[year - 1]; k = 321.9 / cpi
        aw = allw[(allw.YEAR == year) & allw.hw.notna() & (allw.w > 0)]
        lo_, hi_ = aw.hw.quantile([.01, .99]); all_mean_hw = np.average(aw.hw.clip(lo_, hi_), weights=aw.w)
        wm_by_sch = aw[aw.SEX == 2].assign(c=lambda x: fixed3(x.yrs)).groupby("c").apply(
            lambda g: np.average(g.hw.clip(lo_, hi_), weights=g.w), include_groups=False)
        d["hw_f"] = d.hw_f.clip(lo_, hi_); d["hw_m"] = d.hw_m.clip(lo_, hi_)
        # potential wage of mothers: own wage if a wage worker, else mean wage of working women with the same schooling
        d["hw_m_potential"] = d.hw_m.fillna(fixed3(d.ym).map(wm_by_sch)).where(d.mom & d.ym.notna())
        wp = d[d.with_parent]
        fr, cuts = thirds_weights(wp.ybest, wp.w)
        for j, c in enumerate(cuts):
            cuts_out.append(dict(cohort=cohort, census=label, primary=int(primary), cut=("bottom/middle", "middle/top")[j],
                                 cut_at_years_completed=c, share_of_tie_to_bottom_third=round(fr[c][0], 4),
                                 share_of_tie_to_middle_third=round(fr[c][1], 4), share_of_tie_to_top_third=round(fr[c][2], 4),
                                 share_of_children_at_tie_value=round(wp.w[wp.ybest == c].sum() / wp.w[wp.ybest.notna()].sum(), 4),
                                 tie_rule="children at the cut value are split between the two groups in the proportion "
                                          "needed for exact thirds (fractional weights)"))
        tot_w = d.PERWT.sum()
        cm = dict(faminc=wmean(wp.faminc, wp.w), wage_f=wmean(wp.wage_f, wp.w_f), wage_m=wmean(wp.wage_m, wp.w_m),
                  hw_f=wmean(wp.hw_f, wp.w_f), hw_m=wmean(wp.hw_m, wp.w_m), hw_mp=wmean(wp.hw_m_potential, wp.w_m))
        # child spending index at the child level: (family income / cohort mean)^e, x family-size factor
        rel = (wp.faminc / cm["faminc"]).clip(lower=0.05)
        size_f = wp.sibship.map(lambda s: fam_factor.get(int(s), 0.76))
        spend = {e: rel ** e for e in (E_MAIN, E_LO, E_HI)}
        spend_fs = rel ** E_MAIN * size_f
        norm = {e: wmean(spend[e], wp.w) for e in spend}; norm_fs = wmean(spend_fs, wp.w)
        d["rel_inc"] = (d.faminc / cm["faminc"]); d["sp_main"] = (rel ** E_MAIN / norm[E_MAIN]).reindex(d.index)
        d["sp_lo"] = (rel ** E_LO / norm[E_LO]).reindex(d.index); d["sp_hi"] = (rel ** E_HI / norm[E_HI]).reindex(d.index)
        d["sp_fs"] = (spend_fs / norm_fs).reindex(d.index)
        unk = dict(share_both_parents_schooling_known=wp.w[wp.ym.notna() & wp.yf.notna()].sum() / tot_w,
                   share_only_mother_known=wp.w[wp.ym.notna() & wp.yf.isna()].sum() / tot_w,
                   share_only_father_known=wp.w[wp.ym.isna() & wp.yf.notna()].sum() / tot_w,
                   share_neither_known_parent_present=wp.w[wp.ym.isna() & wp.yf.isna()].sum() / tot_w,
                   share_no_parent_in_household=d.w[~d.with_parent].sum() / tot_w)
        for definition in GROUPS:
            L = assign(d, definition, fr)
            L["wf"] = L.w * L.f
            if year == 1950 and definition == "mother":   # family income exists only for father-headed sample lines
                L["faminc"] = np.nan; L["rel_inc"] = np.nan
                for c_ in ("sp_main", "sp_lo", "sp_hi", "sp_fs"): L[c_] = np.nan
            if year == 1950 and definition in ("father", "mother"):   # parent-specific items seen only for that parent
                L["w_f"] = L.w * L["pop"] if definition == "father" else 0.0
                L["w_m"] = L.w * L.mom if definition == "mother" else 0.0
            if primary:
                keep = L[["SERIAL", "PERNUM", "parental_group", "f", "w", "SEX", "ybest", "yf", "ym"]].copy()
                keep["cohort"] = cohort; keep["group_definition"] = definition; child_frames.append(keep)
            for g, x in L.groupby("parental_group"):
                n = float(x.f.sum()); W = x.wf
                base = dict(cohort=cohort, group_definition=definition, parental_group=g, n_unweighted=round(n, 1))
                flag = []
                if n < 100: flag.append("n_lt_100")
                if cohort == 1920 or (cohort == 1940 and not primary): flag.append("selective_only_children_still_at_home_at_18_22")
                if year == 1950: flag.append("1950_only_the_sample_line_parent_schooling_is_known")
                if year == 1940: flag.append("1940_income_is_parents_wage_and_salary_only")
                if not primary: flag.append("alternative_observation_point")
                src = f"IPUMS USA {year} 1% sample; native-born children {a0}-{a1} in households; parents' own records via MOMLOC/POPLOC"
                common = dict(source=src, flag=";".join(flag), observation=label, primary=int(primary),
                              cpi_u=cpi, deflator_to_2025usd=round(k, 5))
                sz = x.sibship.clip(upper=4)
                r = dict(base, share_of_children=W.sum() / tot_w,
                         mean_children_in_household_childs_view=wmean(x.sibship, W),
                         **{f"share_sibship_{lab}": W[sz == v].sum() / W.sum() for v, lab in ((1, "1"), (2, "2"), (3, "3"), (4, "4plus"))},
                         mean_family_income_nominal=wmean(x.faminc, W), mean_family_income_2025usd=wmean(x.faminc, W) * k,
                         relative_family_income=wmean(x.faminc, W) / cm["faminc"],
                         relative_father_wage_income=wmean(x.wage_f, x.w_f * x.f) / cm["wage_f"],
                         relative_mother_wage_income=wmean(x.wage_m, x.w_m * x.f) / cm["wage_m"],
                         mean_father_wage_nominal=wmean(x.wage_f, x.w_f * x.f), mean_mother_wage_nominal=wmean(x.wage_m, x.w_m * x.f),
                         share_no_father_present=(W * ~x["pop"]).sum() / W.sum(),
                         share_mothers_employed=wmean(x.mom_emp.astype(float), x.w * x.f * x.mom) if x.mom.any() else np.nan,
                         mean_years_better_schooled_parent=wmean(x.ybest, W), mean_years_father=wmean(x.yf, W), mean_years_mother=wmean(x.ym, W),
                         family_income_concept=x.faminc_concept.iloc[0], **unk, **common)
                if g == "no_parent_in_household":
                    for c_ in list(r):
                        if c_.startswith(("mean_family", "relative_", "mean_father", "mean_mother", "share_mothers", "mean_years")): r[c_] = np.nan
                rows1.append(r)
                # Task 5a: price of parental time
                rows5.append(dict(base, component="price_hourly_wage",
                    father_hourly_wage_nominal=wmean(x.hw_f, x.w_f * x.f), mother_hourly_wage_nominal=wmean(x.hw_m, x.w_m * x.f),
                    mother_potential_hourly_wage_nominal=wmean(x.hw_m_potential, x.w_m * x.f),
                    all_worker_mean_hourly_wage_nominal=all_mean_hw,
                    father_wage_relative_to_all_workers=wmean(x.hw_f, x.w_f * x.f) / all_mean_hw,
                    mother_wage_relative_to_all_workers=wmean(x.hw_m, x.w_m * x.f) / all_mean_hw,
                    mother_potential_wage_relative_to_all_workers=wmean(x.hw_m_potential, x.w_m * x.f) / all_mean_hw,
                    father_hourly_wage_2025usd=wmean(x.hw_f, x.w_f * x.f) * k, mother_potential_hourly_wage_2025usd=wmean(x.hw_m_potential, x.w_m * x.f) * k,
                    n_fathers_with_wage=int((x.hw_f.notna() & (x.w_f > 0)).sum()), n_mothers_with_wage=int((x.hw_m.notna() & (x.w_m > 0)).sum()),
                    share_mothers_with_own_wage=wmean(x.hw_m.notna().astype(float), x.w_m * x.f),
                    hours_per_week_child_care="", hours_per_week_child_related_housework="",
                    quantity_note="Task 5b not obtainable: AHTUS 1965/1975 needs an IPUMS Time Use registration the account does not have",
                    **{**common, "flag": ";".join(flag + (["fewer_than_100_wage_observations"] if min((x.hw_f.notna() & (x.w_f > 0)).sum(), (x.hw_m.notna() & (x.w_m > 0)).sum()) < 100 else [])
                                                  + ["hours_are_census_reference_week_weeks_and_wages_prior_year"])}))
                # Task 6: cash cost per child
                ri = x.rel_inc
                rows6.append(dict(base, relative_family_income=wmean(ri, W),
                    relative_child_spending=wmean(x.sp_main, W), relative_child_spending_e0358=wmean(x.sp_lo, W),
                    relative_child_spending_e0610=wmean(x.sp_hi, W),
                    relative_child_spending_with_family_size_factor=wmean(x.sp_fs, W),
                    relative_child_spending_group_mean_income_method=wmean(ri, W) ** E_MAIN,
                    mean_children_in_household_childs_view=wmean(x.sibship, W),
                    income_p10_rel=wq(ri, W, .10), income_p25_rel=wq(ri, W, .25), income_p50_rel=wq(ri, W, .50),
                    income_p75_rel=wq(ri, W, .75), income_p90_rel=wq(ri, W, .90),
                    income_cv_within_group=(np.sqrt(wmean((ri - wmean(ri, W)) ** 2, W)) / wmean(ri, W)) if ri.notna().any() else np.nan,
                    share_zero_or_negative_income=wmean((x.faminc <= 0).astype(float).where(x.faminc.notna()), W),
                    elasticity_used=E_MAIN, family_income_concept=x.faminc_concept.iloc[0],
                    method="child-level (family income / cohort mean)^elasticity, normalised to cohort mean 1; family-size "
                           "factor = USDA 2015 per-child adjustment (1 child x1.27, 2 x1.00, 3+ x0.76)", **common))
                if g == "no_parent_in_household":
                    for c_ in list(rows6[-1]):
                        if c_.startswith(("relative_", "income_", "share_zero", "mean_children")): rows6[-1][c_] = np.nan
    order = {g: i for i, g in enumerate(["bottom_third", "middle_third", "top_third", "lt_hs", "hs", "any_college", "unknown", "no_parent_in_household"])}
    def fin(rows, name):
        o = pd.DataFrame(rows)
        o["_g"] = o.parental_group.map(order); o["_d"] = o.group_definition.map({k_: i for i, k_ in enumerate(GROUPS)})
        o = o.sort_values(["cohort", "primary", "_d", "_g"], ascending=[True, False, True, True]).drop(columns=["_g", "_d"])
        lead = ["cohort", "group_definition", "parental_group"]; tail = ["n_unweighted", "source", "flag"]
        o = o[lead + [c for c in o.columns if c not in lead + tail] + tail]
        num = o.select_dtypes("float").columns; o[num] = o[num].round(4)
        o.to_csv(OUT + name, index=False); return o
    t1 = fin(rows1, "parental_groups_by_cohort.csv"); fin(rows5, "parental_time_by_parental_group.csv")
    fin(rows6, "child_spending_by_parental_group.csv")
    pd.DataFrame(cuts_out).to_csv(OUT + "parental_group_cutpoints.csv", index=False)
    pd.concat(child_frames, ignore_index=True).to_parquet(f"{RAW}/brief2/census_child_groups.parquet")
    pd.set_option("display.width", 250)
    print(pd.DataFrame(cuts_out).drop(columns="tie_rule").to_string())
    x = t1[(t1.primary == 1)]
    print(x[["cohort", "group_definition", "parental_group", "n_unweighted", "share_of_children", "mean_children_in_household_childs_view",
             "relative_family_income", "relative_father_wage_income", "share_no_father_present", "share_mothers_employed"]].to_string())


if __name__ == "__main__":
    main()
