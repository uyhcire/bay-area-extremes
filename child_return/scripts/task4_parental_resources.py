#!/usr/bin/env python3
"""Task 4: parental resources by the child's eventual education (GSS-based, parental income IMPUTED).

Run from the repo root with:   python3 -I child_return/scripts/task4_parental_resources.py

Inputs (all fetched this session; see child_return/notes/task4_parental_resources_methods.md):
  data/raw/child_return/task4/gss_cumulative/GSS_stata/gss7224_r3a.dta   NORC GSS 1972-2024 cumulative, Release 3a
  data/raw/child_return/task4/gssr_2022r2a/gss_all_a12f56b.rda           GSS 1972-2022 R2a (via kjhealy/gssr commit a12f56b)
                                                                         used ONLY for un-top-coded SIBS (R3a caps SIBS at 6)
  child_return/inputs/task4_hsus_income_by_schooling_transcribed.csv     Historical Statistics H 656-661 (transcribed)
  child_return/inputs/task4_usda_*.csv                                   USDA child-expenditure tiers (transcribed)
  data/raw/child_return/task4/census_scores.csv                          OPTIONAL. If present it replaces the HSUS scoring.
        columns: census_year, educ_cat, mean_income [, occ2010] [, n]
        educ_cat in {elem_lt8, elem_8, hs_1to3, hs_4, coll_1to3, coll_4plus}; occ2010 blank = education-only row.

Output: child_return/outputs/parental_resources_by_child_education.csv
"""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyreadstat
import pyreadr

RAW = Path("data/raw/child_return/task4")
INP = Path("child_return/inputs")
OUT = Path("child_return/outputs/parental_resources_by_child_education.csv")
GSS = RAW / "gss_cumulative/GSS_stata/gss7224_r3a.dta"
GSS_OLD = RAW / "gssr_2022r2a/gss_all_a12f56b.rda"
CENSUS = RAW / "census_scores.csv"

COHORTS = {1920: (1918, 1922), 1930: (1928, 1932), 1940: (1938, 1942), 1950: (1948, 1952), 1960: (1958, 1962)}
GROUPS = ["lt_hs", "hs", "some_college", "ba_plus"]
EDCATS = ["elem_lt8", "elem_8", "hs_1to3", "hs_4", "coll_1to3", "coll_4plus"]
# HSUS (year, basis) used to score each cohort. Primary = year nearest the respondent's age 16 (the age GSS
# family-background items refer to) among the years HSUS prints; alt = the previous printed year (sensitivity).
SCORE_PRIMARY = {1920: (1939, "grouped"), 1930: (1946, "grouped"), 1940: (1956, "grouped"),
                 1950: (1966, "grouped"), 1960: (1970, "ungrouped")}
SCORE_ALT = {1920: None, 1930: (1939, "grouped"), 1940: (1949, "grouped"),
             1950: (1961, "grouped"), 1960: (1967, "ungrouped")}
CENSUS_YEAR = {1920: 1940, 1930: 1940, 1940: 1950, 1950: 1960, 1960: 1970}
MIN_CELL = 100
NBOOT = 300
SEED = 20261201


def wmean(x, w):
    m = x.notna() & w.notna()
    return float((x[m] * w[m]).sum() / w[m].sum()) if m.any() else float("nan")


def educ_cat(years):
    """Parent's years of schooling -> HSUS/census schooling class."""
    out = pd.Series(pd.NA, index=years.index, dtype="object")
    out[years <= 7] = "elem_lt8"
    out[years == 8] = "elem_8"
    out[(years >= 9) & (years <= 11)] = "hs_1to3"
    out[years == 12] = "hs_4"
    out[(years >= 13) & (years <= 15)] = "coll_1to3"
    out[years >= 16] = "coll_4plus"
    return out


