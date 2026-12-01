#!/usr/bin/env python3
"""Task 3 step 2: survival-from-25 ratios by education for the 1920-1960 cohorts.

Run:  python3 -I child_return/scripts/task3_02_survival_by_education.py
Inputs
  data/raw/child_return/task3/derived/persons_25plus.csv.gz   (step 1; NHIS 1986-2018 + LMF to 2019)
  data/raw/child_return/task3/hus/h17_021.xlsx                (Health, United States 2017, Table 21)
  child_return/scripts/task3_published_inputs.csv             (NLMS 1979-85 ratios transcribed from
                                                               Preston & Taubman 1994 Table 8-2)
Outputs
  child_return/outputs/survival_by_education.csv
  child_return/outputs/task3_qa_cells.csv            (cohort x sex x educ x age cells)
  child_return/outputs/task3_qa_level_check.csv      (NHIS all-education rates vs national rates)
See child_return/notes/task3_mortality_methods.md for every judgment call.
"""
import os, csv, math
import numpy as np, pandas as pd, openpyxl

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
RAW = os.path.join(ROOT, "data", "raw", "child_return", "task3")
OUTD = os.path.join(HERE, "..", "outputs")

COHORTS = [1920, 1930, 1940, 1950, 1960]
GROUPS = ["lt_hs", "hs", "some_college", "ba_plus"]
AGES = np.arange(25, 65)            # single ages 25..64
TARGETS = list(range(30, 70, 5))    # 30..65
W_MALE = 0.512                      # share male (at birth; applied at age 25, see notes)
LAST_OBS_YEAR = 2019
BANDS = [(25, 34), (35, 44), (45, 54), (55, 64)]

SRC_NHIS = ("computed from NHIS 1986-2018 public-use person files (https://ftp.cdc.gov/pub/Health_Statistics/NCHS/Datasets/NHIS/) "
            "linked to NCHS public-use Linked Mortality Files, follow-up to 2019-12-31 "
            "(https://ftp.cdc.gov/pub/Health_Statistics/NCHS/datalinkage/linked_mortality/)")
SRC_NLMS = ("NLMS 1979-85 actual/expected death ratios, whites 25-64, transcribed from Preston & Taubman 1994 "
            "Table 8-2 p.286 (https://nap.nationalacademies.org/books/4553/gif/286.gif), re-based to cohort education mix from NHIS 1986-96")
SRC_HUS = ("baseline death rates by sex/age: Health, United States 2017 Table 21 "
           "(https://ftp.cdc.gov/pub/Health_Statistics/NCHS/Publications/Health_US/hus17tables/table021.xlsx)")

def own_age_range(c):
    """single ages for which the cohort's own NHIS-LMF experience is used (inclusive)."""
    a0 = max(25, 1985 - c)
    a1 = min(64, LAST_OBS_YEAR - (c + 2) - 1)
    return a0, a1

# ---------------------------------------------------------------- national rates
def load_hus():
    wb = openpyxl.load_workbook(os.path.join(RAW, "hus", "h17_021.xlsx"), read_only=True)
    rows = list(wb.worksheets[0].iter_rows(values_only=True))
    hdr = next(r for r in rows if r[0] and str(r[0]).startswith("Sex, race"))
    years = [(j, int(str(v)[:4])) for j, v in enumerate(hdr) if j > 0 and v is not None and str(v)[:4].isdigit()]
    out = {}
    sex = None
    for r in rows:
        lab = str(r[0]).strip() if r[0] else ""
        if lab in ("Male", "Female", "All persons"):
            sex = {"Male": 1, "Female": 2, "All persons": 0}[lab]; continue
        if lab.startswith("White male"):
            break
        if sex in (1, 2):
            for lo in (25, 35, 45, 55):
                if lab.startswith(f"{lo}–{lo+9} years"):
                    out[(sex, lo)] = {y: float(r[j]) / 1e5 for j, y in years if isinstance(r[j], (int, float))}
    assert len(out) == 8, out.keys()
    return out

