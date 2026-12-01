#!/usr/bin/env python3
"""Brief 2, Task 4: survival by parental group.

a. Birth to 25. Relative risk of death by rank in the parental-schooling distribution, from infant
   mortality by mother's and father's education in the 1964-66 National Natality / Infant Mortality
   Surveys (NCHS Series 22 No. 14, Tables 2 and 3, all races, legitimate births; transcribed in
   inputs/task4a_child_mortality_by_parent_schooling_transcribed.csv). Each parental group takes the
   average relative risk over the rank interval it occupies in its own cohort (census shares), and
   the same relative risk is applied at every age to 25 (proportional hazards). Cohort-average
   survival comes from national age-specific death rates (NCHS HIST290 1900-39 and 1940-49; Health,
   United States 2017 Table 21 for 1950, 1960, 1970, 1980-89, linearly interpolated between).
b. After 25. Survival ratios by own education (survival_by_education.csv) mixed with the transition
   matrix P(child education | parental group). Derived, not observed.
Output: child_return/outputs/survival_by_parental_group.csv
"""
import re, subprocess, numpy as np, pandas as pd
O = "child_return/outputs/"; R = "data/raw/child_return/"
EDUCS = ["lt_hs", "hs", "some_college", "ba_plus"]
AGEGRP = ["u1", "a1_4", "a5_14", "a15_24"]


def national_rates():
    rows = {}
    for f in ("hist290_0039.pdf", "mx194049.pdf"):
        txt = subprocess.run(["pdftotext", "-layout", R + "task4b_rates/" + f, "-"], capture_output=True, text=True).stdout
        block = txt.split("ALL CAUSES")[1]            # first block = all races, both sexes
        for line in block.split("\n"):
            m = re.match(r"\s*(19\d\d)\s+([\d,.]+)\s+([\d,.]+)\s+([\d,.]+)\s+([\d,.]+)\s+([\d,.]+)", line)
            if m and int(m.group(1)) not in rows:
                rows[int(m.group(1))] = [float(m.group(i).replace(",", "")) for i in (3, 4, 5, 6)]
    x = pd.read_excel(R + "task3/hus/h17_021.xlsx", header=None)
    yrs = [int(str(v)[:4]) for v in x.iloc[4, 1:] if str(v)[:4].isdigit()]
    vals = x.iloc[8:12, 1:1 + len(yrs)].astype(float).to_numpy()
    for j, y in enumerate(yrs): rows[y] = list(vals[:, j])
    r = pd.DataFrame.from_dict(rows, orient="index", columns=AGEGRP).sort_index()
    r["interpolated"] = False
    full = r.reindex(range(r.index.min(), r.index.max() + 1))
    full["interpolated"] = full.u1.isna()
    full[AGEGRP] = full[AGEGRP].interpolate()
    return full


def cohort_survival(rates, c):
    """Cohort-average survival from birth to exact ages 1, 5, 15, 25 for central birth year c."""
    H = 0.0; out = {}; interp = False
    for a in range(25):
        g = "u1" if a == 0 else "a1_4" if a < 5 else "a5_14" if a < 15 else "a15_24"
        H += rates.loc[c + a, g] / 1e5; interp |= bool(rates.loc[c + a, "interpolated"])
        if a + 1 in (1, 5, 15, 25): out[a + 1] = np.exp(-H)
    return out, interp


def rank_rr(t, parent):
    x = t[t.source_short.str.startswith("NCHS S22") & (t.population == "All races legitimate live births, both sexes")
          & (t.parent == parent) & t.measure.str.startswith("infant deaths per 1,000") & (t.age_span == "0-1")
          & t.table_or_page.str.contains("All incomes")].sort_values("schooling_years_low")
    births = x.n_births_or_cases.str.extract(r"(\d+)")[0].astype(float).to_numpy()
    rr = (x.value / x.value_all_groups).to_numpy()
    edges = np.concatenate([[0], np.cumsum(births) / births.sum()])
    return edges, rr, (rr * births).sum() / births.sum()


def mean_rr(edges, rr, lo, hi):
    ov = np.array([max(0, min(hi, edges[i + 1]) - max(lo, edges[i])) for i in range(len(rr))])
    return float((ov * rr).sum() / ov.sum())