# ---------------------------------------------------------------- USDA elasticity
def usda_elasticities():
    t = pd.read_csv(INP / "task4_usda_tiers_transcribed.csv", comment="#")
    rows = {}
    for rep, g in t.groupby("report"):
        g = g.set_index("tier")
        li, ui, mi = (g.loc[k, "income_tier_mean"] for k in ("lower", "upper", "middle"))
        le, ue, me = (g.loc[k, "total_expense_0_17"] for k in ("lower", "upper", "middle"))
        rows[f"{rep}_arc_lower_upper"] = math.log(ue / le) / math.log(ui / li)
        rows[f"{rep}_arc_lower_middle"] = math.log(me / le) / math.log(mi / li)
        rows[f"{rep}_arc_middle_upper"] = math.log(ue / me) / math.log(ui / mi)
        x = np.log(g["income_tier_mean"].to_numpy(float)); y = np.log(g["total_expense_0_17"].to_numpy(float))
        rows[f"{rep}_ols_3pt"] = float(np.polyfit(x, y, 1)[0])
    e = pd.read_csv(INP / "task4_usda_edwards1981_transcribed.csv", comment="#")
    for fs, g in e.groupby("family_size"):
        g = g.set_index("cost_level")
        cost = {k: (g.loc[k, "total_cost_min"] + g.loc[k, "total_cost_max"]) / 2 for k in ("low", "moderate")}
        inc = {k: (g.loc[k, "income_lo"] + g.loc[k, "income_hi"]) / 2 for k in ("low", "moderate")}
        rows[f"edwards1981_1960_61CES_crude_{fs}person"] = math.log(cost["moderate"] / cost["low"]) / math.log(inc["moderate"] / inc["low"])
    primary = (rows["crc2015_arc_lower_upper"] + rows["crc2007_arc_lower_upper"]) / 2
    return rows, primary, min(rows.values()), max(rows.values())


# ---------------------------------------------------------------- data
def load():
    cols = ["year", "id", "cohort", "age", "born", "degree", "educ", "paeduc", "maeduc", "paocc10", "pasei10",
            "sibs", "incom16", "family16", "sample", "wtssps"]
    df, _ = pyreadstat.read_dta(str(GSS), usecols=cols, encoding="latin1")
    for c in cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")   # letter-coded missing values -> NaN
    old = pyreadr.read_r(str(GSS_OLD))["gss_all"][["year", "id", "sibs", "cohort", "degree"]]
    old = old.apply(pd.to_numeric, errors="coerce").rename(
        columns={"sibs": "sibs_uncapped", "cohort": "cohort_old", "degree": "degree_old"})
    assert not old.duplicated(["year", "id"]).any() and not df.duplicated(["year", "id"]).any()
    df = df.merge(old, on=["year", "id"], how="left", validate="1:1")
    # merge audit: the un-top-coded value must reproduce the R3a value once capped at 6
    both = df["sibs"].notna() & df["sibs_uncapped"].notna()
    agree = (df.loc[both, "sibs_uncapped"].clip(upper=6) == df.loc[both, "sibs"]).mean()
    m = df["year"] <= 2022
    audit = dict(
        sibs_capped_agreement=float(agree),
        n_r3a_sibs_no_old=int((df["sibs"].notna() & df["sibs_uncapped"].isna() & m).sum()),
        cohort_agreement=float((df.loc[m, "cohort"].fillna(-1) == df.loc[m, "cohort_old"].fillna(-1)).mean()),
        degree_agreement=float((df.loc[m, "degree"].fillna(-1) == df.loc[m, "degree_old"].fillna(-1)).mean()))
    return df, audit


