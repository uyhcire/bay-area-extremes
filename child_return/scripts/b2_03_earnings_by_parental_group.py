#!/usr/bin/env python3
"""Brief 2, Task 3: child's earnings by age and parental group.

Linked data: NLSY79 (1960 cohort; US-born, born 1958-62), built by nls_nlsy79_build.py.
Fallback (all cohorts): earnings by own final education (earnings_by_cohort_age.csv, preferred
rows, final-education basis) mixed with P(own education | parental group) from
child_education_by_parental_group.csv, times a within-education adjustment estimated in NLSY79.
Calibration: the census-share-weighted sum over parental groups is compared with the all-education
census/CPS profile; the ratio is reported and the main columns are divided by it.

Outputs: child_return/outputs/earnings_by_cohort_age_parental_group.csv
         child_return/outputs/within_education_adjustment.csv
"""
import numpy as np, pandas as pd
O = "child_return/outputs/"; R = "data/raw/child_return/"
CPI = pd.read_csv(O + "cpi_u.csv").set_index("year").cpi_u_1982_84_100
EDUCS = ["lt_hs", "hs", "some_college", "ba_plus"]
T3 = ["bottom_third", "middle_third", "top_third"]; G3 = ["lt_hs", "hs", "any_college"]
DEFS = {"thirds": T3, "fixed": G3, "father": G3, "mother": G3}


def fixed3(y):
    return pd.Series(np.select([y < 12, y == 12, y > 12], G3, default="unknown"), index=y.index)


def thirds_fr(y, w):
    t = pd.DataFrame({"y": y, "w": w}).dropna().groupby("y").w.sum().sort_index()
    cum = t.cumsum() / t.sum(); lo = cum.shift(fill_value=0.0)
    return {v: [max(0, min(cum[v], hi) - max(lo[v], lw)) / (cum[v] - lo[v]) for lw, hi in ((0, 1 / 3), (1 / 3, 2 / 3), (2 / 3, 1.0000001))] for v in t.index}


def nlsy_long():
    """Person-year rows with fractional group membership for each definition."""
    p = pd.read_parquet(R + "nls/nlsy79_person_year.parquet")
    p = p[(p.us_born == 1) & p.birth_year.between(1958, 1962)].copy()
    p["yf"] = p.father_educ_years; p["ym"] = p.mother_educ_years; p["ybest"] = p[["yf", "ym"]].max(axis=1)
    persons = p.drop_duplicates("person_id")
    fr = thirds_fr(persons.ybest, persons.weight_base)
    out = []
    for d in DEFS:
        key = {"thirds": p.ybest, "fixed": p.ybest, "father": p.yf, "mother": p.ym}[d]
        known = key.notna()
        if d == "thirds":
            F = np.array([fr[v] for v in key[known]])
            for j, g in enumerate(T3):
                x = p[known].copy(); x["f"] = F[:, j]; x["parental_group"] = g; out.append(x[x.f > 0].assign(group_definition=d))
        else:
            x = p[known].copy(); x["f"] = 1.0; x["parental_group"] = fixed3(key[known]); out.append(x.assign(group_definition=d))
        u = p[~known].copy(); u["f"] = 1.0; u["parental_group"] = "unknown"; out.append(u.assign(group_definition=d))
    L = pd.concat(out, ignore_index=True)
    # person-years with a recorded wage answer (zeros included); weight = that round's weight
    L = L[(L.interviewed == 1) & L.incwage.notna() & (L.weight_round > 0)].copy()
    L["w"] = L.weight_round * L.f
    L["k"] = 321.9 / L.income_year.map(CPI)
    L["wage_r"] = L.incwage * L.k; L["wage_mil_r"] = L.incwage_incl_mil * L.k; L["se_r"] = L.incse * L.k
    L["sex"] = L.sex.astype(str)
    return L


def wmean(x, w):
    ok = x.notna() & (w > 0)
    return np.average(x[ok], weights=w[ok]) if ok.any() else np.nan


def nlsy_cells(L):
    rows = []
    for sex_all in (False, True):
        X = L.assign(sex="all") if sex_all else L
        for (d, g, s, a), x in X[X.age.between(16, 64)].groupby(["group_definition", "parental_group", "sex", "age"]):
            rows.append(dict(cohort=1960, group_definition=d, parental_group=g, sex=s, age=int(a),
                             nlsy_n=round(float(x.f.sum()), 1), nlsy_wage=wmean(x.wage_r, x.w), nlsy_wage_incl_military=wmean(x.wage_mil_r, x.w),
                             nlsy_se=wmean(x.se_r.clip(lower=0), x.w), nlsy_share_earn=wmean(((x.incwage > 0) | (x.incse.fillna(0) > 0)).astype(float), x.w),
                             nlsy_share_topcoded_wage=wmean(x.topcoded_wage.astype(float), x.w),
                             nlsy_income_year_min=int(x.income_year.min()), nlsy_income_year_max=int(x.income_year.max())))
    return pd.DataFrame(rows)


