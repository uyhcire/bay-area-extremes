"""Why do Bay Area graduates have HIGHER unemployment and SLOWER exits than graduates nationally,
despite faster pay growth?  Composition / measurement checks from the CPS basic monthly microdata.

  python3 -I analysis/bay_area_puzzle_build.py     # once: extended extracts -> data/raw/cps_basic_ext/ (git-ignored)
  python3 -I analysis/bay_area_puzzle_cps.py       # -> analysis/output/bay_area_puzzle_*.csv (+ prints)

Universe: ages 18-64, bachelor's or more (PEEDUCA >= 43) unless stated. Bay Area = GTCBSA in
{41860, 41940, 42220, 46700, 34900}.  Weights: PWCMPWGT (labour force), PWORWGT (earnings, outgoing rotations).
"exit" = share of the unemployed with PRUNEDUR <= 4 weeks (the proxy used in bay_area_graduates.py).
Standard errors: Taylor-linearised ratio estimator clustered on household (HRHHID+HRHHID2), which absorbs the
repeated monthly interviews of the same people; medians use a household-cluster bootstrap. They ignore the CPS
stratification and composite weighting, so treat them as rough.

Sections (each writes analysis/output/bay_area_puzzle_<name>.csv):
  0 sanity      reproduce the period table of bay_area_graduates.py
  1 who         composition of unemployed graduates; LF share / u / exit within each group; durations
  2 reweight    national graduates reweighted to the Bay Area mix: u and exit gaps before/after
  3 inflow      newly unemployed (<5 wks) as a share of the labour force, by reason; matched month-to-month flows
  4 metros      comparison CBSAs, rest of California, rest of US; top-30 CBSA cross-section and correlations
  5 pay         raw / composition-fixed medians, p25/p75, top-code diagnostics, threshold shares by year
  6 other       participation, part-time for economic reasons, self-employment, age/nativity mix, non-graduates
"""
import glob, os, sys
import numpy as np, pandas as pd

RAW, OUT = "data/raw/cps_basic_ext", "analysis/output"
BAY = [41860, 41940, 42220, 46700, 34900]
METROS = {"new_york": [35620], "boston": [14460, 71650], "seattle": [42660], "washington_dc": [47900],
          "los_angeles": [31080, 31100], "san_diego": [41740], "austin": [12420], "chicago": [16980]}
PERIODS = ["2010-11", "2012-15", "2016-19", "2020-21", "2022-23", "2024-26"]
PMID = {"2010-11": 2010.5, "2012-15": 2013.5, "2016-19": 2017.5, "2020-21": 2020.5, "2022-23": 2022.5, "2024-26": 2025.0}
CAP = 2884.61
rng = np.random.default_rng(20261225)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 400)


# ----------------------------------------------------------------------------------------------- helpers
def load():
    fs = sorted(glob.glob(f"{RAW}/*.parquet"))
    def one(f):
        x = pd.read_parquet(f).rename(columns={"hryear4": "year", "hrmonth": "month"})
        for c in x:
            if c not in ("hrhhid", "ernwa", "pworwgt", "pwcmpwgt", "gtcbsa", "year", "hrhhid2"):
                x[c] = x[c].astype("int16")
        x["ernwa"] = x.ernwa.astype("int32"); x["pworwgt"] = x.pworwgt.astype("int32")
        return x
    d = pd.concat([one(f) for f in fs], ignore_index=True)
    d["ym"] = (d.year * 12 + d.month - 1).astype("int32")
    # first month in sample; rotation groups entering from May 2025 come from the new 2020-census-based sample design
    d["new_design"] = (d.ym - np.where(d.hrmis <= 4, d.hrmis - 1, d.hrmis + 7)) >= 2025 * 12 + 4
    d["per"] = pd.cut(d.year, [2009, 2011, 2015, 2019, 2021, 2023, 2026], labels=PERIODS)
    d["hh"] = pd.factorize(d.hrhhid * 100003 + d.hrhhid2)[0].astype("int32")     # int64 wrap-around = harmless hash
    d["w"] = d.pwcmpwgt / 1e4
    d = d.drop(columns=["pwcmpwgt"])
    d["emp"] = d.pemlr.isin([1, 2]); d["un"] = d.pemlr.isin([3, 4]); d["lf"] = d.emp | d.un
    d["short"] = d.un & d.prunedur.between(0, 4)
    d["long27"] = d.un & (d.prunedur >= 27)
    d["grad"] = d.peeduca >= 43
    d["adv"] = d.peeduca >= 44
    d["bay"] = d.gtcbsa.isin(BAY)
    d["age5"] = pd.cut(d.prtage, [17, 24, 29, 39, 49, 64], labels=["18-24", "25-29", "30-39", "40-49", "50-64"])
    d["nat3"] = pd.Categorical.from_codes(np.select([d.prcitshp <= 3, d.prcitshp == 4], [0, 1], 2), ["native", "naturalized", "noncitizen"])
    d["sex"] = pd.Categorical.from_codes((d.pesex != 1).astype("int8"), ["men", "women"])
    d["edu4"] = pd.Categorical.from_codes(np.select([d.peeduca < 39, d.peeduca == 39, d.peeduca < 43], [0, 1, 2], 3),
                                          ["1 <HS", "2 HS", "3 some college/AA", "4 BA+"])
    return d


def ratio(num, den, hh):
    """Weighted ratio sum(num)/sum(den) (inputs already multiplied by the weight) with household-clustered SE."""
    num = np.asarray(num, float); den = np.asarray(den, float)
    D = den.sum()
    if D <= 0:
        return np.nan, np.nan
    R = num.sum() / D
    codes = pd.factorize(np.asarray(hh))[0]
    zc = np.bincount(codes, (num - R * den) / D)
    G = len(zc)
    return R, float(np.sqrt(G / max(G - 1, 1) * (zc ** 2).sum()))


def wq(x, w, q=0.5):
    """Weighted quantile, same convention as bay_area_graduates.wmedian."""
    x = np.asarray(x, float); w = np.asarray(w, float)
    if len(x) == 0:
        return np.nan
    k = np.argsort(x, kind="stable"); c = np.cumsum(w[k])
    return float(x[k][min(np.searchsorted(c, c[-1] * q), len(x) - 1)])


def cell_ids(x, keys):
    """integer cell id for every row of x (dtype-agnostic)."""
    return x.groupby(keys, observed=True).ngroup().values


def rw_to_target(cell, w, target):
    """Weights that give the non-target rows the target rows' cell distribution. Returns (weights for ~target, coverage %)."""
    K = cell.max() + 1
    st = np.bincount(cell[target], w[target], K); sn = np.bincount(cell[~target], w[~target], K)
    f = np.divide(st / st.sum(), sn / sn.sum(), out=np.zeros(K), where=sn > 0)
    return w[~target] * f[cell[~target]], 100 * st[sn > 0].sum() / st.sum()


def areas(d):
    """name -> boolean mask."""
    a = {"bay_area": d.bay, "us": pd.Series(True, index=d.index), "us_excl_bay": ~d.bay,
         "rest_of_california": (d.gestfips == 6) & ~d.bay, "rest_of_us_non_ca": d.gestfips != 6}
    for k, v in METROS.items():
        a[k] = d.gtcbsa.isin(v)
    return a


def lf_stats(g):
    r = {"n_lf": int(g.lf.sum()), "n_unemp": int(g.un.sum()), "n_short": int(g.short.sum())}
    for name, num, den, sc in [("u", g.un, g.lf, 100), ("exit", g.short, g.un, 100), ("long27", g.long27, g.un, 100),
                               ("inflow", g.short, g.lf, 100), ("stock5plus", g.un & ~g.short, g.lf, 100)]:
        e, s = ratio(g.w * num, g.w * den, g.hh)
        r[name] = sc * e; r[name + "_se"] = sc * s
    u = g[g.un]
    r["dur_median_wks"] = wq(u.prunedur, u.w); r["dur_mean_wks"] = float(np.average(u.prunedur, weights=u.w)) if len(u) else np.nan
    return r


def save(df, name):
    df.to_csv(f"{OUT}/bay_area_puzzle_{name}.csv", index=False)
    return df


