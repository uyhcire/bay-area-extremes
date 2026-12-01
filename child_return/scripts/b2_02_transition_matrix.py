#!/usr/bin/env python3
"""Brief 2, Task 2: child's final education by parental group (GSS; NLSY79 added for 1960 if present).

GSS 1972-2024: US-born respondents aged 30+, parents' schooling as recalled by the respondent
(PAEDUC, MAEDUC, years). Groups:
  thirds - respondents ranked by the better-schooled parent's years WITHIN the GSS cohort sample and cut
           into thirds (ties split proportionally), i.e. the same rank rule as the census file;
  fixed / father / mother - lt_hs (<12), hs (12), any_college (13+).
Group shares are then reweighted to the census shares in parental_groups_by_cohort.csv.
Output: child_return/outputs/child_education_by_parental_group.csv
"""
import numpy as np, pandas as pd
from pathlib import Path
RAW = Path("data/raw/child_return"); OUT = "child_return/outputs/"
EDUCS = ["lt_hs", "hs", "some_college", "ba_plus"]
G3 = ["lt_hs", "hs", "any_college"]; T3 = ["bottom_third", "middle_third", "top_third"]


def fixed3(y):
    return pd.Series(np.select([y < 12, y == 12, y > 12], G3, default="unknown"), index=y.index)


def thirds(y, w):
    t = pd.DataFrame({"y": y, "w": w}).dropna().groupby("y").w.sum().sort_index()
    cum = t.cumsum() / t.sum(); lo = cum.shift(fill_value=0.0)
    return {v: [max(0, min(cum[v], hi) - max(lo[v], lw)) / (cum[v] - lo[v]) for lw, hi in ((0, 1 / 3), (1 / 3, 2 / 3), (2 / 3, 1.0000001))] for v in t.index}


def long(d, definition):
    key = {"thirds": d.ybest, "fixed": d.ybest, "father": d.yf, "mother": d.ym}[definition]
    known = key.notna(); parts = []
    if definition == "thirds":
        fr = thirds(key[known], d.w[known]); F = np.array([fr[v] for v in key[known]])
        for j, g in enumerate(T3):
            x = d[known].copy(); x["f"] = F[:, j]; x["parental_group"] = g; parts.append(x[x.f > 0])
    else:
        x = d[known].copy(); x["f"] = 1.0; x["parental_group"] = fixed3(key[known]); parts.append(x)
    u = d[~known].copy(); u["f"] = 1.0; u["parental_group"] = "unknown"; parts.append(u)
    return pd.concat(parts, ignore_index=True)


def gss():
    d = pd.read_parquet(RAW / "brief2/gss_subset.parquet")
    d = d[(d.born == 1) & ~d["sample"].isin([4, 5, 7]) & (d.age >= 30) & d.degree.notna()].copy()
    by = d.cohort                       # GSS COHORT = year of birth
    d["cohort"] = np.round(by / 10) * 10
    d = d[(np.abs(by - d.cohort) <= 2) & d.cohort.isin([1920, 1930, 1940, 1950, 1960])].copy(); d["cohort"] = d.cohort.astype(int)
    e = pd.Series(None, index=d.index, dtype=object)
    e[d.degree == 0] = "lt_hs"; e[d.degree == 1] = "hs"; e[(d.degree == 1) & (d.educ >= 13)] = "some_college"
    e[d.degree == 2] = "some_college"; e[d.degree >= 3] = "ba_plus"
    d["own"] = e; d["sex"] = np.where(d.sex == 1, "M", "F"); d["w"] = d.wtssps
    d["yf"] = d.paeduc; d["ym"] = d.maeduc; d["ybest"] = d[["yf", "ym"]].max(axis=1)
    return d[d.own.notna() & (d.w > 0)], "GSS 1972-2024 (R3a), US-born, age 30+, WTSSPS; parents' schooling recalled by respondent"


def nlsy():
    f = RAW / "nls/nlsy79_person_year.parquet"
    if not f.exists(): return None, None
    p = pd.read_parquet(f).drop_duplicates("person_id")
    p = p[(p.us_born == 1) & p.birth_year.between(1958, 1962) & p.own_educ4_final.notna() & (p.weight_base > 0)].copy()
    p["cohort"] = 1960; p["own"] = p.own_educ4_final; p["w"] = p.weight_base
    p["yf"] = p.father_educ_years; p["ym"] = p.mother_educ_years; p["ybest"] = p[["yf", "ym"]].max(axis=1)
    return p, "NLSY79, US-born, born 1958-62, 1979 base weight; parents' schooling reported in 1979"