def within_educ_adjustment(L):
    """Earnings of parental group g relative to everyone with the same own education and sex (ages 25-55)."""
    X = L[L.age.between(25, 55) & L.own_educ4_final.notna()].copy()
    X["earn"] = X.wage_r + X.se_r.clip(lower=0).fillna(0)
    rows = []
    for sex_all in (False, True):
        Y = X.assign(sex="all") if sex_all else X
        for (d, s, k), y in Y.groupby(["group_definition", "sex", "own_educ4_final"]):
            base = wmean(y.earn, y.w)
            for g, z in y.groupby("parental_group"):
                npers = z.person_id.nunique()
                rows.append(dict(group_definition=d, parental_group=g, sex=s, own_educ_group=k,
                                 within_education_adjustment=wmean(z.earn, z.w) / base,
                                 mean_earnings_group_2025usd=wmean(z.earn, z.w), mean_earnings_all_same_education_2025usd=base,
                                 n_persons=npers, n_person_years=len(z),
                                 source="NLSY79, US-born, born 1958-62, ages 25-55, wage+self-employment, round weights",
                                 flag="n_lt_100" if npers < 100 else ""))
    return pd.DataFrame(rows)


def main():
    e = pd.read_csv(O + "earnings_by_cohort_age.csv"); e = e[e.preferred == 1]
    own = e[e.educ_group.isin(EDUCS)].set_index(["cohort", "sex", "age", "educ_group"])
    allp = e[e.educ_group == "all"].set_index(["cohort", "sex", "age"])
    tm = pd.read_csv(O + "child_education_by_parental_group.csv")
    P = tm.set_index(["cohort", "group_definition", "parental_group", "sex", "child_educ_group"])
    pg = pd.read_csv(O + "parental_groups_by_cohort.csv"); pg = pg[pg.primary == 1]
    share = pg.set_index(["cohort", "group_definition", "parental_group"]).share_of_children

    L = nlsy_long(); nc = nlsy_cells(L).set_index(["group_definition", "parental_group", "sex", "age"])
    adj = within_educ_adjustment(L); adj.round(4).to_csv(O + "within_education_adjustment.csv", index=False)
    A = adj.set_index(["group_definition", "parental_group", "sex", "own_educ_group"]).within_education_adjustment

    rows = []
    for c in (1920, 1930, 1940, 1950, 1960):
        for d, g3 in DEFS.items():
            groups = g3 + ["unknown"]
            sh = {g: share.get((c, d, g), 0.0) for g in g3}
            sh["unknown"] = share.get((c, d, "unknown"), 0.0) + share.get((c, d, "no_parent_in_household"), 0.0)
            for s in ("M", "F", "all"):
                for a in range(16, 65):
                    if (c, s, a) not in allp.index: continue
                    ref = allp.loc[(c, s, a)]
                    cell = {}
                    for g in groups:
                        r = dict(mix_wage=np.nan, mix_se=np.nan, mix_share=np.nan, adj_wage=np.nan, adj_se=np.nan)
                        ks = [k for k in EDUCS if (c, s, a, k) in own.index and (c, d, g, s, k) in P.index]
                        if len(ks) == 4:
                            p_ = np.array([P.loc[(c, d, g, s, k), "probability"] for k in ks])
                            w_ = np.array([own.loc[(c, s, a, k), "mean_wage_2025usd_final_educ"] for k in ks])
                            se_ = np.array([own.loc[(c, s, a, k), "mean_selfemp_2025usd_final_educ"] for k in ks])
                            sw_ = np.array([own.loc[(c, s, a, k), "share_with_earnings_final_educ"] for k in ks])
                            ad_ = np.array([A.get((d, g, s, k), np.nan) for k in ks])
                            r.update(mix_wage=float(p_ @ w_), mix_se=float(p_ @ se_) if not np.isnan(se_).any() else np.nan,
                                     mix_share=float(p_ @ sw_), adj_wage=float(p_ @ (w_ * ad_)),
                                     adj_se=float(p_ @ (se_ * ad_)) if not np.isnan(se_).any() else np.nan)
                        if c == 1960 and (d, g, s, a) in nc.index:
                            n_ = nc.loc[(d, g, s, a)]; r.update({k_: n_[k_] for k_ in n_.index})
                        cell[g] = r
                    def calib(key):
                        v = np.array([cell[g].get(key, np.nan) for g in groups]); w = np.array([sh[g] for g in groups])
                        ok = ~np.isnan(v)
                        if ok.sum() < 3: return np.nan
                        return float((v[ok] * w[ok]).sum() / w[ok].sum()) / ref.mean_wage_2025usd
                    cal = {k: calib(k) for k in ("mix_wage", "adj_wage", "nlsy_wage")}
                    for g in groups:
                        r = cell[g]
                        linked = c == 1960 and not np.isnan(r.get("nlsy_wage", np.nan))
                        basis = "nlsy" if linked else "adj" if not np.isnan(r["adj_wage"]) else "mix"
                        ratio = cal[basis + "_wage"]
                        wage_un = r[basis + "_wage"]; se_un = r.get({"nlsy": "nlsy_se", "adj": "adj_se", "mix": "mix_se"}[basis], np.nan)
                        if np.isnan(wage_un): continue
                        year = c + a; k = 321.9 / CPI[year]
                        wage = wage_un / ratio; se = se_un / ratio if not np.isnan(se_un) else np.nan
                        flag = []
                        gss_n = P.loc[(c, d, g, s, "hs"), "n_unweighted"] if (c, d, g, s, "hs") in P.index else np.nan
                        n = r.get("nlsy_n", np.nan) if linked else gss_n
                        if n < 100: flag.append("n_lt_100")
                        if not linked:
                            flag.append("fallback_no_linked_data_own_education_profiles_x_transition_matrix")
                            if basis == "adj": flag.append("within_education_adjustment_from_nlsy79" + ("_carried_from_1960_cohort" if c != 1960 else ""))
                            if a < 30: flag.append("young_ages_use_rank_mapped_final_education_profiles")
                        else:
                            if a < 20: flag.append("nlsy_1979_82_income_asked_only_of_18plus_or_independent")
                            if r["nlsy_income_year_min"] >= 2005: flag.append("nlsy_rounds_from_2006_mix_two_income_years")
                        if c == 1940: flag.append("census_shares_from_1950_one_sample_line_parent")
                        if c == 1920: flag.append("census_shares_from_children_still_at_home_at_18_22")
                        if g == "unknown": flag.append("unknown_group_includes_children_with_no_parent_in_census_household")
                        rows.append(dict(cohort=c, group_definition=d, parental_group=g, age=a, year=year, sex=s,
                            n_unweighted=n, mean_wage_nominal=wage / k, mean_selfemp_nominal=se / k if not np.isnan(se) else np.nan,
                            share_with_earnings=r.get("nlsy_share_earn", np.nan) if linked else r["mix_share"],
                            mean_wage_2025usd=wage, mean_selfemp_2025usd=se,
                            source=("NLSY79 linked (calibrated to CPS cohort profile)" if linked else
                                    "fallback: CPS/census own-education profiles x GSS transition matrix"
                                    + (" x NLSY79 within-education adjustment" if basis == "adj" else "") + " (calibrated)"),
                            flag=";".join(flag), basis=basis,
                            calibration_ratio_before_rescaling=ratio,
                            mean_wage_2025usd_uncalibrated=wage_un, mean_selfemp_2025usd_uncalibrated=se_un,
                            fallback_mix_wage_2025usd=r["mix_wage"], fallback_mix_selfemp_2025usd=r["mix_se"],
                            fallback_adjusted_wage_2025usd=r["adj_wage"], fallback_adjusted_selfemp_2025usd=r["adj_se"],
                            implied_adjustment_factor=r["adj_wage"] / r["mix_wage"] if r["mix_wage"] else np.nan,
                            calibration_ratio_fallback_mix=cal["mix_wage"], calibration_ratio_fallback_adjusted=cal["adj_wage"],
                            calibration_ratio_nlsy=cal["nlsy_wage"],
                            nlsy_wage_2025usd=r.get("nlsy_wage", np.nan), nlsy_wage_incl_military_2025usd=r.get("nlsy_wage_incl_military", np.nan),
                            nlsy_selfemp_2025usd=r.get("nlsy_se", np.nan), nlsy_n_unweighted=r.get("nlsy_n", np.nan),
                            nlsy_share_topcoded_wage=r.get("nlsy_share_topcoded_wage", np.nan),
                            census_group_share=sh[g], all_education_profile_wage_2025usd=ref.mean_wage_2025usd,
                            cpi_u_used=CPI[year], deflator_to_2025usd=k, gss_n_unweighted=gss_n))
    o = pd.DataFrame(rows)
    num = o.select_dtypes("float").columns; o[num] = o[num].round(4)
    o.to_csv(O + "earnings_by_cohort_age_parental_group.csv", index=False)
    pd.set_option("display.width", 250)
    x = o[(o.group_definition == "thirds") & (o.sex == "M") & o.age.isin([25, 40, 55])]
    print(x.pivot_table(index=["cohort", "age", "basis"], columns="parental_group", values="mean_wage_2025usd").round(0).to_string())
    y = o[(o.group_definition == "thirds") & (o.parental_group == "top_third") & (o.sex == "all") & o.age.isin([30, 45])]
    print(y[["cohort", "age", "basis", "calibration_ratio_before_rescaling", "calibration_ratio_fallback_mix", "calibration_ratio_fallback_adjusted", "calibration_ratio_nlsy"]].to_string())
    z = o[(o.cohort == 1960) & (o.group_definition == "thirds") & (o.sex == "M") & o.age.isin([30, 40, 50])]
    print(z[["age", "parental_group", "nlsy_wage_2025usd", "fallback_mix_wage_2025usd", "fallback_adjusted_wage_2025usd", "nlsy_n_unweighted"]].to_string())
    print(adj[(adj.group_definition == "thirds") & (adj.sex != "all")].pivot_table(index=["sex", "own_educ_group"], columns="parental_group", values="within_education_adjustment").round(3).to_string())
    print(len(o), o.basis.value_counts().to_dict(), (o.n_unweighted < 100).sum())


if __name__ == "__main__":
    main()