def org_sample(d):
    ok = (d.grad & (d.prerelg == 1) & d.emp & d.peio1cow.between(1, 5) & (d.ernwa > 0) & (d.pworwgt > 0)
          & (d.pehrusl1 >= 35))
    o = d[ok].copy()
    o["wk"] = o.ernwa / 100
    o["ow"] = o.pworwgt / 1e4
    o["imputed"] = o.prwernal == 1
    o["sex"] = o.sex.astype(str); o["nat3"] = o.nat3.astype(str); o["per"] = o.per.astype(str)
    o["age3"] = pd.cut(o.prtage, [17, 29, 44, 64], labels=["18-29", "30-44", "45-64"]).astype(str)
    o["occ5"] = np.select([o.prdtocc1 == 1, o.prdtocc1 == 2, o.prdtocc1.isin([3, 4]), o.prdtocc1.between(5, 10)],
                          ["management", "business_finance", "computer_engineering", "other_professional"], "other")
    return o


# ----------------------------------------------------------------------------------------------- 0 sanity
def sec0(g, o):
    rows = []
    for an in ["bay_area", "us"]:
        m = areas(g)[an]; mo = areas(o)[an] & ~o.imputed
        prev = None
        for p in PERIODS:
            r = {"area": an, "period": p} | lf_stats(g[m & (g.per == p)])
            e = o[mo & (o.per == p)]
            r["n_wage"] = len(e); r["wk_med"] = wq(e.wk, e.ow)
            r["pct_at_old_cap"] = 100 * e.ow[e.wk >= CAP].sum() / e.ow.sum()
            r["wk_growth_pct_yr"] = 100 * np.log(r["wk_med"] / prev[0]) / (PMID[p] - prev[1]) if prev else np.nan
            prev = (r["wk_med"], PMID[p]); rows.append(r)
    t = save(pd.DataFrame(rows), "0_sanity")
    print("\n=== 0. SANITY: reproduce period table (graduates 18-64) ===")
    print(t[["area", "period", "n_lf", "n_unemp", "u", "u_se", "exit", "exit_se", "n_wage", "wk_med", "pct_at_old_cap",
             "wk_growth_pct_yr"]].round(2).to_string(index=False))


# ----------------------------------------------------------------------------------------------- 1 who
def cats(g):
    c = pd.DataFrame(index=g.index)
    c["reason"] = g.pruntype.map({1: "1 on layoff", 2: "2 other job loser", 3: "3 temp job ended", 4: "4 job leaver",
                                  5: "5 re-entrant", 6: "6 new entrant"}).fillna("n/a (not unemployed)")
    c["age"] = g.age5
    c["sex"] = g.sex
    c["nativity"] = g.nat3
    c["birthplace"] = np.select([g.prcitshp <= 3, g.penatvty == 210, g.penatvty.isin([207, 209, 238]),
                                 g.penatvty.between(200, 299)], ["US/native", "India", "China/HK/Taiwan", "other Asia"], "other foreign")
    c["degree"] = g.peeduca.map({43: "BA", 44: "MA", 45: "professional", 46: "PhD"})
    c["marital"] = np.select([g.pemaritl.isin([1, 2]), g.pemaritl == 6], ["married", "never married"], "wid/div/sep")
    ind = {1: "agriculture", 2: "mining", 3: "construction", 4: "manufacturing", 5: "trade", 6: "transport/utilities",
           7: "information", 8: "finance", 9: "prof & business services", 10: "education & health", 11: "leisure & hospitality",
           12: "other services", 13: "public administration", 14: "armed forces"}
    c["industry_last_job"] = g.prmjind1.map(ind).fillna("none / no previous job")
    occ = {1: "management", 2: "business & financial ops", 3: "computer & mathematical", 4: "architecture & engineering",
           5: "life/physical/social science", 6: "community & social service", 7: "legal", 8: "education", 9: "arts/design/media",
           10: "healthcare practitioner", 11: "healthcare support", 12: "protective service", 13: "food prep", 14: "cleaning",
           15: "personal care", 16: "sales", 17: "office & admin", 18: "farming", 19: "construction", 20: "install/repair",
           21: "production", 22: "transportation", 23: "armed forces"}
    c["occupation_last_job"] = g.prdtocc1.map(occ).fillna("none / no previous job")
    c["duration"] = np.select([~g.un, g.prunedur <= 4, g.prunedur <= 14, g.prunedur <= 26],
                              ["n/a (not unemployed)", "a <5 wks", "b 5-14 wks", "c 15-26 wks"], "d 27+ wks")
    return c.astype(str).astype("category")


def sec1(g):
    g = g[g.lf]
    c = cats(g)
    wins = {"2010-26": g.year >= 2010, "2012-19": g.year.between(2012, 2019), "2022-26": g.year >= 2022}
    rows = []
    for wn, wm in wins.items():
        for an in ["bay_area", "us_excl_bay"]:
            m = areas(g)[an] & wm
            x = g[m]; cx = c[m]
            for var in c.columns:
                for val in sorted(cx[var].astype(str).unique()):
                    k = (cx[var] == val).values
                    if val.startswith("n/a"):
                        continue
                    sh_u, sh_u_se = ratio(x.w * (x.un & k), x.w * x.un, x.hh)
                    sh_lf, _ = ratio(x.w * k, x.w, x.hh)
                    r = {"window": wn, "area": an, "var": var, "value": val, "n_unemp": int((x.un & k).sum()),
                         "share_of_unemp": 100 * sh_u, "share_of_unemp_se": 100 * sh_u_se, "share_of_lf": 100 * sh_lf}
                    if var not in ("reason", "duration"):
                        u, us = ratio(x.w * (x.un & k), x.w * k, x.hh)
                        r["u_in_group"] = 100 * u; r["u_in_group_se"] = 100 * us
                    if var != "duration":
                        e, es = ratio(x.w * (x.short & k), x.w * (x.un & k), x.hh)
                        l, ls = ratio(x.w * (x.long27 & k), x.w * (x.un & k), x.hh)
                        r["exit_in_group"] = 100 * e; r["exit_in_group_se"] = 100 * es; r["long27_in_group"] = 100 * l
                    rows.append(r)
    t = pd.DataFrame(rows)
    wide = t.pivot_table(index=["window", "var", "value"], columns="area",
                         values=["n_unemp", "share_of_unemp", "share_of_unemp_se", "share_of_lf", "u_in_group", "u_in_group_se",
                                 "exit_in_group", "exit_in_group_se", "long27_in_group"], sort=False)
    wide.columns = [f"{a}_{'bay' if b == 'bay_area' else 'us'}" for a, b in wide.columns]
    wide = wide.reset_index()
    wide["share_diff"] = wide.share_of_unemp_bay - wide.share_of_unemp_us
    wide["share_diff_z"] = wide.share_diff / np.hypot(wide.share_of_unemp_se_bay, wide.share_of_unemp_se_us)
    save(wide, "1_who_unemployed")
    print("\n=== 1. WHO are unemployed graduates? (Bay vs US excl. Bay; shares of unemployed, %, pooled 2010-26) ===")
    cols = ["var", "value", "n_unemp_bay", "share_of_unemp_bay", "share_of_unemp_us", "share_diff", "share_diff_z",
            "share_of_lf_bay", "share_of_lf_us", "u_in_group_bay", "u_in_group_us", "exit_in_group_bay", "exit_in_group_us"]
    print(wide[wide.window == "2010-26"][cols].round(1).to_string(index=False))
    for wn in ["2012-19", "2022-26"]:
        print(f"\n--- window {wn}: reason / nativity / selected occupations ---")
        s = wide[(wide.window == wn) & (wide["var"].isin(["reason", "nativity", "age", "duration"])
                                        | wide.value.isin(["computer & mathematical", "management", "information",
                                                           "prof & business services"]))]
        print(s[cols].round(1).to_string(index=False))
    # durations
    rows = []
    for an in ["bay_area", "us_excl_bay"]:
        for p in PERIODS + ["2010-26"]:
            x = g[areas(g)[an] & ((g.per == p) | (p == "2010-26")) & g.un]
            r = {"area": an, "period": p, "n_unemp": len(x), "median_wks": wq(x.prunedur, x.w),
                 "p25_wks": wq(x.prunedur, x.w, .25), "p75_wks": wq(x.prunedur, x.w, .75),
                 "mean_wks": np.average(x.prunedur, weights=x.w)}
            for nm, k in [("lt5", x.prunedur <= 4), ("5to14", x.prunedur.between(5, 14)), ("15to26", x.prunedur.between(15, 26)),
                          ("27plus", x.prunedur >= 27), ("52plus", x.prunedur >= 52)]:
                e, s = ratio(x.w * k, x.w, x.hh); r["pct_" + nm] = 100 * e; r["pct_" + nm + "_se"] = 100 * s
            rows.append(r)
    t = save(pd.DataFrame(rows), "1_durations")
    print("\n--- unemployment duration of unemployed graduates ---")
    print(t.round(1).to_string(index=False))