def table(d, src, census):
    rows = []
    for c, dc in d.groupby("cohort"):
        for definition in ("thirds", "fixed", "father", "mother"):
            L = long(dc, definition); L["wf"] = L.w * L.f
            cs = census[(census.cohort == c) & (census.group_definition == definition)].set_index("parental_group").share_of_children
            target = cs.copy(); target["unknown"] = target.get("unknown", 0) + target.get("no_parent_in_household", 0)
            raw_share = L.groupby("parental_group").wf.sum() / L.wf.sum()
            for g, x in L.groupby("parental_group"):
                for sex in ("M", "F", "all"):
                    xs = x if sex == "all" else x[x.sex == sex]
                    if xs.empty: continue
                    W = xs.wf.sum(); neff = W ** 2 / (xs.wf ** 2).sum()
                    for k in EDUCS:
                        pk = xs.wf[xs.own == k].sum() / W
                        rows.append(dict(cohort=c, group_definition=definition, parental_group=g, sex=sex, child_educ_group=k,
                                         probability=pk, standard_error=np.sqrt(pk * (1 - pk) / neff),
                                         n_unweighted=round(float(xs.f.sum()), 1), n_effective=round(neff, 1),
                                         survey_group_share=raw_share[g], census_group_share=target.get(g, np.nan),
                                         reweight_factor=target.get(g, np.nan) / raw_share[g], source=src,
                                         flag="n_lt_100" if xs.f.sum() < 100 else ""))
    return pd.DataFrame(rows)


def main():
    census = pd.read_csv(OUT + "parental_groups_by_cohort.csv"); census = census[census.primary == 1]
    g, gsrc = gss(); t = table(g, gsrc, census)
    n, nsrc = nlsy()
    key = ["cohort", "group_definition", "parental_group", "sex", "child_educ_group"]
    if n is not None:
        tn = table(n, nsrc, census)[key + ["probability", "standard_error", "n_unweighted", "survey_group_share"]]
        tn.columns = key + ["probability_nlsy79", "standard_error_nlsy79", "n_unweighted_nlsy79", "survey_group_share_nlsy79"]
        t = t.merge(tn, on=key, how="left")
    # marginal check: census-share-weighted child distribution vs census attainment at 45-54
    att = pd.read_csv(OUT + "attainment_by_cohort.csv"); att = att[att.window_role == "final"].set_index(["cohort", "sex", "educ_group"]).share
    m = (t.assign(x=t.probability * t.census_group_share).groupby(["cohort", "group_definition", "sex", "child_educ_group"]).x.sum()
         / t.groupby(["cohort", "group_definition", "sex", "child_educ_group"]).census_group_share.sum()).rename("implied_cohort_share_after_reweighting").reset_index()
    t = t.merge(m, on=["cohort", "group_definition", "sex", "child_educ_group"])
    t["census_attainment_share_45_54"] = [att.get((c, s, k), np.nan) for c, s, k in zip(t.cohort, t.sex, t.child_educ_group)]
    f = t.flag.copy()
    add = lambda mask, txt: f.__setitem__(mask[mask].index, [(v + ";" if v else "") + txt for v in f[mask]])
    add(t.cohort == 1940, "census_shares_from_1950_use_one_sample_line_parent_only")
    add(t.cohort == 1920, "census_shares_from_children_still_at_home_at_18_22")
    add(t.cohort.isin([1920, 1930]), "respondents_observed_only_at_older_ages_survivorship")
    t["flag"] = f
    o = {g_: i for i, g_ in enumerate(T3 + G3 + ["unknown"])}
    t["_g"] = t.parental_group.map(o); t["_d"] = t.group_definition.map({"thirds": 0, "fixed": 1, "father": 2, "mother": 3})
    t["_s"] = t.sex.map({"M": 0, "F": 1, "all": 2}); t["_k"] = t.child_educ_group.map({k: i for i, k in enumerate(EDUCS)})
    t = t.sort_values(["cohort", "_d", "_g", "_s", "_k"]).drop(columns=["_g", "_d", "_s", "_k"])
    lead = ["cohort", "group_definition", "parental_group", "sex"]; tail = ["n_unweighted", "source", "flag"]
    t = t[lead + [c for c in t.columns if c not in lead + tail] + tail]
    num = t.select_dtypes("float").columns; t[num] = t[num].round(4)
    t.to_csv(OUT + "child_education_by_parental_group.csv", index=False)
    pd.set_option("display.width", 250)
    x = t[(t.sex == "all") & (t.group_definition == "thirds")]
    print(x.pivot_table(index=["cohort", "parental_group"], columns="child_educ_group", values="probability")[EDUCS].round(3).to_string())
    print(x.groupby(["cohort", "parental_group"]).n_unweighted.first().unstack().to_string())
    y = t[(t.sex == "all") & (t.group_definition == "fixed")].drop_duplicates(["cohort", "child_educ_group"])
    print(y[["cohort", "child_educ_group", "implied_cohort_share_after_reweighting", "census_attainment_share_45_54"]].to_string())
    print(t[(t.sex == "all") & (t.child_educ_group == "hs") & (t.group_definition == "fixed")][["cohort", "parental_group", "survey_group_share", "census_group_share", "reweight_factor"]].to_string())


if __name__ == "__main__":
    main()