def nat_rate(hus, sex, age, year):
    d = hus[(sex, 25 + 10 * ((age - 25) // 10))]
    ys = sorted(d)
    if year <= ys[0]:
        return d[ys[0]]
    if year >= ys[-1]:
        return d[ys[-1]]
    if year in d:
        return d[year]
    lo = max(y for y in ys if y < year); hi = min(y for y in ys if y > year)
    return d[lo] + (d[hi] - d[lo]) * (year - lo) / (hi - lo)

# ---------------------------------------------------------------- microdata cells
def build_cells(df):
    """returns dict[(cohort, sex, educ)] -> dict of arrays over AGES; educ in GROUPS+['unk','all']"""
    cells = {}
    b = df.birth_date.values; t0 = df.t_int.values; t1 = df.t_exit.values
    a_in = t0 - b; a_out = t1 - b
    df = df.assign(a_in=a_in, a_out=a_out)
    for (c, s, e), g in df.groupby(["cohort", "sex", "educ"]):
        ai = g.a_in.values; ao = g.a_out.values; w = g.weight.values; dead = g.dead.values
        D = np.zeros(len(AGES)); E = np.zeros(len(AGES)); Dw = np.zeros(len(AGES)); Ew = np.zeros(len(AGES))
        for k, x in enumerate(AGES):
            ex = np.clip(np.minimum(ao, x + 1) - np.maximum(ai, x), 0, None)
            dd = (dead == 1) & (ao >= x) & (ao < x + 1)
            E[k] = ex.sum(); Ew[k] = (ex * w).sum(); D[k] = dd.sum(); Dw[k] = (dd * w).sum()
        cells[(c, s, e)] = dict(D=D, E=E, Dw=Dw, Ew=Ew, a_in=ai, a_out=ao)
    for c in COHORTS:
        for s in (1, 2):
            parts = [cells[(c, s, e)] for e in GROUPS + ["unk"] if (c, s, e) in cells]
            cells[(c, s, "all")] = {k: sum(p[k] for p in parts) for k in ("D", "E", "Dw", "Ew")}
            cells[(c, s, "all")]["a_in"] = np.concatenate([p["a_in"] for p in parts])
            cells[(c, s, "all")]["a_out"] = np.concatenate([p["a_out"] for p in parts])
    return cells

def n_persons(cell, lo, hi):
    """persons contributing any exposure in exact-age interval [lo, hi)"""
    if hi <= lo:
        return 0
    return int(((cell["a_in"] < hi) & (cell["a_out"] > lo)).sum())

# ---------------------------------------------------------------- main
def main():
    df = pd.read_csv(os.path.join(RAW, "derived", "persons_25plus.csv.gz"))
    df["educ"] = df.educ.fillna("unk")
    df["cohort"] = np.nan
    for c in COHORTS:
        df.loc[(df.birth_year >= c - 2) & (df.birth_year <= c + 2), "cohort"] = c
    df = df[df.cohort.notna() & df.sex.isin([1, 2])].copy()
    df["cohort"] = df.cohort.astype(int)
    hus = load_hus()

    # ---- cohort education mix in NLMS categories (NHIS 1986-96, years of schooling), by sex
    pub = pd.read_csv(os.path.join(HERE, "task3_published_inputs.csv"))
    cat_bounds = {"0-4": (0, 4), "5-7": (5, 7), "8": (8, 8), "9-11": (9, 11), "12": (12, 12),
                  "13-15": (13, 15), "16": (16, 16), "17+": (17, 18)}
    cat_group = {"0-4": "lt_hs", "5-7": "lt_hs", "8": "lt_hs", "9-11": "lt_hs", "12": "hs",
                 "13-15": "some_college", "16": "ba_plus", "17+": "ba_plus"}
    d8 = df[(df.svy_year <= 1996) & df.educ_years.notna()].copy()
    d8["cat"] = None
    for k, (lo, hi) in cat_bounds.items():
        d8.loc[(d8.educ_years >= lo) & (d8.educ_years <= hi), "cat"] = k
    rr_pub = {}      # (cohort, sexcode, group) -> hazard ratio relative to cohort average
    mix_rows = []
    for c in COHORTS:
        for s, sname in ((1, "male"), (2, "female")):
            sub = d8[(d8.cohort == c) & (d8.sex == s)]
            sh = sub.groupby("cat").weight.sum(); sh = sh / sh.sum()
            R = {r.educ_years: r.ratio_actual_to_expected_x100 / 100.0
                 for r in pub[pub.sex == sname].itertuples()}
            avg = sum(sh.get(k, 0.0) * R[k] for k in R)       # cohort-mix average of NLMS ratios
            for g in GROUPS:
                ks = [k for k in R if cat_group[k] == g]
                wsum = sum(sh.get(k, 0.0) for k in ks)
                rr_pub[(c, s, g)] = sum(sh.get(k, 0.0) * R[k] for k in ks) / wsum / avg
            for k in R:
                mix_rows.append([c, sname, k, round(float(sh.get(k, 0.0)), 4), R[k], round(avg, 4), len(sub)])
    with open(os.path.join(OUTD, "task3_qa_cohort_educ_mix.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["cohort", "sex", "educ_years_cat", "weighted_share_nhis_1986_96",
                                       "nlms_ratio", "cohort_mix_average_of_nlms_ratios", "n_persons_unweighted"])
        w.writerows(mix_rows)

    cells = build_cells(df)

    # ---- per cohort/sex/group single-age hazards: raw, smoothed, plus bookkeeping
    def hazards(c, s, g):
        """returns (m_g_raw[40], m_g_smooth[40], m_all[40], kind[40]) ; kind: 'pub','own','borrow'"""
        a0, a1 = own_age_range(c)
        m_raw = np.zeros(40); m_sm = np.zeros(40); m_all = np.zeros(40); kind = []
        for k, x in enumerate(AGES):
            if x < a0:                                    # before NHIS-LMF window: published RR x national rate
                base = nat_rate(hus, s, x, c + x)
                rr = 1.0 if g == "all" else rr_pub[(c, s, g)]
                m_all[k] = base; m_raw[k] = m_sm[k] = rr * base; kind.append("pub")
            else:
                src_c = c if x <= a1 else c - 10          # after the window: borrow previous cohort
                ca = cells[(src_c, s, "all")]; cg = cells[(src_c, s, g)]
                m_all[k] = ca["Dw"][k] / ca["Ew"][k]
                m_raw[k] = cg["Dw"][k] / cg["Ew"][k] if cg["Ew"][k] > 0 else np.nan
                kind.append("own" if x <= a1 else "borrow")
        # smoothed: one SMR per 10-year band over the non-published ages
        for lo, hi in BANDS:
            for kd in ("own", "borrow"):
                idx = [k for k, x in enumerate(AGES) if lo <= x <= hi and kind[k] == kd]
                if not idx:
                    continue
                src_c = c if kd == "own" else c - 10
                ca = cells[(src_c, s, "all")]; cg = cells[(src_c, s, g)]
                obs = cg["Dw"][idx].sum()
                exp = ((ca["Dw"][idx] / ca["Ew"][idx]) * cg["Ew"][idx]).sum()
                smr = obs / exp if exp > 0 else np.nan
                for k in idx:
                    m_sm[k] = smr * m_all[k]
        return m_raw, m_sm, m_all, kind

    out_rows = []; qa_rows = []
    for c in COHORTS:
        a0, a1 = own_age_range(c)
        H = {}
        for s in (1, 2):
            for g in GROUPS + ["all"]:
                H[(s, g)] = hazards(c, s, g)
        for s in (1, 2):
            for g in GROUPS:
                if True:
                    for k, x in enumerate(AGES):
                        kd = H[(s, g)][3][k]
                        cc = cells[(c if kd != "borrow" else c - 10, s, g)]
                        qa_rows.append([c, s, g, int(x), kd,
                                        "" if kd == "pub" else int(cc["D"][k]),
                                        "" if kd == "pub" else round(cc["E"][k], 1),
                                        f"{H[(s,g)][0][k]:.6f}", f"{H[(s,g)][1][k]:.6f}", f"{H[(s,'all')][2][k]:.6f}"])
        wts = {1: W_MALE, 2: 1 - W_MALE}
        for g in GROUPS:
            for x in TARGETS:
                n = x - 25
                def surv(s, gg, which):
                    return math.exp(-np.sum(H[(s, gg)][which][:n]))
                S_all = {s: surv(s, "all", 2) for s in (1, 2)}
                S_raw = {s: surv(s, g, 0) for s in (1, 2)}
                S_sm = {s: surv(s, g, 1) for s in (1, 2)}
                comb = lambda S: sum(wts[s] * S[s] for s in (1, 2))
                ratio_raw = comb(S_raw) / comb(S_all); ratio_sm = comb(S_sm) / comb(S_all)
                # ---- bookkeeping
                kinds = H[(1, g)][3][:n]
                own_hi = min(x, a1 + 1); n_d = 0; n_p = 0; n_d_b = 0; n_p_b = 0
                for s in (1, 2):
                    if own_hi > a0:
                        cg = cells[(c, s, g)]
                        n_d += int(cg["D"][(AGES >= a0) & (AGES < own_hi)].sum()); n_p += n_persons(cg, a0, own_hi)
                    if x > a1 + 1:
                        cb = cells[(c - 10, s, g)]
                        n_d_b += int(cb["D"][(AGES > a1) & (AGES < x)].sum()); n_p_b += n_persons(cb, a1 + 1, x)
                parts = []; flags = []; srcs = []
                pub_hi = min(x, a0)
                if pub_hi > 25:
                    parts.append(f"ages 25-{pub_hi-1}: NLMS 1979-85 education ratios (constant) applied to national "
                                 f"death rates of calendar years {c+25}-{c+pub_hi-1}")
                    srcs += [SRC_NLMS, SRC_HUS]
                    flags.append("pre1986_ages_use_published_NLMS_1979_85_ratio")
                    if c + 25 < 1950:
                        flags.append("national_rates_before_1950_set_to_1950")
                if own_hi > a0:
                    parts.append(f"ages {a0}-{own_hi-1}: own-cohort NHIS-LMF deaths in {max(1986, c-2+a0)}-{min(2019, c+2+own_hi)}")
                    srcs.append(SRC_NHIS)
                if x > a1 + 1:
                    parts.append(f"ages {a1+1}-{x-1}: not yet observed for this cohort; hazards of the {c-10} cohort at the same ages "
                                 f"(NHIS-LMF deaths in {c-10-2+a1+1}-{min(2019, c-10+2+x)})")
                    flags.append(f"ages_{a1+1}plus_borrowed_from_{c-10}_cohort")
                if own_hi <= a0 and x <= a1 + 1:
                    flags.append("published_only_no_microdata")
                elif (n_d + n_d_b) < 100:
                    flags.append("lt100_deaths")
                if own_hi > a0 and n_p < 100:
                    flags.append("lt100_persons")
                out_rows.append([c, g, x, f"{ratio_raw:.5f}", " + ".join(dict.fromkeys(srcs)),
                                 f"{ratio_sm:.5f}",
                                 f"{W_MALE*100:.1f}% male / {100-W_MALE*100:.1f}% female fixed weights at age 25",
                                 f"{S_raw[1]/S_all[1]:.5f}", f"{S_raw[2]/S_all[2]:.5f}",
                                 n_d + n_d_b if (own_hi > a0 or x > a1 + 1) else "",
                                 n_p + n_p_b if (own_hi > a0 or x > a1 + 1) else "",
                                 n_d_b if x > a1 + 1 else 0,
                                 f"{comb(S_all):.5f}", f"{S_all[1]:.5f}", f"{S_all[2]:.5f}",
                                 "; ".join(parts), "; ".join(flags)])

    with open(os.path.join(OUTD, "survival_by_education.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cohort", "educ_group", "age", "survival_ratio_to_cohort_average", "source",
                    "survival_ratio_smoothed", "sex_combination", "ratio_male", "ratio_female",
                    "n_deaths_unweighted", "n_persons_unweighted", "n_deaths_borrowed_cohort",
                    "all_educ_survival_25_to_age_used", "all_educ_survival_male", "all_educ_survival_female",
                    "period_years_used", "flag"])
        w.writerows(out_rows)
    with open(os.path.join(OUTD, "task3_qa_cells.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cohort", "sex", "educ_group", "age", "hazard_source", "deaths_unweighted", "person_years_unweighted",
                    "hazard_raw", "hazard_smoothed", "hazard_all_educ"])
        w.writerows(qa_rows)

    # ---- level check: NHIS all-education weighted rates vs national rates on the cohort diagonal
    lv = []
    for c in COHORTS:
        a0, a1 = own_age_range(c)
        for s in (1, 2):
            ca = cells[(c, s, "all")]
            for lo, hi in BANDS:
                idx = [k for k, x in enumerate(AGES) if lo <= x <= hi and a0 <= x <= a1]
                if not idx:
                    continue
                nh = ca["Dw"][idx].sum() / ca["Ew"][idx].sum()
                # exposure-weighted national rate on the same ages / years
                nat = sum(nat_rate(hus, s, AGES[k], c + AGES[k]) * ca["Ew"][k] for k in idx) / ca["Ew"][idx].sum()
                lv.append([c, s, f"{AGES[idx[0]]}-{AGES[idx[-1]]}", int(ca["D"][idx].sum()), round(ca["E"][idx].sum()),
                           f"{nh*1e5:.1f}", f"{nat*1e5:.1f}", f"{nh/nat:.3f}"])
    with open(os.path.join(OUTD, "task3_qa_level_check.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cohort", "sex", "ages", "nhis_deaths_unweighted", "nhis_person_years_unweighted",
                    "nhis_all_educ_rate_per_100k", "national_rate_per_100k_HUS2017_T21", "ratio_nhis_to_national"])
        w.writerows(lv)

if __name__ == "__main__":
    main()