# ----------------------------------------------------------------------------------------------- 2 reweight
def sec2(g):
    x = g.loc[g.lf, ["per", "bay", "w", "hh", "un", "short", "age5", "nat3", "adv", "sex", "pemaritl", "prdtocc1", "prdtind1",
                     "prmjocc1", "pruntype"]].copy()
    x["occ"] = x.prdtocc1.clip(lower=0); x["ind"] = x.prdtind1.clip(lower=0); x["mocc"] = x.prmjocc1.clip(lower=0)
    x["mar"] = x.pemaritl.isin([1, 2])
    x["reason"] = x.pruntype.clip(lower=0)
    schemes = {"A age5 x nativity3 x advanced": ["age5", "nat3", "adv"],
               "B A x sex x married": ["age5", "nat3", "adv", "sex", "mar"],
               "C detailed occupation (23 + none)": ["occ"],
               "D detailed industry (51 + none)": ["ind"],
               "E A x major occupation": ["age5", "nat3", "adv", "mocc"],
               "F detailed occ x detailed ind": ["occ", "ind"]}
    uschemes = {"G unemployed only: reason x age5": ["reason", "age5"],
                "H unemployed only: reason x age5 x nativity x advanced": ["reason", "age5", "nat3", "adv"],
                "I unemployed only: reason x major occ of last job": ["reason", "mocc"]}
    for name, keys in (schemes | uschemes).items():
        x["cell_" + name[0]] = cell_ids(x, keys)
    rows = []
    for p in PERIODS + ["2010-26"]:
        xp = x if p == "2010-26" else x[x.per == p]
        b = xp[xp.bay]; n = xp[~xp.bay]
        ub, ubs = ratio(b.w * b.un, b.w, b.hh); eb, ebs = ratio(b.w * b.short, b.w * b.un, b.hh)
        ib, ibs = ratio(b.w * b.short, b.w, b.hh)
        base = {"period": p, "u_bay": 100 * ub, "u_bay_se": 100 * ubs, "exit_bay": 100 * eb, "exit_bay_se": 100 * ebs,
                "inflow_bay": 100 * ib, "inflow_bay_se": 100 * ibs}

        def add(name, wn, cover):
            un_, uns = ratio(wn * n.un, wn, n.hh); en, ens = ratio(wn * n.short, wn * n.un, n.hh)
            in_, ins = ratio(wn * n.short, wn, n.hh)
            rows.append(base | {"scheme": name, "bay_lf_covered_pct": cover, "u_us": 100 * un_, "u_gap": 100 * (ub - un_),
                                "u_gap_se": 100 * np.hypot(ubs, uns), "exit_us": 100 * en, "exit_gap": 100 * (eb - en),
                                "exit_gap_se": 100 * np.hypot(ebs, ens), "inflow_us": 100 * in_,
                                "inflow_gap": 100 * (ib - in_), "inflow_gap_se": 100 * np.hypot(ibs, ins)})
        add("0 unadjusted (US excl. Bay)", n.w.values.astype(float), 100.0)
        for name in schemes:
            wn, cover = rw_to_target(xp["cell_" + name[0]].values, xp.w.values.astype(float), xp.bay.values)
            add(name, wn, cover)
        # exit rate only: reweight the national UNEMPLOYED to the Bay unemployed mix
        xu = xp[xp.un]; nu = xu[~xu.bay]
        for name in uschemes:
            wn, cover = rw_to_target(xu["cell_" + name[0]].values, xu.w.values.astype(float), xu.bay.values)
            en, ens = ratio(wn * nu.short, wn, nu.hh)
            rows.append(base | {"scheme": name, "bay_lf_covered_pct": cover,
                                "exit_us": 100 * en, "exit_gap": 100 * (eb - en), "exit_gap_se": 100 * np.hypot(ebs, ens)})
    t = save(pd.DataFrame(rows), "2_reweight")
    print("\n=== 2. REWEIGHTING national graduates (excl. Bay) to the Bay Area mix: gaps = Bay - reweighted US, pct pts ===")
    for v in ["u", "exit", "inflow"]:
        w = t.dropna(subset=[v + "_gap"]).copy()
        w["cell"] = w[v + "_gap"].map("{:+.2f}".format) + " (" + w[v + "_gap_se"].map("{:.2f}".format) + ")"
        print(f"\n--- {v} gap (se) ---")
        print(w.pivot(index="scheme", columns="period", values="cell")[PERIODS + ["2010-26"]].to_string())
    print("\nBay LF share in cells that exist nationally (min over periods):")
    print(t.groupby("scheme").bay_lf_covered_pct.min().round(1).to_string())


# ----------------------------------------------------------------------------------------------- 3 inflow & flows
def match_flows(d):
    """Month-to-month matched pairs (t, t+1), all education levels (education measured at t)."""
    key = ["hrhhid", "hrhhid2", "pulineno", "ym", "hrmis"]
    a = d.loc[d.hrmis.isin([1, 2, 3, 5, 6, 7]) & (d.pulineno > 0),
              key + ["pesex", "prtage", "pemlr", "w", "hh", "per", "year", "bay", "gestfips", "gtcbsa", "pruntype", "prunedur",
                     "age5", "nat3", "adv", "grad", "peeduca", "prmjocc1"]]
    b = d.loc[d.hrmis.isin([2, 3, 4, 6, 7, 8]) & (d.pulineno > 0), key + ["pesex", "prtage", "pemlr", "prunedur"]].copy()
    b["ym"] -= 1; b["hrmis"] -= 1
    m = a.merge(b, on=key, suffixes=("", "_1")).drop(columns=["hrhhid", "hrhhid2", "pulineno", "hrmis", "prunedur_1"])
    ok = (m.pesex == m.pesex_1) & (m.prtage_1 - m.prtage).between(-1, 2)
    print(f"\nmatched pairs: {len(m):,} of {len(a):,} eligible records ({100 * len(m) / len(a):.1f}%); "
          f"{100 * (~ok).mean():.2f}% dropped on sex/age validation")
    m = m[ok].copy()
    st = lambda s: pd.Categorical.from_codes(np.select([s.isin([1, 2]), s.isin([3, 4])], [0, 1], 2), ["E", "U", "N"])
    m["s0"] = st(m.pemlr); m["s1"] = st(m.pemlr_1)
    return m


def flow_stats(m):
    r = {"n_pairs": len(m), "n_U0": int((m.s0 == "U").sum()), "n_E0": int((m.s0 == "E").sum())}
    for a_, b_ in [("U", "E"), ("U", "N"), ("U", "U"), ("E", "U"), ("E", "N"), ("N", "U"), ("N", "E")]:
        e, s = ratio(m.w * ((m.s0 == a_) & (m.s1 == b_)), m.w * (m.s0 == a_), m.hh)
        r[a_ + b_] = 100 * e; r[a_ + b_ + "_se"] = 100 * s
    # inflow into U per unit of labour force at t, from E and from N
    lf0 = m.s0 != "N"
    for nm, k in [("EU_per_lf", (m.s0 == "E") & (m.s1 == "U")), ("NU_per_lf", (m.s0 == "N") & (m.s1 == "U"))]:
        e, s = ratio(m.w * k, m.w * lf0, m.hh); r[nm] = 100 * e; r[nm + "_se"] = 100 * s
    return r