def build_sample(df):
    d = df.copy()
    n0 = len(d)
    d = d[d["born"] == 1]                      # US-born; BORN not asked before 1977 -> 1972-76 drop out
    n1 = len(d)
    d = d[~d["sample"].isin([4, 5, 7])]        # drop 1982/1987 black-oversample cases
    d = d[d["age"] >= 30]
    d["coh"] = pd.NA
    for c, (lo, hi) in COHORTS.items():
        d.loc[(d["cohort"] >= lo) & (d["cohort"] <= hi), "coh"] = c
    d = d[d["coh"].notna() & d["degree"].notna()].copy()
    d["coh"] = d["coh"].astype(int)
    g = pd.Series(pd.NA, index=d.index, dtype="object")
    g[d["degree"] == 0] = "lt_hs"
    g[(d["degree"] == 1)] = "hs"
    g[(d["degree"] == 1) & (d["educ"] >= 13)] = "some_college"
    g[d["degree"] == 2] = "some_college"
    g[d["degree"] >= 3] = "ba_plus"
    d["educ_group"] = g
    d["w"] = d["wtssps"]
    return d, dict(n_all=n0, n_usborn=n1, n_analysis=len(d))


def score(d, table_for):
    """Impute parental income from father's (else mother's) schooling. table_for(cohort) -> dict educ_cat -> income."""
    d["pa_cat"] = educ_cat(d["paeduc"])
    d["ma_cat"] = educ_cat(d["maeduc"])
    inc_f = pd.Series(np.nan, index=d.index); inc_m = pd.Series(np.nan, index=d.index)
    for c in COHORTS:
        tab = table_for(c)
        if tab is None:
            continue
        m = d["coh"] == c
        inc_f[m] = d.loc[m, "pa_cat"].map(tab).astype(float)
        inc_m[m] = d.loc[m, "ma_cat"].map(tab).astype(float)
    return inc_f, inc_m


def hsus_tables():
    h = pd.read_csv(INP / "task4_hsus_income_by_schooling_transcribed.csv", comment="#")
    return {(int(r.year), r.basis): {k: float(getattr(r, k)) for k in EDCATS} for r in h.itertuples()}


def census_scoring(d):
    """Optional scoring from data/raw/child_return/task4/census_scores.csv (education, optionally x OCC2010)."""
    cs = pd.read_csv(CENSUS, comment="#")
    if "occ2010" not in cs.columns:
        cs["occ2010"] = np.nan
    if "n" not in cs.columns:
        cs["n"] = np.inf
    ed = cs[cs["occ2010"].isna()].set_index(["census_year", "educ_cat"])["mean_income"]
    oc = cs[cs["occ2010"].notna() & (cs["n"] >= 30)].set_index(["census_year", "educ_cat", "occ2010"])["mean_income"]
    d["pa_cat"] = educ_cat(d["paeduc"]); d["ma_cat"] = educ_cat(d["maeduc"])
    yr = d["coh"].map(CENSUS_YEAR)
    f_ed = pd.Series([ed.get((y, c), np.nan) for y, c in zip(yr, d["pa_cat"])], index=d.index, dtype=float)
    f_oc = pd.Series([oc.get((y, c, o), np.nan) for y, c, o in zip(yr, d["pa_cat"], d["paocc10"])], index=d.index, dtype=float)
    m_ed = pd.Series([ed.get((y, c), np.nan) for y, c in zip(yr, d["ma_cat"])], index=d.index, dtype=float)
    concept = {int(y): str(g["income_concept"].iloc[0]) if "income_concept" in g else "income" for y, g in cs.groupby("census_year")}
    return f_oc.fillna(f_ed), m_ed, int(f_oc.notna().sum()), concept