def main():
    t = pd.read_csv("child_return/inputs/task4a_child_mortality_by_parent_schooling_transcribed.csv", comment="#")
    em, rm, chk_m = rank_rr(t, "mother"); ef, rf, chk_f = rank_rr(t, "father")
    rates = national_rates()
    pg = pd.read_csv(O + "parental_groups_by_cohort.csv"); pg = pg[pg.primary == 1]
    tm = pd.read_csv(O + "child_education_by_parental_group.csv"); tm = tm[tm.sex == "all"]
    se = pd.read_csv(O + "survival_by_education.csv").set_index(["cohort", "educ_group", "age"]).survival_ratio_to_cohort_average
    order3 = {"thirds": ["bottom_third", "middle_third", "top_third"]}
    rows = []
    for c in (1920, 1930, 1940, 1950, 1960):
        S, interp = cohort_survival(rates, c)
        for d in ("thirds", "fixed", "father", "mother"):
            g3 = order3.get(d, ["lt_hs", "hs", "any_college"])
            x = pg[(pg.cohort == c) & (pg.group_definition == d)].set_index("parental_group")
            sh = x.share_of_children.reindex(g3); cum = np.concatenate([[0], np.cumsum(sh / sh.sum())])
            RR = {}
            for i, g in enumerate(g3):
                a, b = mean_rr(em, rm, cum[i], cum[i + 1]), mean_rr(ef, rf, cum[i], cum[i + 1])
                RR[g] = dict(m=a, f=b, used={"mother": a, "father": b}.get(d, float(np.sqrt(a * b))))
            norm = sum(sh[g] / sh.sum() * RR[g]["used"] for g in g3)
            for g in x.index:
                P = tm[(tm.cohort == c) & (tm.group_definition == d) & (tm.parental_group == ("unknown" if g == "no_parent_in_household" else g))].set_index("child_educ_group").probability
                rr = RR[g]["used"] / norm if g in RR else np.nan
                def ratio(age, scale=1.0, child_only_infant=False):
                    if g not in RR: return np.nan
                    rs = {k: (RR[k]["used"] / norm) ** scale for k in g3}
                    def Sg(r):
                        return S[1] ** r * (S[age] / S[1]) if (child_only_infant and age > 1) else S[age] ** r
                    avg = sum(sh[k] / sh.sum() * Sg(rs[k]) for k in g3)
                    return Sg(rs[g]) / avg
                r25 = ratio(25)
                for age in (1, 5, 15, 25, 30, 35, 40, 45, 50, 55, 60, 65):
                    flag = []
                    if age <= 25:
                        after = np.nan; main = ratio(age); basis = "4a: 1964-66 infant mortality gradient by parental schooling rank"
                        alt = dict(ratio_no_gradient_after_age_1=ratio(age, child_only_infant=True),
                                   ratio_log_rr_x0_5=ratio(age, .5), ratio_log_rr_x1_5=ratio(age, 1.5))
                        flag.append("relative_risk_assumed_constant_over_ages_0_25")
                        if c != 1960: flag.append("1964_66_gradient_carried_to_earlier_cohort_by_rank")
                        if interp: flag.append("cohort_average_rates_interpolated_between_1950_1960_1970_1980")
                        if c + age <= 1933: flag.append("pre_1933_death_registration_states_only")
                        if g not in RR: flag.append("no_estimate_for_this_group")
                    else:
                        after = float(sum(P.get(k, np.nan) * se[(c, k, age)] for k in EDUCS)) if len(P) else np.nan
                        main = r25 * after if g in RR else np.nan; alt = {}
                        basis = "4b: own-education survival ratios x transition matrix (derived)"
                        flag.append("derived_from_own_education_ratios_and_gss_transition_matrix")
                        if g not in RR: flag.append("birth_to_25_component_missing_use_ratio_from_25")
                    if c == 1940: flag.append("census_shares_from_1950_one_sample_line_parent")
                    if c == 1920: flag.append("census_shares_from_children_still_at_home_at_18_22")
                    rows.append(dict(cohort=c, group_definition=d, parental_group=g, age=age,
                        survival_ratio_to_cohort_average=main, survival_ratio_from_25_only=after,
                        relative_risk_of_death_0_25=rr, relative_risk_mother_gradient=RR.get(g, {}).get("m", np.nan),
                        relative_risk_father_gradient=RR.get(g, {}).get("f", np.nan),
                        cohort_average_survival_birth_to_age_used=S.get(age, np.nan), **alt, component=basis,
                        n_unweighted="", source="NCHS Series 22 No. 14 Tables 2-3 (rank-mapped); NCHS HIST290 and Health US 2017 Table 21 "
                        "(cohort-average death rates); survival_by_education.csv; child_education_by_parental_group.csv",
                        flag=";".join(flag)))
    o = pd.DataFrame(rows)
    num = o.select_dtypes("float").columns; o[num] = o[num].round(5)
    lead = ["cohort", "group_definition", "parental_group", "age"]; tail = ["n_unweighted", "source", "flag"]
    o[lead + [c_ for c_ in o.columns if c_ not in lead + tail] + tail].to_csv(O + "survival_by_parental_group.csv", index=False)
    print("birth-weighted mean RR in source (should be ~1): mother %.3f father %.3f" % (chk_m, chk_f))
    print("cohort-average survival to 1/5/15/25:", {c: {k: round(v, 4) for k, v in cohort_survival(rates, c)[0].items()} for c in (1920, 1930, 1940, 1950, 1960)})
    x = o[(o.group_definition == "thirds") & o.age.isin([1, 25, 65])]
    print(x.pivot_table(index=["cohort", "parental_group"], columns="age", values="survival_ratio_to_cohort_average").round(4).to_string())
    print(o[(o.group_definition == "thirds") & (o.age == 1)].pivot(index="cohort", columns="parental_group", values="relative_risk_of_death_0_25").round(3).to_string())


if __name__ == "__main__":
    main()