def sec3(g, m):
    rows = []
    for an in ["bay_area", "us_excl_bay", "rest_of_california"]:
        for p in PERIODS + ["2010-26"]:
            x = g[areas(g)[an] & ((g.per == p) | (p == "2010-26")) & g.lf]
            r = {"area": an, "period": p} | {k: v for k, v in lf_stats(x).items()
                                             if k.split("_se")[0] in ("u", "inflow", "stock5plus", "exit", "n_lf", "n_short")}
            for code, nm in [((1, 2, 3), "losers"), ((4,), "leavers"), ((5,), "reentrants"), ((6,), "new_entrants")]:
                k = x.pruntype.isin(code)
                e, s = ratio(x.w * (x.short & k), x.w, x.hh); r["inflow_" + nm] = 100 * e; r["inflow_" + nm + "_se"] = 100 * s
                e, s = ratio(x.w * (x.un & ~x.short & k), x.w, x.hh); r["stock5plus_" + nm] = 100 * e
                e, s = ratio(x.w * (x.short & k), x.w * (x.un & k), x.hh); r["exit_" + nm] = 100 * e; r["exit_" + nm + "_se"] = 100 * s
            rows.append(r)
    t = save(pd.DataFrame(rows), "3_inflow_by_reason")
    print("\n=== 3a. INFLOW vs DURATION: u = inflow (<5 wks, % of LF) + stock5plus (5+ wks, % of LF) ===")
    print(t[["area", "period", "n_lf", "n_short", "u", "inflow", "inflow_se", "stock5plus", "stock5plus_se", "exit", "exit_se"]]
          .round(2).to_string(index=False))
    print("\n--- newly unemployed (<5 wks) as % of LF, by reason; and exit proxy within reason ---")
    print(t[["area", "period"] + [c for c in t if c.startswith("inflow_") and not c.startswith("inflow_se")]
            + [c for c in t if c.startswith("exit_") and c != "exit_se"]].round(2).to_string(index=False))
    rows = []
    for an in ["bay_area", "us_excl_bay", "rest_of_california"] + list(METROS):
        for p in PERIODS + ["2010-26"]:
            x = m[areas(m)[an] & ((m.per == p) | (p == "2010-26"))]
            rows.append({"area": an, "period": p} | flow_stats(x))
    t = pd.DataFrame(rows)
    # steady-state unemployment implied by the 3-state transition matrix
    def ss(r):
        P = np.array([[1 - r.EU / 100 - r.EN / 100, r.EU / 100, r.EN / 100], [r.UE / 100, r.UU / 100, r.UN / 100],
                      [r.NE / 100, r.NU / 100, 1 - r.NE / 100 - r.NU / 100]])
        v = np.linalg.matrix_power(P, 500)[0]
        return 100 * v[1] / (v[0] + v[1])
    t["u_steady_state"] = t.apply(ss, axis=1)
    t["exit_total"] = t.UE + t.UN
    save(t, "3_matched_flows")
    print("\n=== 3b. MATCHED month-to-month flows, graduates (% per month; se) ===")
    print(t[t.area.isin(["bay_area", "us_excl_bay", "rest_of_california"])]
          [["area", "period", "n_U0", "UE", "UE_se", "UN", "UN_se", "EU", "EU_se", "EN", "NU", "NU_se", "EU_per_lf", "NU_per_lf",
            "u_steady_state"]].round(2).to_string(index=False))
    # U->E by reason and by duration at t (pooled)
    rows = []
    mu = m[m.s0 == "U"]
    for an in ["bay_area", "us_excl_bay"]:
        x = mu[areas(mu)[an]]
        grp = {"all": x.w > 0, "losers": x.pruntype.isin([1, 2, 3]), "leavers": x.pruntype == 4, "reentrants": x.pruntype == 5,
               "new entrants": x.pruntype == 6, "dur <5": x.prunedur <= 4, "dur 5-14": x.prunedur.between(5, 14),
               "dur 15-26": x.prunedur.between(15, 26), "dur 27+": x.prunedur >= 27, "native": x.nat3 == "native",
               "foreign-born": x.nat3 != "native", "age <30": x.prtage < 30, "age 30-49": x.prtage.between(30, 49),
               "age 50-64": x.prtage >= 50}
        for nm, k in grp.items():
            y = x[k]
            ue, ues = ratio(y.w * (y.s1 == "E"), y.w, y.hh); un_, uns = ratio(y.w * (y.s1 == "N"), y.w, y.hh)
            rows.append({"area": an, "group": nm, "n_U0": len(y), "UE": 100 * ue, "UE_se": 100 * ues, "UN": 100 * un_, "UN_se": 100 * uns})
    t2 = pd.DataFrame(rows).pivot(index="group", columns="area", values=["n_U0", "UE", "UE_se", "UN", "UN_se"]).loc[list(grp)]
    t2.columns = [f"{a}_{'bay' if b == 'bay_area' else 'us'}" for a, b in t2.columns]
    t2 = t2.reset_index(); save(t2, "3_matched_UE_by_group")
    print("\n--- matched U->E and U->N by group, pooled 2010-26 ---")
    print(t2.round(1).to_string(index=False))

    # U->E gap after reweighting the national unemployed to the Bay unemployed mix
    mu = mu.assign(reason=mu.pruntype.clip(lower=0), mocc=mu.prmjocc1.clip(lower=0))
    rows = []
    for p in PERIODS + ["2010-26"]:
        x = mu if p == "2010-26" else mu[mu.per == p]
        b = x[x.bay]; n = x[~x.bay]
        ub, ubs = ratio(b.w * (b.s1 == "E"), b.w, b.hh)
        for name, keys in {"0 unadjusted": None, "A age5 x nativity x advanced": ["age5", "nat3", "adv"], "G reason x age5": ["reason", "age5"],
                           "H reason x age5 x nativity x advanced": ["reason", "age5", "nat3", "adv"],
                           "I reason x major occ of last job": ["reason", "mocc"]}.items():
            wn = n.w.values.astype(float)
            if keys:
                wn, _ = rw_to_target(cell_ids(x, keys), x.w.values.astype(float), x.bay.values)
            un_, uns = ratio(wn * (n.s1 == "E"), wn, n.hh)
            rows.append({"period": p, "scheme": name, "n_U0_bay": len(b), "UE_bay": 100 * ub, "UE_us": 100 * un_,
                         "UE_gap": 100 * (ub - un_), "UE_gap_se": 100 * np.hypot(ubs, uns)})
    t3 = save(pd.DataFrame(rows), "3_matched_UE_reweighted")
    t3["cell"] = t3.UE_gap.map("{:+.1f}".format) + " (" + t3.UE_gap_se.map("{:.1f}".format) + ")"
    print("\n--- matched U->E gap, Bay minus reweighted US excl. Bay, pct pts per month (se) ---")
    print(t3.pivot(index="scheme", columns="period", values="cell")[PERIODS + ["2010-26"]].to_string())

    # steady-state counterfactuals: which rows of the transition matrix account for the Bay unemployment gap?
    def P_of(r):
        return np.array([[1 - r.EU / 100 - r.EN / 100, r.EU / 100, r.EN / 100], [r.UE / 100, r.UU / 100, r.UN / 100],
                         [r.NE / 100, r.NU / 100, 1 - r.NE / 100 - r.NU / 100]])
    def uss(P):
        v = np.linalg.matrix_power(P, 500)[0]; return 100 * v[1] / (v[0] + v[1])
    rows = []
    for p in PERIODS + ["2010-26"]:
        rb = t[(t.area == "bay_area") & (t.period == p)].iloc[0]; rn = t[(t.area == "us_excl_bay") & (t.period == p)].iloc[0]
        Pb, Pn = P_of(rb), P_of(rn)
        Pc1 = Pb.copy(); Pc1[1] = Pn[1]                      # Bay inflows, national exits from U
        Pc2 = Pn.copy(); Pc2[1] = Pb[1]                      # national inflows, Bay exits from U
        Pc3 = Pb.copy(); Pc3[1, 0] = Pn[1, 0]; Pc3[1, 1] = 1 - Pc3[1, 0] - Pc3[1, 2]   # only U->E swapped
        rows.append({"period": p, "u_ss_bay": uss(Pb), "u_ss_us": uss(Pn), "bay_with_us_U_exits": uss(Pc1),
                     "us_with_bay_U_exits": uss(Pc2), "bay_with_us_UE_only": uss(Pc3)})
    t4 = pd.DataFrame(rows)
    t4["gap"] = t4.u_ss_bay - t4.u_ss_us
    t4["pct_of_gap_from_U_exit_rows"] = 100 * (t4.u_ss_bay - t4.bay_with_us_U_exits) / t4.gap
    save(t4, "3_steady_state_counterfactual")
    print("\n--- steady-state unemployment from matched flows and counterfactuals (graduates) ---")
    print(t4.round(2).to_string(index=False))


# ----------------------------------------------------------------------------------------------- 4 metros
def boot_q(e, q=0.5, B=60):
    """household-cluster bootstrap SE of a weighted quantile."""
    if len(e) < 30:
        return np.nan
    codes, _ = pd.factorize(e.hh.values); G = codes.max() + 1
    x = e.wk.values; w = e.ow.values
    out = []
    for _ in range(B):
        mult = np.bincount(rng.integers(0, G, G), minlength=G)[codes]
        out.append(wq(x, w * mult, q))
    return float(np.std(out))