# ---------------------------------------------------------------- statistics
def cell_stats(d, e, e_lo, e_hi, fam_factor):
    """Relative quantities by cohort x educ_group. d needs columns y (income), w, coh, educ_group, sibs."""
    rows = []
    for c in COHORTS:
        dc = d[d["coh"] == c]
        ok = dc["y"].notna()
        ybar = wmean(dc.loc[ok, "y"], dc.loc[ok, "w"])
        s = {k: dc["y"] ** v for k, v in (("e", e), ("lo", e_lo), ("hi", e_hi))}
        sadj = s["e"] * dc["kids"].map(lambda k: fam_factor[1] if k == 1 else fam_factor[2] if k == 2 else fam_factor[3] if k >= 3 else np.nan)
        sbar = {k: wmean(v, dc["w"]) for k, v in s.items()}
        sadjbar = wmean(sadj, dc["w"])
        for g in GROUPS:
            m = dc["educ_group"] == g
            rows.append(dict(cohort=c, educ_group=g,
                             rel_inc=wmean(dc.loc[m, "y"], dc.loc[m, "w"]) / ybar,
                             rel_spend=wmean(s["e"][m], dc.loc[m, "w"]) / sbar["e"],
                             rel_spend_lo=wmean(s["lo"][m], dc.loc[m, "w"]) / sbar["lo"],
                             rel_spend_hi=wmean(s["hi"][m], dc.loc[m, "w"]) / sbar["hi"],
                             rel_spend_sibadj=wmean(sadj[m], dc.loc[m, "w"]) / sadjbar))
    return pd.DataFrame(rows).set_index(["cohort", "educ_group"])