def sec4(g, o, m, d):
    on = o[~o.imputed]
    rows = []
    names = ["bay_area", "rest_of_california", "rest_of_us_non_ca", "us"] + list(METROS)
    for an in names:
        prev = None
        for p in PERIODS:
            x = g[areas(g)[an] & (g.per == p)]
            r = {"area": an, "period": p} | {k: v for k, v in lf_stats(x).items() if k.split("_se")[0] in
                                             ("n_lf", "n_unemp", "u", "exit", "long27", "inflow")}
            mm = m[areas(m)[an] & (m.per == p)]
            f = flow_stats(mm); r |= {"n_U0": f["n_U0"], "UE": f["UE"], "UE_se": f["UE_se"], "EU": f["EU"], "EU_se": f["EU_se"]}
            e = on[areas(on)[an] & (on.per == p)]
            r["n_wage"] = len(e); r["wk_med"] = wq(e.wk, e.ow); r["wk_med_se"] = boot_q(e) if len(e) < 60000 else np.nan
            r["pct_at_old_cap"] = 100 * e.ow[e.wk >= CAP].sum() / e.ow.sum() if len(e) else np.nan
            r["pct_ge_2000"] = 100 * e.ow[e.wk >= 2000].sum() / e.ow.sum() if len(e) else np.nan
            r["wk_growth_pct_yr"] = 100 * np.log(r["wk_med"] / prev[0]) / (PMID[p] - prev[1]) if prev else np.nan
            prev = (r["wk_med"], PMID[p]); rows.append(r)
    t = save(pd.DataFrame(rows), "4_comparison_metros")
    print("\n=== 4a. COMPARISON AREAS (graduates 18-64) ===")
    for v, se in [("u", "u_se"), ("exit", "exit_se"), ("UE", "UE_se"), ("EU", "EU_se"), ("wk_med", None),
                  ("wk_growth_pct_yr", None), ("pct_at_old_cap", None), ("n_unemp", None), ("n_wage", None)]:
        w = t.copy()
        w["cell"] = w[v].map("{:.2f}".format if v not in ("wk_med", "n_unemp", "n_wage") else "{:.0f}".format) + \
            ((" (" + w[se].map("{:.2f}".format) + ")") if se else "")
        print(f"\n--- {v}{' (se)' if se else ''} ---")
        print(w.pivot(index="area", columns="period", values="cell").loc[names, PERIODS].to_string())

    # top-30 CBSAs by graduate labour-force sample, 2016-19 and 2022-23 (stable 2013-delineation codes mid-2015..2024)
    gg = g[g.year.between(2016, 2023) & ~g.year.isin([2020, 2021]) & (g.gtcbsa > 0)].copy()
    gg["unit"] = np.where(gg.bay, 99999, gg.gtcbsa)
    top = gg[gg.lf].groupby("unit").size().sort_values(ascending=False).head(30).index
    oo = on[(on.gtcbsa > 0)].copy(); oo["unit"] = np.where(oo.bay, 99999, oo.gtcbsa)
    mm = m[m.year.between(2016, 2023) & ~m.year.isin([2020, 2021])].copy(); mm["unit"] = np.where(mm.bay, 99999, mm.gtcbsa)
    da = d[d.year.between(2016, 2023) & ~d.year.isin([2020, 2021]) & d.lf & (d.gtcbsa > 0)].copy()
    da["unit"] = np.where(da.bay, 99999, da.gtcbsa)
    rows = []
    for u_ in top:
        x = gg[gg.unit == u_]
        r = {"cbsa": "bay_area(5 CBSAs)" if u_ == 99999 else int(u_)} | {k: v for k, v in lf_stats(x).items() if k.split("_se")[0] in
                                                                          ("n_lf", "n_unemp", "u", "exit", "long27", "inflow")}
        f = flow_stats(mm[mm.unit == u_]); r |= {"UE": f["UE"], "UE_se": f["UE_se"], "EU": f["EU"]}
        y = da[da.unit == u_]
        r["u_nongrad"] = 100 * ratio(y.w * (y.un & ~y.grad), y.w * ~y.grad, y.hh)[0]
        r["grad_share_lf"] = 100 * ratio(y.w * y.grad, y.w, y.hh)[0]
        r["log_lf_size"] = float(np.log(y.w.sum() / y.ym.nunique()))
        for lab, yrs in [("1215", (2012, 2015)), ("1619", (2016, 2019)), ("2223", (2022, 2023)), ("2526", (2025, 2026))]:
            e = oo[(oo.unit == u_) & oo.year.between(*yrs)]
            r["n_wage_" + lab] = len(e); r["wk_med_" + lab] = wq(e.wk, e.ow)
            r["cap_" + lab] = 100 * e.ow[e.wk >= CAP].sum() / e.ow.sum() if len(e) else np.nan
            r["ge2000_" + lab] = 100 * e.ow[e.wk >= 2000].sum() / e.ow.sum() if len(e) else np.nan
        r["growth_1619_2223"] = 100 * np.log(r["wk_med_2223"] / r["wk_med_1619"]) / 5
        r["growth_1215_2223"] = 100 * np.log(r["wk_med_2223"] / r["wk_med_1215"]) / 9 if r["n_wage_1215"] > 200 else np.nan
        rows.append(r)
    t = save(pd.DataFrame(rows), "4_top30_cbsa")
    print("\n=== 4b. TOP-30 CBSAs by graduate LF sample; LF stats pooled 2016-19 + 2022-23 ===")
    print(t[["cbsa", "n_lf", "n_unemp", "u", "u_se", "exit", "exit_se", "UE", "UE_se", "EU", "long27", "u_nongrad", "grad_share_lf",
             "wk_med_1619", "wk_med_2223", "cap_2223", "ge2000_2223", "growth_1619_2223", "growth_1215_2223"]]
          .sort_values("u", ascending=False).round(2).to_string(index=False))
    t["log_med_1619"] = np.log(t.wk_med_1619); t["log_med_2223"] = np.log(t.wk_med_2223)
    cr = []
    for a_ in ["u", "exit", "UE", "EU", "long27"]:
        for b_ in ["log_med_1619", "log_med_2223", "ge2000_2223", "growth_1619_2223", "growth_1215_2223", "u_nongrad", "grad_share_lf", "log_lf_size"]:
            s = t[[a_, b_]].dropna()
            nb = t[t.cbsa != "bay_area(5 CBSAs)"][[a_, b_]].dropna()
            cr.append({"x": b_, "y": a_, "n": len(s), "pearson": s[a_].corr(s[b_]), "spearman": s[a_].rank().corr(s[b_].rank()),
                       "pearson_excl_bay": nb[a_].corr(nb[b_])})
    cr = save(pd.DataFrame(cr), "4_top30_correlations")
    print("\n--- cross-CBSA correlations (30 units; |r| > 0.36 is significant at 5%) ---")
    print(cr.round(2).to_string(index=False))
    # where does the Bay Area sit relative to the cross-metro line (fitted on the other 29)?
    nb = t[t.cbsa != "bay_area(5 CBSAs)"]; bb = t[t.cbsa == "bay_area(5 CBSAs)"].iloc[0]
    print("\n--- OLS across the other 29 CBSAs; Bay Area actual vs predicted ---")
    res = []
    for yv in ["u", "exit", "UE"]:
        for xs in [["log_med_1619"], ["log_med_1619", "u_nongrad"], ["log_med_1619", "u_nongrad", "log_lf_size"]]:
            X = np.column_stack([np.ones(len(nb))] + [nb[c].values for c in xs]); beta, *_ = np.linalg.lstsq(X, nb[yv].values, rcond=None)
            resid = nb[yv].values - X @ beta; rmse = np.sqrt((resid ** 2).sum() / (len(nb) - X.shape[1]))
            pred = float(np.array([1] + [bb[c] for c in xs]) @ beta)
            res.append({"y": yv, "x": "+".join(xs), "slope_on_log_pay": beta[1], "rmse": rmse, "bay_actual": bb[yv], "bay_predicted": pred,
                        "bay_residual": bb[yv] - pred, "resid_in_rmse_units": (bb[yv] - pred) / rmse})
    res = save(pd.DataFrame(res), "4_top30_bay_vs_fit"); print(res.round(2).to_string(index=False))


# ----------------------------------------------------------------------------------------------- 5 pay
def fixed_q(e, keys, ref, q=0.5, w=None):
    """quantile after reweighting sample e to the reference cell shares `ref` (Series indexed by keys)."""
    w = e.ow.values if w is None else w
    s = pd.Series(w, index=e.index).groupby([e[k] for k in keys], observed=True).sum()
    s = s / s.sum()
    f = (ref / s).rename("f")
    ww = w * e.join(f, on=keys).f.replace([np.inf, -np.inf], np.nan).fillna(0).values   # empty cells (bootstrap) drop out
    cover = ref[ref.index.isin(s.index)].sum()
    return wq(e.wk.values, ww, q), cover


def tobit_fit(y, c, X, w, ycap):
    """Weighted right-censored normal (Tobit) MLE. Returns beta, sigma."""
    from scipy.optimize import minimize
    from scipy.stats import norm
    w = w / w.sum()
    b0, *_ = np.linalg.lstsq(X * np.sqrt(w)[:, None], y * np.sqrt(w), rcond=None)
    def nll(th):
        b, ls = th[:-1], th[-1]; sg = np.exp(ls); z = (y - X @ b) / sg
        return -(w * np.where(c, norm.logsf((ycap - X @ b) / sg), norm.logpdf(z) - ls)).sum()
    r = minimize(nll, np.append(b0, np.log(0.6)), method="BFGS")
    return r.x[:-1], float(np.exp(r.x[-1]))


def sec5_tobit(on):
    """Lognormal (Tobit) medians: smooth through salary heaping and the top-code under a parametric assumption."""
    on = on.copy()
    on["y"] = np.log(np.minimum(on.wk, CAP)); on["c"] = on.wk >= CAP - 0.005
    X = pd.get_dummies(on[["age3", "sex", "adv", "occ5"]].astype(str), drop_first=True).astype(float)
    X.insert(0, "const", 1.0)
    ref = np.average(X[on.bay.values].values, axis=0, weights=on.ow[on.bay.values])       # pooled Bay composition
    ycap = np.log(CAP)
    rows = []
    for an in ["bay_area", "us_excl_bay"]:
        for p in PERIODS:
            k = (areas(on)[an] & (on.per == p)).values
            e = on[k]; Xe = X[k].values; y = e.y.values; c = e.c.values; w = e.ow.values
            b1, s1 = tobit_fit(y, c, Xe[:, :1], w, ycap)
            b2, s2 = tobit_fit(y, c, Xe, w, ycap)
            r = {"area": an, "period": p, "n": len(e), "pct_censored": 100 * w[c].sum() / w.sum(),
                 "ln_median_raw": float(np.exp(b1[0])), "sigma_raw": s1, "ln_median_at_bay_mix": float(np.exp(ref @ b2)), "sigma_adj": s2}
            if an == "bay_area":
                codes, _ = pd.factorize(e.hh.values); G = codes.max() + 1; bs = []
                for _ in range(25):
                    mult = np.bincount(rng.integers(0, G, G), minlength=G)[codes]; kk = mult > 0
                    bb1, _ = tobit_fit(y[kk], c[kk], Xe[kk][:, :1], (w * mult)[kk], ycap)
                    bb2, _ = tobit_fit(y[kk], c[kk], Xe[kk], (w * mult)[kk], ycap)
                    bs.append((bb1[0], ref @ bb2))
                bs = np.array(bs); r["ln_median_raw_logse"] = bs[:, 0].std(); r["ln_median_at_bay_mix_logse"] = bs[:, 1].std()
            rows.append(r)
    t = pd.DataFrame(rows)
    for an in t.area.unique():
        k = t.area == an
        for v in ["ln_median_raw", "ln_median_at_bay_mix"]:
            dt = t.loc[k, "period"].map(PMID).diff()
            t.loc[k, v + "_growth"] = 100 * np.log(t.loc[k, v]).diff() / dt
            if an == "bay_area":
                se = t.loc[k, v + "_logse"]
                t.loc[k, v + "_growth_se"] = 100 * np.sqrt(se ** 2 + se.shift() ** 2) / dt
    b = t[t.area == "bay_area"].set_index("period"); u = t[t.area == "us_excl_bay"].set_index("period")
    prem = pd.DataFrame({"bay_premium_raw_logpts": 100 * np.log(b.ln_median_raw / u.ln_median_raw),
                         "bay_premium_at_bay_mix_logpts": 100 * np.log(b.ln_median_at_bay_mix / u.ln_median_at_bay_mix),
                         "se_raw": 100 * b.ln_median_raw_logse, "se_adj": 100 * b.ln_median_at_bay_mix_logse}).reset_index()
    save(t, "5_pay_tobit"); save(prem, "5_pay_tobit_premium")
    print("\nTobit / lognormal medians (right-censored at $2,884.61; controls age3, sex, advanced degree, occ5; evaluated at pooled Bay mix):")
    print(t.round(3).to_string(index=False))
    print("\nBay Area premium over US excl. Bay, log points x100:")
    print(prem.round(1).to_string(index=False))