def main():
    elas, e, e_lo, e_hi = usda_elasticities()
    print("USDA elasticities of child spending w.r.t. family income:")
    for k, v in elas.items():
        print(f"  {k:45s} {v:.4f}")
    print(f"  PRIMARY (mean of crc2015 & crc2007 lower->upper arc): {e:.4f}   range used for lo/hi: {e_lo:.4f}-{e_hi:.4f}")
    ff = pd.read_csv(INP / "task4_usda_family_size_factors_transcribed.csv", comment="#")
    ff = ff[ff["report"] == "crc2015"].set_index("children_in_family")["per_child_factor"]
    fam_factor = {1: float(ff["1"]), 2: float(ff["2"]), 3: float(ff["3plus"])}

    df, audit = load()
    print("merge audit (un-top-coded SIBS from 1972-2022 R2a):", audit)
    assert audit["sibs_capped_agreement"] > 0.999, "old-release SIBS does not reproduce R3a SIBS"
    d, counts = build_sample(df)
    print("sample counts:", counts)
    d["kids"] = d["sibs"] + 1          # children in family of origin (top-code irrelevant: only 1 / 2 / 3+ used)
    # siblings: un-top-coded value where available (interviews <=2022); 2024 interviews are top-coded -> excluded
    d["sibs_use"] = d["sibs_uncapped"].where(d["year"] <= 2022)

    hs = hsus_tables()
    use_census = CENSUS.exists()
    # published-table (HSUS) scoring is always computed; it is the primary only when no census table is supplied
    inc_f_h, inc_m_h = score(d, lambda c: hs[SCORE_PRIMARY[c]])
    inc_f_alt, inc_m_alt = score(d, lambda c: hs[SCORE_ALT[c]] if SCORE_ALT[c] else None)
    hsus_label = {c: f"HSUS {SCORE_PRIMARY[c][0]} ({SCORE_PRIMARY[c][1]})" for c in COHORTS}
    if use_census:
        inc_f, inc_m, n_occ, concept = census_scoring(d)
        score_src = ("IPUMS USA 1% census samples 1940-1970, fathers = men 30-54 with own child in household, mean income by schooling class "
                     "(data/raw/child_return/task4/census_scores.csv built by child_return/scripts/05_census_scores_and_wages.py; "
                     f"{n_occ} fathers scored on schooling x occupation)")
        score_label = {c: f"census {CENSUS_YEAR[c]} {concept.get(CENSUS_YEAR[c], '')}" for c in COHORTS}
    else:
        inc_f, inc_m = inc_f_h, inc_m_h
        score_src = "HSUS-1970 H656-661 mean income of males 25+ by years of school"
        score_label = hsus_label
    d["y_father"] = inc_f
    d["from_mother"] = inc_f.isna() & inc_m.notna()
    d["y"] = inc_f.fillna(inc_m)        # father's schooling; mother's (on the SAME male schedule) when father's is missing

    main_stats = cell_stats(d, e, e_lo, e_hi, fam_factor)
    d_f = d.copy(); d_f["y"] = d_f["y_father"]
    fo = cell_stats(d_f, e, e_lo, e_hi, fam_factor)["rel_inc"]
    d_a = d.copy(); d_a["y"] = inc_f_alt.fillna(inc_m_alt)
    alt = cell_stats(d_a, e, e_lo, e_hi, fam_factor)["rel_inc"]
    d_h = d.copy(); d_h["y"] = inc_f_h.fillna(inc_m_h)
    pub = cell_stats(d_h, e, e_lo, e_hi, fam_factor)

    # bootstrap SEs (respondents resampled within cohort; ignores PSU clustering -> SEs are lower bounds)
    rng = np.random.default_rng(SEED)
    boots = []
    for _ in range(NBOOT):
        parts = []
        for c in COHORTS:
            dc = d[d["coh"] == c]
            parts.append(dc.iloc[rng.integers(0, len(dc), len(dc))])
        b = pd.concat(parts)
        st = cell_stats(b, e, e_lo, e_hi, fam_factor)[["rel_inc", "rel_spend"]]
        st["sibs"] = b.groupby(["coh", "educ_group"]).apply(lambda x: wmean(x["sibs_use"], x["w"]), include_groups=False).reindex(st.index)
        boots.append(st)
    boots = pd.concat(boots, keys=range(NBOOT))
    se = boots.groupby(level=[1, 2]).std()

    rows = []
    for c in COHORTS:
        dc = d[d["coh"] == c]
        tot_w = dc["w"].sum()
        i16 = dc["incom16"].where(dc["incom16"].between(1, 5))
        i16bar = wmean(i16, dc["w"]); seibar = wmean(dc["pasei10"], dc["w"])
        for g in GROUPS:
            x = dc[dc["educ_group"] == g]
            n = len(x); n_sc = int(x["y"].notna().sum()); n_sib = int(x["sibs_use"].notna().sum())
            xi = i16[x.index]
            flags = []
            if n < MIN_CELL:
                flags.append(f"CELL<{MIN_CELL} (n={n})")
            if n_sc < MIN_CELL:
                flags.append(f"scored n<{MIN_CELL} (n_scored={n_sc})")
            if n_sib < MIN_CELL:
                flags.append(f"siblings n<{MIN_CELL} (n_sibs={n_sib})")
            flags.append("parental income IMPUTED from parent schooling (not observed)")
            if not use_census and c == 1920:
                flags.append("scored on 1939 WAGE income of wage earners only (excludes farm/self-employment income; single figure for all elementary schooling); scoring year is after childhood")
            if not use_census and c == 1960:
                flags.append("scored on 1970 (child age ~10), last year in HSUS table")
            if use_census and c in (1920, 1930):
                flags.append("scored on 1939 WAGE AND SALARY income only (1940 census has no other income amounts); farm and self-employed fathers "
                             "enter the class means with little or no income, and no family income is available"
                             + ("; scoring year is after childhood (age ~19)" if c == 1920 else ""))
            if use_census and c == 1960:
                flags.append("scored on 1970 census (1969 income, child age ~9)")
            st = main_stats.loc[(c, g)]
            rows.append(dict(
                cohort=c, educ_group=g,
                relative_parental_income=round(st["rel_inc"], 4),
                relative_child_spending=round(st["rel_spend"], 4),
                mean_siblings=round(wmean(x["sibs_use"], x["w"]), 3),
                n_unweighted=n,
                source=("GSS 1972-2024 cumulative R3a (NORC, gss.norc.org/content/dam/gss/get-the-data/documents/stata/GSS_stata.zip), interviews 1977-2024, "
                        "US-born, age 30+; parental income scored with " + score_src +
                        ("; comparison columns *_published_table use HSUS-1970 H656-661" if use_census else "") +
                        " (www2.census.gov/library/publications/1975/compendia/hist_stats_colonial-1970/hist_stats_colonial-1970p1-chH.pdf p.381)" +
                        "; spending elasticity from USDA Expenditures on Children by Families 2015 & 2007, Table 1; "
                        "siblings from GSS SIBS un-top-coded in 1972-2022 R2a (github.com/kjhealy/gssr commit a12f56b), interviews 1977-2022"),
                method=(f"IMPUTED: father's years of school (mother's if father's missing) scored with {score_label[c]} mean income by schooling class; "
                        "group weighted mean / cohort weighted mean (WTSSPS). Spending: individual score^elasticity, group mean / cohort mean."),
                elasticity_used=round(e, 4),
                flag="; ".join(flags),
                se_relative_parental_income=round(se.loc[(c, g), "rel_inc"], 4),
                se_relative_child_spending=round(se.loc[(c, g), "rel_spend"], 4),
                se_mean_siblings=round(se.loc[(c, g), "sibs"], 3),
                n_scored=n_sc,
                n_scored_from_mother=int(x["from_mother"].sum()),
                n_siblings=n_sib,
                share_6plus_siblings=round(wmean((x["sibs_use"] >= 6).astype(float).where(x["sibs_use"].notna()), x["w"]), 4),
                weighted_share_of_cohort=round(x["w"].sum() / tot_w, 4),
                score_table=score_label[c],
                relative_parental_income_father_only=round(fo.loc[(c, g)], 4),
                relative_parental_income_published_table=round(pub.loc[(c, g), "rel_inc"], 4),
                relative_child_spending_published_table=round(pub.loc[(c, g), "rel_spend"], 4),
                published_score_table=hsus_label[c] + " mean income of all males 25+",
                relative_parental_income_published_table_alt_year=(round(alt.loc[(c, g)], 4) if pd.notna(alt.loc[(c, g)]) else ""),
                published_alt_score_table=("" if not SCORE_ALT[c] else f"HSUS {SCORE_ALT[c][0]} ({SCORE_ALT[c][1]})"),
                relative_child_spending_elasticity_lo=round(st["rel_spend_lo"], 4),
                relative_child_spending_elasticity_hi=round(st["rel_spend_hi"], 4),
                elasticity_lo=round(e_lo, 4), elasticity_hi=round(e_hi, 4),
                relative_child_spending_family_size_adj=round(st["rel_spend_sibadj"], 4),
                crosscheck_incom16_mean_1to5=round(wmean(xi, x["w"]), 3),
                crosscheck_incom16_relative=round(wmean(xi, x["w"]) / i16bar, 4),
                crosscheck_incom16_share_below_avg=round(wmean((xi <= 2).astype(float).where(xi.notna()), x["w"]), 4),
                n_incom16=int(xi.notna().sum()),
                crosscheck_father_sei10_relative=round(wmean(x["pasei10"], x["w"]) / seibar, 4),
                n_father_sei10=int(x["pasei10"].notna().sum()),
            ))
    out = pd.DataFrame(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT, index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
    print(out[["cohort", "educ_group", "relative_parental_income", "se_relative_parental_income", "relative_child_spending",
               "mean_siblings", "n_unweighted", "n_scored", "n_scored_from_mother", "n_siblings",
               "relative_parental_income_father_only", "relative_parental_income_published_table", "relative_child_spending_published_table",
               "relative_child_spending_family_size_adj", "crosscheck_incom16_relative",
               "crosscheck_incom16_share_below_avg", "crosscheck_father_sei10_relative", "weighted_share_of_cohort"]].to_string(index=False))
    print("interview-year range by cohort:\n", d.groupby("coh")["year"].agg(["min", "max", "count"]))
    print("age range by cohort:\n", d.groupby("coh")["age"].agg(["min", "median", "max"]))
    print(f"wrote {OUT}")


if __name__ == "__main__":
    sys.exit(main())