def sec5(o):
    on = o[~o.imputed].copy()
    on["wkc"] = np.minimum(on.wk, CAP)
    # top-code diagnostics by month
    tc = on.groupby(["year", "month"]).apply(lambda x: pd.Series({
        "n": len(x), "max_wk": x.wk.max(), "pct_ptwk1": 100 * (x.ptwk == 1).mean(), "pct_ge_cap": 100 * (x.wk >= CAP).mean(),
        "min_topcoded": x.wk[x.ptwk == 1].min() if (x.ptwk == 1).any() else np.nan,
        "max_not_topcoded": x.wk[x.ptwk != 1].max()}), include_groups=False).reset_index()
    save(tc, "5_topcode_by_month")
    print("\n=== 5. PAY (full-time wage & salary graduates, non-imputed weekly earnings, PWORWGT) ===")
    print("top-code diagnostics (national graduate ORG sample), selected months:")
    print(tc[tc.year.isin([2022, 2023, 2024, 2025]) & tc.month.isin([3, 4, 5, 12])].round(1).to_string(index=False))

    A = ["age3", "sex", "adv"]; C = A + ["occ5"]
    bay = on[on.bay]
    refA = bay.groupby(A, observed=True).ow.sum() / bay.ow.sum()
    refC = bay.groupby(C, observed=True).ow.sum() / bay.ow.sum()
    rows = []
    B = 60
    for an in ["bay_area", "us_excl_bay"]:
        x = on[areas(on)[an]]
        codes, _ = pd.factorize(x.hh.values); G = codes.max() + 1
        mults = [None] + [np.bincount(rng.integers(0, G, G), minlength=G)[codes] for _ in range(B)]
        est = []                                         # replicate -> dict
        for mult in mults:
            w = x.ow.values if mult is None else x.ow.values * mult
            r = {}
            for p in PERIODS:
                k = (x.per == p).values; e = x[k]; wk_ = w[k]
                r[(p, "raw_p25")] = wq(e.wkc.values, wk_, .25); r[(p, "raw_p50")] = wq(e.wkc.values, wk_, .5)
                r[(p, "raw_p75")] = wq(e.wkc.values, wk_, .75)
                e2 = e.assign(wk=e.wkc)
                r[(p, "fixA_p50")], ca = fixed_q(e2, A, refA, .5, wk_)
                r[(p, "fixC_p50")], cc = fixed_q(e2, C, refC, .5, wk_)
                r[(p, "fixA_p25")], _ = fixed_q(e2, A, refA, .25, wk_)
                r[(p, "fixC_p25")], _ = fixed_q(e2, C, refC, .25, wk_)
                r[(p, "pct_ge_cap")] = 100 * wk_[e.wk.values >= CAP].sum() / wk_.sum()
                r[(p, "pct_ge_2000")] = 100 * wk_[e.wk.values >= 2000].sum() / wk_.sum()
                if mult is None:
                    r[(p, "n")] = len(e); r[(p, "coverA")] = 100 * ca; r[(p, "coverC")] = 100 * cc
            est.append(r)
        pt = est[0]; reps = pd.DataFrame(est[1:])
        prev = None
        for p in PERIODS:
            r = {"area": an, "period": p, "n": pt[(p, "n")], "coverA_pct": pt[(p, "coverA")], "coverC_pct": pt[(p, "coverC")]}
            for s in ["raw_p25", "raw_p50", "raw_p75", "fixA_p25", "fixA_p50", "fixC_p25", "fixC_p50", "pct_ge_cap", "pct_ge_2000"]:
                r[s] = pt[(p, s)]; r[s + "_se"] = reps[(p, s)].std()
                if s.endswith(("p25", "p50", "p75")):
                    r[s + "_identified"] = bool(pt[(p, s)] < CAP - 0.01)
                    if prev:
                        dt = PMID[p] - PMID[prev]
                        r[s + "_growth"] = 100 * np.log(pt[(p, s)] / pt[(prev, s)]) / dt
                        r[s + "_growth_se"] = (100 * np.log(reps[(p, s)] / reps[(prev, s)]) / dt).std()
            prev = p; rows.append(r)
    t = save(pd.DataFrame(rows), "5_pay_fixed_composition")
    print("\nlevels ($/week, censored at the old cap $2,884.61; a value of 2884.61 means 'at or above the cap' = NOT identified):")
    print(t[["area", "period", "n", "raw_p25", "raw_p25_se", "raw_p50", "raw_p50_se", "raw_p75", "fixA_p50", "fixA_p50_se", "fixC_p50",
             "fixC_p50_se", "fixA_p25", "fixC_p25", "pct_ge_cap", "pct_ge_cap_se", "pct_ge_2000", "coverC_pct"]].round(1).to_string(index=False))
    print("\nannualised log growth vs previous period, % per year (se from household bootstrap):")
    gc = [c for c in t if c.endswith("_growth") or c.endswith("_growth_se")]
    print(t[["area", "period"] + gc].round(2).to_string(index=False))

    sec5_tobit(on)
    # new sample design (rotation groups entering from May 2025): old- vs new-design households in the same months
    rows = []
    for an in ["bay_area", "us_excl_bay"]:
        for lab, k in [("2024-01..2025-07 (all old design)", on.ym.between(2024 * 12, 2025 * 12 + 6)),
                       ("2025-08..2026-07 old design (MIS 8)", on.ym.between(2025 * 12 + 7, 2026 * 12 + 6) & ~on.new_design),
                       ("2025-08..2026-07 new design (MIS 4)", on.ym.between(2025 * 12 + 7, 2026 * 12 + 6) & on.new_design),
                       ("2026-08..2026-11 (all new design)", on.ym >= 2026 * 12 + 7)]:
            e = on[areas(on)[an] & k]
            r = {"area": an, "sample": lab, "n": len(e), "mis4_share": float((e.hrmis == 4).mean()), "p50_censored": wq(e.wkc, e.ow),
                 "p25": wq(e.wk, e.ow, .25)}
            for thr, nm in [(2000, "2000"), (2500, "2500"), (CAP - 0.005, "cap")]:
                v, s_ = ratio(e.ow * (e.wk >= thr), e.ow, e.hh); r["pct_ge_" + nm] = 100 * v; r["pct_ge_" + nm + "_se"] = 100 * s_
            for nm, kk in [("san_jose", e.gtcbsa == 41940), ("sf_oak", e.gtcbsa == 41860), ("comp_eng", e.occ5 == "computer_engineering"),
                           ("mgmt", e.occ5 == "management"), ("advanced", e.adv), ("foreign_born", e.nat3 != "native")]:
                r["share_" + nm] = 100 * e.ow[kk].sum() / e.ow.sum()
            rows.append(r)
    t = save(pd.DataFrame(rows), "5_pay_sample_redesign")
    print("\nold vs new sample design (new rotation groups from May 2025); earnings are asked in MIS 4 and 8:")
    print(t.round(1).to_string(index=False))
    # same people one year apart (MIS 4 -> MIS 8, same address and line number): composition is held fixed by construction
    key = ["hrhhid", "hrhhid2", "pulineno", "ym"]
    a4 = on.loc[(on.hrmis == 4) & (on.pulineno > 0), key + ["wk", "pesex", "prtage"]].copy(); a4["ym"] += 12
    mm = on[(on.hrmis == 8) & (on.pulineno > 0)].merge(a4, on=key, suffixes=("", "_prev"))
    mm = mm[(mm.pesex == mm.pesex_prev) & (mm.prtage - mm.prtage_prev).between(0, 2)]
    rows = []
    wins = {"2011-15": mm.year.between(2011, 2015), "2016-19": mm.year.between(2016, 2019), "2020-21": mm.year.between(2020, 2021),
            "2022-23": mm.year.between(2022, 2023), "2024-01..2025-07": mm.ym.between(2024 * 12, 2025 * 12 + 6),
            "2025-08..2026-11": mm.ym >= 2025 * 12 + 7}
    for an in ["bay_area", "us_excl_bay"]:
        for lab, k in wins.items():
            e = mm[areas(mm)[an] & k]
            r = {"area": an, "window_of_second_obs": lab, "n_matched": len(e)}
            for thr, nm in [(1500, "1500"), (2000, "2000"), (2500, "2500"), (CAP - 0.005, "cap")]:
                r["prev_ge_" + nm] = 100 * ratio(e.ow * (e.wk_prev >= thr), e.ow, e.hh)[0]
                r["now_ge_" + nm] = 100 * ratio(e.ow * (e.wk >= thr), e.ow, e.hh)[0]
                v, s_ = ratio(e.ow * ((e.wk >= thr).astype(float) - (e.wk_prev >= thr)), e.ow, e.hh)
                r["d_ge_" + nm] = 100 * v; r["d_ge_" + nm + "_se"] = 100 * s_
            u_ = e[(e.wk < CAP - 0.005) & (e.wk_prev < CAP - 0.005)]
            r["n_both_below_cap"] = len(u_); r["median_dlog_both_below_cap"] = 100 * wq(np.log(u_.wk / u_.wk_prev), u_.ow) if len(u_) else np.nan
            rows.append(r)
    t = save(pd.DataFrame(rows), "5_pay_matched_yoy")
    print("\nsame persons 12 months apart (MIS4 -> MIS8, both full-time, non-imputed): share at/above nominal thresholds, before -> after:")
    print(t.round(1).to_string(index=False))
    # by year: medians (raw, incl. imputed), threshold shares, uncensored p75 where the new top-code applies to everyone
    rows = []
    for an in ["bay_area", "us_excl_bay"]:
        for y in range(2010, 2027):
            e = on[areas(on)[an] & (on.year == y)]
            ea = o[areas(o)[an] & (o.year == y)]
            r = {"area": an, "year": y, "n": len(e), "p25": wq(e.wk, e.ow, .25), "p50": wq(e.wk, e.ow), "p50_se": boot_q(e) if an == "bay_area" else np.nan,
                 "p50_incl_imputed": wq(ea.wk, ea.ow), "p75_censored": wq(e.wkc, e.ow, .75),
                 "fixA_p50": fixed_q(e.assign(wk=e.wkc), A, refA)[0], "fixC_p50": fixed_q(e.assign(wk=e.wkc), C, refC)[0],
                 "pct_imputed": 100 * ea.ow[ea.imputed].sum() / ea.ow.sum()}
            for thr, nm in [(1500, "1500"), (2000, "2000"), (2500, "2500"), (CAP - 0.005, "cap")]:
                v, s = ratio(e.ow * (e.wk >= thr), e.ow, e.hh); r["pct_ge_" + nm] = 100 * v; r["pct_ge_" + nm + "_se"] = 100 * s
            for nm, k in [("computer_eng", e.occ5 == "computer_engineering"), ("management", e.occ5 == "management"),
                          ("age_lt30", e.prtage < 30), ("advanced", e.adv), ("san_jose_cbsa", e.gtcbsa == 41940),
                          ("sf_oak_cbsa", e.gtcbsa == 41860)]:
                r["share_" + nm] = 100 * e.ow[k].sum() / e.ow.sum()
            rows.append(r)
    t = save(pd.DataFrame(rows), "5_pay_by_year")
    print("\nby year (non-imputed unless stated). pct_ge_* are shares at/above fixed NOMINAL weekly thresholds; identified in every year:")
    print(t[["area", "year", "n", "p25", "p50", "p50_se", "p50_incl_imputed", "p75_censored", "fixA_p50", "fixC_p50", "pct_ge_1500",
             "pct_ge_2000", "pct_ge_2000_se", "pct_ge_2500", "pct_ge_2500_se", "pct_ge_cap", "pct_ge_cap_se", "pct_imputed"]].round(1).to_string(index=False))
    print("\ncomposition of the Bay / US earnings sample by year (% of weighted sample):")
    print(t[["area", "year"] + [c for c in t if c.startswith("share_")]].round(1).to_string(index=False))
    # Bay 2024-26 decline by sub-group (share >= $2,500, and median censored), 2022-23 vs 2025-26
    rows = []
    for an in ["bay_area", "us_excl_bay"]:
        x = on[areas(on)[an]]
        grp = {"all": x.ow > 0, "SF-Oakland CBSA": x.gtcbsa == 41860, "San Jose CBSA": x.gtcbsa == 41940,
               "computer/engineering occ": x.occ5 == "computer_engineering", "management": x.occ5 == "management",
               "other occupations": ~x.occ5.isin(["computer_engineering", "management"]), "age 18-29": x.age3 == "18-29",
               "age 30-44": x.age3 == "30-44", "age 45-64": x.age3 == "45-64", "BA only": ~x.adv, "advanced": x.adv,
               "native": x.nat3 == "native", "foreign-born": x.nat3 != "native", "MIS 4": x.hrmis == 4, "MIS 8": x.hrmis == 8}
        for nm, k in grp.items():
            if an != "bay_area" and "CBSA" in nm:
                continue
            r = {"area": an, "group": nm}
            for lab, yk in [("2019", x.year == 2019), ("2022-23", x.year.isin([2022, 2023])), ("2024", x.year == 2024),
                            ("2025-26", x.year >= 2025)]:
                e = x[k & yk]
                v, s = ratio(e.ow * (e.wk >= 2500), e.ow, e.hh)
                r["n_" + lab] = len(e); r["ge2500_" + lab] = 100 * v; r["ge2500_se_" + lab] = 100 * s; r["p50c_" + lab] = wq(e.wkc, e.ow)
            r["d_ge2500_2223_to_2526"] = r["ge2500_2025-26"] - r["ge2500_2022-23"]
            r["d_se"] = np.hypot(r["ge2500_se_2025-26"], r["ge2500_se_2022-23"])
            rows.append(r)
    t = save(pd.DataFrame(rows), "5_pay_decline_by_group")
    print("\nshare earning >= $2,500/week and censored median, by sub-group:")
    print(t.round(1).to_string(index=False))


# ----------------------------------------------------------------------------------------------- 6 other
def sec6(d, g, m):
    rows = []
    for an in ["bay_area", "us_excl_bay", "rest_of_california"]:
        for p in PERIODS:
            x = g[areas(g)[an] & (g.per == p)]
            r = {"area": an, "period": p, "n": len(x)}
            lfw = x.w * x.lf; ew = x.w * x.emp
            for nm, num, den in [
                ("lfpr", x.w * x.lf, x.w), ("epop", x.w * x.emp, x.w),
                ("pt_econ_pct_emp", ew * x.prwkstat.isin([3, 6]), ew), ("pt_any_pct_emp", ew * x.prwkstat.isin([3, 4, 6, 7]), ew),
                ("selfemp_pct_emp", ew * x.peio1cow.isin([6, 7]), ew), ("selfemp_uninc_pct_emp", ew * (x.peio1cow == 7), ew),
                ("u6ish", x.w * (x.un | (x.emp & x.prwkstat.isin([3, 6]))), lfw),
                ("lf_under30", lfw * (x.prtage < 30), lfw), ("lf_50plus", lfw * (x.prtage >= 50), lfw),
                ("lf_foreign_born", lfw * (x.prcitshp >= 4), lfw), ("lf_noncitizen", lfw * (x.prcitshp == 5), lfw),
                ("lf_advanced", lfw * x.adv, lfw), ("lf_women", lfw * (x.pesex == 2), lfw), ("lf_married", lfw * x.pemaritl.isin([1, 2]), lfw),
                ("emp_computer_math", ew * (x.prdtocc1 == 3), ew), ("emp_comp_or_eng", ew * x.prdtocc1.isin([3, 4]), ew),
                ("emp_management", ew * (x.prdtocc1 == 1), ew), ("emp_info_or_profbus", ew * x.prmjind1.isin([7, 9]), ew),
                ("lfpr_women", x.w * x.lf * (x.pesex == 2), x.w * (x.pesex == 2)), ("lfpr_men", x.w * x.lf * (x.pesex == 1), x.w * (x.pesex == 1)),
                ("u_native", x.w * x.un * (x.prcitshp <= 3), lfw * (x.prcitshp <= 3)), ("u_foreign", x.w * x.un * (x.prcitshp >= 4), lfw * (x.prcitshp >= 4)),
            ]:
                e, s = ratio(num, den, x.hh); r[nm] = 100 * e; r[nm + "_se"] = 100 * s
            rows.append(r)
    t = save(pd.DataFrame(rows), "6_other_graduates")
    print("\n=== 6a. OTHER graduate indicators (%, se in CSV) ===")
    cols = [c for c in t.columns if not c.endswith("_se")]
    print(t[cols].round(1).T.to_string(header=False))
    # new vs old sample design: graduate unemployment in overlapping months
    rows = []
    for an in ["bay_area", "us_excl_bay"]:
        for lab, k in [("2024-01..2025-04 (all old)", g.ym.between(2024 * 12, 2025 * 12 + 3)),
                       ("2025-05..2026-07 old design", g.ym.between(2025 * 12 + 4, 2026 * 12 + 6) & ~g.new_design),
                       ("2025-05..2026-07 new design", g.ym.between(2025 * 12 + 4, 2026 * 12 + 6) & g.new_design),
                       ("2026-08..2026-11 (all new)", g.ym >= 2026 * 12 + 7)]:
            x = g[areas(g)[an] & k]
            rows.append({"area": an, "sample": lab} | {kk: v for kk, v in lf_stats(x).items() if kk.split("_se")[0] in ("n_lf", "n_unemp", "u", "exit")}
                        | {"lf_foreign_born": 100 * ratio(x.w * x.lf * (x.prcitshp >= 4), x.w * x.lf, x.hh)[0],
                           "lf_san_jose": 100 * ratio(x.w * x.lf * (x.gtcbsa == 41940), x.w * x.lf, x.hh)[0]})
    t = save(pd.DataFrame(rows), "6_sample_redesign_lf")
    print("\n--- graduates' unemployment, old vs new sample design ---")
    print(t.round(2).to_string(index=False))
    # matched U->E by education
    m["edu4"] = pd.Categorical.from_codes(np.select([m.peeduca < 39, m.peeduca == 39, m.peeduca < 43], [0, 1, 2], 3),
                                          ["1 <HS", "2 HS", "3 some college/AA", "4 BA+"])
    rows = []
    for an in ["bay_area", "us_excl_bay", "rest_of_california"]:
        for ed in list(m.edu4.cat.categories):
            for lab, k in [("2010-26", m.year > 0), ("2012-19", m.year.between(2012, 2019)), ("2022-26", m.year >= 2022)]:
                x = m[areas(m)[an] & (m.edu4 == ed) & k]
                f = flow_stats(x)
                rows.append({"area": an, "edu": ed, "window": lab, "n_U0": f["n_U0"], "UE": f["UE"], "UE_se": f["UE_se"], "UN": f["UN"],
                             "EU": f["EU"], "EU_se": f["EU_se"], "NU": f["NU"]})
    t = save(pd.DataFrame(rows), "6_flows_by_education")
    print("\n--- matched flows by education (% per month) ---")
    print(t.round(2).to_string(index=False))
    # non-graduates: is it a place effect?
    rows = []
    for an in ["bay_area", "us_excl_bay", "rest_of_california"]:
        for ed in list(d.edu4.cat.categories):
            for p in PERIODS:
                x = d[areas(d)[an] & (d.per == p) & (d.edu4 == ed)]
                r = {"area": an, "edu": ed, "period": p} | {k: v for k, v in lf_stats(x).items() if k.split("_se")[0] in
                                                           ("n_lf", "n_unemp", "u", "exit", "inflow", "long27")}
                rows.append(r)
    t = save(pd.DataFrame(rows), "6_by_education")
    print("\n=== 6b. BY EDUCATION: u and exit proxy, Bay vs US excl. Bay vs rest of CA ===")
    for v in ["u", "exit", "inflow"]:
        w = t.copy(); w["cell"] = w[v].map("{:.1f}".format) + " (" + w[v + "_se"].map("{:.1f}".format) + ")"
        print(f"\n--- {v} (se) ---")
        print(w.pivot(index=["edu", "area"], columns="period", values="cell")[PERIODS].to_string())


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    only = set(sys.argv[1:])
    d = load()
    print(f"loaded {len(d):,} person-months aged 18-64, {d.ym.nunique()} months, {d.year.min()}-{d.year.max()}")
    g = d[d.grad]
    o = org_sample(d)
    run = lambda k: not only or k in only
    if run("0"): sec0(g, o)
    if run("1"): sec1(g)
    if run("2"): sec2(g)
    m = match_flows(d) if (run("3") or run("4") or run("6")) else None
    mg = m[m.grad] if m is not None else None
    if run("3"): sec3(g, mg)
    if run("4"): sec4(g, o, mg, d)
    if run("5"): sec5(o)
    if run("6"): sec6(d, g, m if m is not None else match_flows(d))
