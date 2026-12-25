#!/usr/bin/env python3
"""Cross-check of the CPS "Bay Area graduate puzzle" with ACS 1-year PUMS.

Two steps:

  python3 -I analysis/bay_area_puzzle_acs.py build   [YEAR ...]
      Downloads the national person file (csv_pus.zip, ~600 MB a year) for each
      year, streams it straight out of the zip, keeps persons aged 18-64 and a
      slim column set (incl. the 80 replicate weights), writes
      data/raw/acs_pums_slim/acs_<YEAR>.parquet and deletes the zip.

  python3 -I analysis/bay_area_puzzle_acs.py analyze
      Writes analysis/output/bay_area_puzzle_acs_*.csv.

Geography: PUMAs are assigned to county groups with the official Census
tract-to-PUMA relationship files (2010 vintage for ACS 2012-2021, 2020 vintage
for ACS 2022+). A PUMA belongs to a region when more than half its tracts are in
the region's counties; for the nine Bay Area counties the nesting is exact in
both vintages (no PUMA straddles a Bay Area / non-Bay Area county line).

Standard errors: successive-difference replication with the 80 PUMS replicate
weights, var = (4/80) * sum_r (theta_r - theta)^2.
"""
import os
import sys
import time
import zipfile
import urllib.request

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLIM = os.path.join(ROOT, "data", "raw", "acs_pums_slim")
GEO = os.path.join(SLIM, "geo")
OUT = os.path.join(ROOT, "analysis", "output")
UA = "Mozilla/5.0 (compatible; research-script)"
YEARS = [2012, 2013, 2014, 2015, 2016, 2017, 2018, 2019, 2021, 2022, 2023, 2024]
REPW = ["PWGTP%d" % i for i in range(1, 81)]
KEEP = ["ST", "STATE", "PUMA", "PWGTP", "AGEP", "SEX", "SCHL", "SCH", "ESR", "MIG",
        "MIGSP", "NATIVITY", "CIT", "YOEP", "POBP", "WKHP", "WKW", "WKWN", "WKL",
        "FOD1P", "WAGP", "PERNP", "ADJINC", "COW", "OCCP", "INDP", "NWLK", "NWLA",
        "NWAB", "RAC1P", "HISP", "MAR", "DIS"] + REPW

# county groups: state FIPS -> county FIPS list
REGIONS = {
    "bay_area": {"06": ["001", "013", "041", "055", "075", "081", "085", "095", "097"]},
    "sf_sm_sc": {"06": ["075", "081", "085"]},          # SF + San Mateo + Santa Clara (tech core)
    "los_angeles": {"06": ["037", "059"]},
    "nyc": {"36": ["005", "047", "061", "081", "085"]},
    "ny_metro": {"36": ["005", "047", "061", "081", "085", "059", "103", "119", "087", "079"],
                 "34": ["003", "013", "017", "019", "023", "025", "027", "029", "031", "035", "037", "039"]},
    "boston": {"25": ["025", "017", "021", "009", "023"]},
    "seattle": {"53": ["033", "061", "053"]},
    "austin": {"48": ["453", "491", "209"]},
}
TRACT_REL = {
    2010: "https://www2.census.gov/geo/docs/maps-data/data/rel/2010_Census_Tract_to_2010_PUMA.txt",
    2020: "https://www2.census.gov/geo/docs/maps-data/data/rel2020/2020_Census_Tract_to_2020_PUMA.txt",
}


# --------------------------------------------------------------------------- download
def fetch(url, dest, tries=8):
    """Download with retry; reject HTML 'Request Rejected' pages."""
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r, open(dest + ".part", "wb") as f:
                ctype = r.headers.get("Content-Type", "")
                clen = int(r.headers.get("Content-Length", "0") or 0)
                while True:
                    b = r.read(1 << 22)
                    if not b:
                        break
                    f.write(b)
            size = os.path.getsize(dest + ".part")
            with open(dest + ".part", "rb") as f:
                head = f.read(600).lower()
            if "html" in ctype or b"<html" in head or b"request rejected" in head:
                raise IOError("HTML page instead of file")
            if clen and size != clen:
                raise IOError("short download %d of %d" % (size, clen))
            os.replace(dest + ".part", dest)
            return dest
        except Exception as e:  # noqa
            print("  retry %d %s: %s" % (k + 1, url, e), flush=True)
            time.sleep(min(15 * (k + 1), 120))
    raise SystemExit("failed: " + url)


def build_year(year):
    import pyarrow as pa
    import pyarrow.csv as pacsv
    import pyarrow.parquet as pq

    out = os.path.join(SLIM, "acs_%d.parquet" % year)
    if os.path.exists(out):
        print(year, "exists")
        return
    os.makedirs(SLIM, exist_ok=True)
    zdir = os.path.join(SLIM, "zip_%d" % year)
    os.makedirs(zdir, exist_ok=True)
    zpath = os.path.join(zdir, "csv_pus.zip")
    url = "https://www2.census.gov/programs-surveys/acs/data/pums/%d/1-Year/csv_pus.zip" % year
    if not os.path.exists(zpath):
        fetch(url, zpath)
    frames = []
    with zipfile.ZipFile(zpath) as z:
        names = sorted(n for n in z.namelist() if n.lower().endswith(".csv"))
        for n in names:
            with z.open(n) as fh:
                header = fh.readline().decode().strip().split(",")
            cols = [c for c in header if c.upper() in KEEP]
            # non-weight columns are read as strings and converted with to_numeric: some years
            # (e.g. 2014) carry blank-padded fields that Arrow's float parser rejects.
            types = {c: (pa.int32() if c.upper().startswith("PWGTP") else pa.string()) for c in cols}
            with z.open(n) as fh:
                rdr = pacsv.open_csv(
                    fh, read_options=pacsv.ReadOptions(block_size=1 << 26),
                    convert_options=pacsv.ConvertOptions(include_columns=cols, column_types=types,
                                                         strings_can_be_null=True))
                for batch in rdr:
                    d = batch.to_pandas()
                    d.columns = [c.upper() for c in d.columns]
                    for c in d.columns:
                        if not c.startswith("PWGTP"):
                            d[c] = pd.to_numeric(d[c], errors="coerce")
                    d = d[(d.AGEP >= 18) & (d.AGEP <= 64)]
                    frames.append(d)
            print("  ", year, n, sum(len(f) for f in frames), flush=True)
    df = pd.concat(frames, ignore_index=True)
    if "STATE" in df.columns and "ST" not in df.columns:
        df = df.rename(columns={"STATE": "ST"})
    for c in df.columns:
        if not c.startswith("PWGTP") and c not in ("WAGP", "PERNP", "ADJINC"):
            df[c] = df[c].astype("float32")
    df["YEAR"] = np.int16(year)
    df.to_parquet(out, index=False)
    os.remove(zpath)
    os.rmdir(zdir)
    print(year, "rows", len(df), "cols", len(df.columns), flush=True)


# --------------------------------------------------------------------------- geography
def puma_regions():
    """{vintage: DataFrame[ST, PUMA, region flags, share of tracts in region]}"""
    os.makedirs(GEO, exist_ok=True)
    res = {}
    rows = []
    for v, url in TRACT_REL.items():
        p = os.path.join(GEO, os.path.basename(url))
        if not os.path.exists(p):
            fetch(url, p)
        t = pd.read_csv(p, dtype=str, encoding="utf-8-sig")
        t["n"] = 1
        base = t.groupby(["STATEFP", "PUMA5CE"]).n.sum().rename("tracts").reset_index()
        for reg, spec in REGIONS.items():
            inreg = np.zeros(len(t), bool)
            for st, ctys in spec.items():
                inreg |= ((t.STATEFP == st) & t.COUNTYFP.isin(ctys)).values
            s = t.assign(x=inreg).groupby(["STATEFP", "PUMA5CE"]).x.mean().rename(reg + "_share").reset_index()
            base = base.merge(s)
            base[reg] = base[reg + "_share"] > 0.5
            sel = base[base[reg]]
            rows.append(dict(vintage=v, region=reg, n_pumas=len(sel),
                             n_pumas_not_fully_inside=int((sel[reg + "_share"] < 1).sum()),
                             n_pumas_partly_inside_but_excluded=int(((base[reg + "_share"] > 0) & ~base[reg]).sum()),
                             min_tract_share_of_included=float(sel[reg + "_share"].min())))
        base["ST"] = base.STATEFP.astype(int)
        base["PUMA"] = base.PUMA5CE.astype(int)
        res[v] = base
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "bay_area_puzzle_acs_puma_mapping_check.csv"), index=False)
    return res


def load(year, cols=None):
    df = pd.read_parquet(os.path.join(SLIM, "acs_%d.parquet" % year), columns=cols)
    return df


def add_regions(df, pr):
    v = 2010 if int(df.YEAR.iloc[0]) <= 2021 else 2020
    g = pr[v][["ST", "PUMA"] + list(REGIONS)]
    df = df.merge(g, on=["ST", "PUMA"], how="left")
    for r in REGIONS:
        df[r] = df[r].fillna(False).astype(bool)
    df["us"] = True
    df["us_ex_bay"] = ~df.bay_area
    df["rest_of_ca"] = (df.ST == 6) & ~df.bay_area
    df["us_ex_ca"] = df.ST != 6
    for nm, st in [("ny_state", 36), ("ma_state", 25), ("wa_state", 53), ("tx_state", 48)]:
        df[nm] = df.ST == st
    return df


ALLREG = ["bay_area", "sf_sm_sc", "rest_of_ca", "los_angeles", "us", "us_ex_bay", "us_ex_ca", "nyc", "ny_metro",
          "boston", "seattle", "austin", "ny_state", "ma_state", "wa_state", "tx_state"]


# --------------------------------------------------------------------------- estimators
def W(df):
    return df[["PWGTP"] + REPW].to_numpy(dtype="float64")


def sdr(est):
    """est: array of 81 estimates (full + 80 replicates) -> (theta, se)"""
    est = np.asarray(est, float)
    return est[0], float(np.sqrt(4.0 / 80.0 * np.nansum((est[1:] - est[0]) ** 2)))


def ratio(w, num, den):
    """81-vector of weighted ratio; num/den boolean or numeric arrays."""
    a = (w * np.asarray(num, float)[:, None]).sum(0)
    b = (w * np.asarray(den, float)[:, None]).sum(0)
    return a / np.where(b == 0, np.nan, b)


def wquant(x, w, q):
    o = np.argsort(x, kind="stable")
    x = x[o]
    cw = np.cumsum(w[o])
    return x[min(np.searchsorted(cw, q * cw[-1]), len(x) - 1)]


def wquant_reps(x, w, q):
    """Quantile for the full weight + 80 replicates (w: n x 81)."""
    o = np.argsort(x, kind="stable")
    x = x[o]
    cw = np.cumsum(w[o], axis=0)
    out = []
    for j in range(w.shape[1]):
        out.append(x[min(np.searchsorted(cw[:, j], q * cw[-1, j]), len(x) - 1)])
    return np.array(out)


def edu_group(schl):
    return np.select([schl >= 21, (schl >= 18) & (schl <= 20), (schl >= 16) & (schl <= 17), schl < 16],
                     ["ba_plus", "some_college", "hs_only", "lt_hs"], "na")


FOD_GROUPS = {11: "agriculture", 13: "environment", 14: "architecture", 15: "area/ethnic", 19: "communications",
              20: "communications", 21: "computer_it", 22: "other", 23: "education", 24: "engineering",
              25: "engineering", 26: "humanities_lang", 29: "other", 32: "law", 33: "humanities_lang",
              34: "humanities_lang", 35: "other", 36: "biology_life", 37: "math_stats", 38: "other",
              40: "interdisciplinary", 41: "other", 48: "humanities_lang", 49: "humanities_lang",
              50: "physical_sci", 51: "physical_sci", 52: "psychology", 53: "other", 54: "social_sci_policy",
              55: "social_sci", 56: "other", 57: "other", 59: "other", 60: "arts", 61: "health", 62: "business",
              64: "humanities_lang"}


def prep(df):
    y = int(df.YEAR.iloc[0])
    df["edu"] = edu_group(df.SCHL.to_numpy())
    df["emp"] = df.ESR.isin([1, 2])
    df["unemp"] = df.ESR == 3
    df["civ"] = df.ESR.isin([1, 2, 3, 6])
    df["lf"] = df.emp | df.unemp
    df["mig_state"] = (df.MIG == 3) & (df.MIGSP <= 56) & (df.MIGSP != df.ST)
    df["mig_abroad"] = df.MIG == 2
    df["mig_any_far"] = df.mig_state | df.mig_abroad
    df["moved_any"] = df.MIG.isin([2, 3])
    df["foreign"] = df.NATIVITY == 2
    df["noncit"] = df.CIT == 5
    df["recent_imm5"] = df.foreign & (df.YOEP >= y - 5)
    df["recent_imm10"] = df.foreign & (df.YOEP >= y - 10)
    df["adv_degree"] = df.SCHL >= 22
    df["enrolled"] = df.SCH.isin([2, 3])
    df["worked_12m"] = df.WKL == 1
    df["worked_1to5y"] = df.WKL == 2
    df["never_or_5y"] = df.WKL == 3
    if "WKWN" in df.columns and df.WKWN.notna().any():
        df["weeks"] = df.WKWN.fillna(0)
        df["fy"] = df.WKWN >= 50
    else:  # WKW categories: 1=50-52, 2=48-49, 3=40-47, 4=27-39, 5=14-26, 6=<14
        df["weeks"] = df.WKW.map({1: 51, 2: 48.5, 3: 43.5, 4: 33, 5: 20, 6: 7}).fillna(0)
        df["fy"] = df.WKW == 1
    df["ftfy"] = df.fy & (df.WKHP >= 35)
    df["fod"] = (df.FOD1P // 100).map(FOD_GROUPS).fillna("none")
    df["stem_fod"] = df.fod.isin(["computer_it", "engineering", "math_stats", "physical_sci", "biology_life"])
    df["age_grp"] = pd.cut(df.AGEP, [17, 24, 29, 39, 49, 64], labels=["18-24", "25-29", "30-39", "40-49", "50-64"]).astype(str)
    # computer & mathematical occupations (SOC 15): OCCP 1000-1240 in every vintage used here
    df["occ_computer"] = (df.OCCP >= 1000) & (df.OCCP <= 1240)
    # info (51) + prof/sci/tech (54) industries: INDP 6470-6780 and 7270-7490
    df["ind_tech"] = ((df.INDP >= 6470) & (df.INDP <= 6780)) | ((df.INDP >= 7270) & (df.INDP <= 7490))
    adj = df.ADJINC / 1e6
    df["wage"] = df.WAGP * adj
    df["earn"] = df.PERNP * adj
    return df


PERIODS = {"2012-15": [2012, 2013, 2014, 2015], "2016-19": [2016, 2017, 2018, 2019], "2021": [2021],
           "2022-23": [2022, 2023], "2024": [2024], "2012-19": list(range(2012, 2020)), "2021-24": [2021, 2022, 2023, 2024]}


def analyze():
    os.makedirs(OUT, exist_ok=True)
    pr = puma_regions()
    years = [y for y in YEARS if os.path.exists(os.path.join(SLIM, "acs_%d.parquet" % y))]
    print("years:", years)
    acc = {}      # (table, key...) -> dict of 81-vectors of sums, per year
    ur_rows, earn_rows, reg_rows = [], [], []
    sums = []     # per-year additive pieces for pooled tables: rows of dicts with 81-vectors
    for y in years:
        df = prep(add_regions(load(y), pr))
        df = df[df.civ]
        w_all = W(df)
        # ---- table 1: unemployment rates by region x edu
        for reg in ALLREG:
            m = df[reg].to_numpy()
            for edu in ["ba_plus", "hs_only", "some_college", "lt_hs", "all"]:
                me = m if edu == "all" else m & (df.edu.to_numpy() == edu)
                w = w_all[me]
                d = df[me]
                u = (w * d.unemp.to_numpy()[:, None]).sum(0)
                lf = (w * d.lf.to_numpy()[:, None]).sum(0)
                pop = w.sum(0)
                sums.append(dict(kind="ur", year=y, region=reg, edu=edu, sub="all", u=u, lf=lf, pop=pop,
                                 n_unemp=int(d.unemp.sum()), n_lf=int(d.lf.sum())))
        # ---- subgroup unemployment for graduates (bay vs us_ex_bay and a few metros)
        g = df[df.edu == "ba_plus"]
        wg = W(g)
        subs = {"all": np.ones(len(g), bool)}
        for a in ["18-24", "25-29", "30-39", "40-49", "50-64"]:
            subs["age " + a] = (g.age_grp == a).to_numpy()
        subs.update({
            "age 25-64": (g.AGEP >= 25).to_numpy(), "age 25-54": ((g.AGEP >= 25) & (g.AGEP <= 54)).to_numpy(),
            "men": (g.SEX == 1).to_numpy(), "women": (g.SEX == 2).to_numpy(),
            "native-born": (~g.foreign).to_numpy(), "foreign-born": g.foreign.to_numpy(),
            "non-citizen": g.noncit.to_numpy(), "immigrated <=5y": g.recent_imm5.to_numpy(),
            "moved from other state (1y)": g.mig_state.to_numpy(), "moved from abroad (1y)": g.mig_abroad.to_numpy(),
            "did not change state/country (1y)": (~g.mig_any_far).to_numpy(),
            "native-born, no interstate move, age 25-54": ((~g.foreign) & (~g.mig_any_far) & (g.AGEP >= 25) & (g.AGEP <= 54)).to_numpy(),
            "bachelor's only": (g.SCHL == 21).to_numpy(), "advanced degree": g.adv_degree.to_numpy(),
            "enrolled in school": g.enrolled.to_numpy(), "not enrolled": (~g.enrolled).to_numpy(),
            "STEM field of degree": g.stem_fod.to_numpy(), "non-STEM field of degree": (~g.stem_fod).to_numpy(),
            "Asian": (g.RAC1P == 6).to_numpy(), "white non-Hispanic": ((g.RAC1P == 1) & (g.HISP == 1)).to_numpy(),
        })
        for f in sorted(set(FOD_GROUPS.values())):
            subs["FOD " + f] = (g.fod == f).to_numpy()
        # last occupation/industry (asked of those who worked in past 5 years)
        subs["last/current occ: computer & math"] = g.occ_computer.to_numpy()
        subs["last/current occ: other"] = (~g.occ_computer & g.OCCP.notna()).to_numpy()
        subs["last/current ind: info + prof/sci/tech"] = g.ind_tech.to_numpy()
        subs["last/current ind: other"] = (~g.ind_tech & g.INDP.notna()).to_numpy()
        for reg in ["bay_area", "sf_sm_sc", "us_ex_bay", "rest_of_ca", "nyc", "ny_metro", "boston", "seattle", "austin", "los_angeles"]:
            m = g[reg].to_numpy()
            for sn, sm in subs.items():
                mm = m & sm
                w = wg[mm]
                d = g[mm]
                sums.append(dict(kind="sub", year=y, region=reg, edu="ba_plus", sub=sn,
                                 u=(w * d.unemp.to_numpy()[:, None]).sum(0), lf=(w * d.lf.to_numpy()[:, None]).sum(0),
                                 pop=w.sum(0), n_unemp=int(d.unemp.sum()), n_lf=int(d.lf.sum())))
        # ---- profile of unemployed vs employed graduates
        chars = ["mig_state", "mig_abroad", "mig_any_far", "moved_any", "foreign", "noncit", "recent_imm5", "recent_imm10",
                 "adv_degree", "enrolled", "worked_12m", "worked_1to5y", "never_or_5y", "stem_fod", "occ_computer", "ind_tech"]
        for a in ["18-24", "25-29", "30-39", "40-49", "50-64"]:
            g["age_" + a] = g.age_grp == a
            chars.append("age_" + a)
        for f in sorted(set(FOD_GROUPS.values())):
            g["fod_" + f] = g.fod == f
            chars.append("fod_" + f)
        g["female"] = g.SEX == 2
        g["asian"] = g.RAC1P == 6
        chars += ["female", "asian"]
        nums = ["AGEP", "weeks"]
        for reg in ["bay_area", "sf_sm_sc", "us_ex_bay", "rest_of_ca", "nyc", "boston", "seattle"]:
            for st, sm in [("unemployed", g.unemp.to_numpy()), ("employed", g.emp.to_numpy()),
                           ("labour_force", g.lf.to_numpy())]:
                mm = g[reg].to_numpy() & sm
                w = wg[mm]
                d = g[mm]
                rec = dict(kind="prof", year=y, region=reg, status=st, n=int(mm.sum()), pop=w.sum(0))
                for c in chars + nums:
                    rec[c] = (w * d[c].to_numpy(dtype=float)[:, None]).sum(0)
                sums.append(rec)
        # ---- regression-adjusted Bay Area gap (linear probability, graduates in the labour force, whole US)
        r = g[g.lf.to_numpy()]
        wr = wg[g.lf.to_numpy()]
        yv = r.unemp.to_numpy(dtype=float) * 100
        def dummies(series, drop):
            d = pd.get_dummies(series).astype(float)
            return d.drop(columns=[drop])
        blocks = {
            "m0_raw": [r[["bay_area"]].astype(float)],
            "m1_demog": [dummies(r.age_grp, "30-39"), (r.SEX == 2).astype(float).rename("female"),
                         r.adv_degree.astype(float), r.enrolled.astype(float)],
            "m2_origin_field": [r[["foreign", "noncit", "recent_imm5", "mig_state", "mig_abroad"]].astype(float),
                                dummies(r.fod, "business"), (r.RAC1P == 6).astype(float).rename("asian"),
                                (r.RAC1P == 2).astype(float).rename("black"), (r.HISP > 1).astype(float).rename("hisp")],
            "m3_last_job": [r[["occ_computer", "ind_tech"]].astype(float), r.OCCP.isna().astype(float).rename("no_job_5y")],
        }
        Xparts = [pd.Series(1.0, index=r.index, name="const")]
        for mname, bl in blocks.items():
            Xparts += bl
            X = pd.concat(Xparts, axis=1).to_numpy(dtype=float)
            X = X[:, np.abs(X).sum(0) > 0]          # drop empty dummy columns
            coefs = []
            for j in range(81):
                Xw = X * wr[:, j][:, None]
                coefs.append(np.linalg.solve(Xw.T @ X, Xw.T @ yv)[1])
            reg_rows.append(dict(year=y, model=mname, n=len(r), bay_coef_pp=coefs[0],
                                 se=float(np.sqrt(4 / 80 * np.sum((np.array(coefs[1:]) - coefs[0]) ** 2)))))
        del r, wr
        # ---- earnings of full-time full-year wage earners
        for edu in ["ba_plus", "hs_only"]:
            e = df[(df.edu == edu) & df.ftfy & df.emp & (df.wage > 0) & df.COW.isin([1, 2, 3, 4, 5])]
            we = W(e)
            for reg in ["bay_area", "sf_sm_sc", "rest_of_ca", "us", "us_ex_bay", "us_ex_ca", "nyc", "ny_metro",
                        "boston", "seattle", "austin", "los_angeles"]:
                m = e[reg].to_numpy()
                x = e.wage.to_numpy()[m]
                x2 = e.earn.to_numpy()[m]
                w = we[m]
                rec = dict(year=y, region=reg, edu=edu, n=int(m.sum()))
                for q, nm in [(0.25, "p25"), (0.5, "median"), (0.75, "p75"), (0.9, "p90")]:
                    rec["wage_" + nm], rec["wage_" + nm + "_se"] = sdr(wquant_reps(x, w, q))
                rec["wage_mean"], rec["wage_mean_se"] = sdr((w * x[:, None]).sum(0) / w.sum(0))
                rec["pernp_median"], rec["pernp_median_se"] = sdr(wquant_reps(x2, w, 0.5))
                rec["share_at_or_above_wagp_max"] = float((w[:, 0] * (e.WAGP.to_numpy()[m] >= np.nanmax(e.WAGP.to_numpy()[m]) * 0.999)).sum() / w[:, 0].sum())
                rec["wagp_max_unadj"] = float(np.nanmax(e.WAGP.to_numpy()[m]))
                earn_rows.append(rec)
        print("done", y, len(df), flush=True)
        del df, g, w_all, wg

    S = pd.DataFrame(sums)

    # ------------------------------------------------ table 1 (annual + pooled periods)
    def pooled(sub, yrs):
        s = sub[sub.year.isin(yrs)]
        if len(s) == 0 or set(yrs) - set(s.year):
            return None
        return s

    def ur_table(kind, key_cols):
        rows = []
        K = S[S.kind == kind]
        specs = [(str(y), [y]) for y in years] + [(p, ys) for p, ys in PERIODS.items() if len(ys) > 1]
        for keys, grp in K.groupby(key_cols):
            for pname, ys in specs:
                s = pooled(grp, ys)
                if s is None:
                    continue
                # pooled estimate = ratio of summed counts; replicate variance: years are independent samples,
                # so add per-year replicate deviations in quadrature.
                U = np.sum(np.stack(s.u.values), 0)
                L = np.sum(np.stack(s.lf.values), 0)
                P = np.sum(np.stack(s["pop"].values), 0)
                theta = U[0] / L[0] if L[0] else np.nan
                var = 0.0
                for _, r in s.iterrows():
                    Ur = U[0] - r.u[0] + r.u
                    Lr = L[0] - r.lf[0] + r.lf
                    var += 4 / 80 * np.sum((Ur[1:] / Lr[1:] - theta) ** 2)
                rows.append(dict(zip(key_cols, keys if isinstance(keys, tuple) else (keys,)),
                                 period=pname, unemp_rate=100 * theta, se=100 * np.sqrt(var),
                                 lfpr=100 * L[0] / P[0], n_unemp=int(s.n_unemp.sum()), n_lf=int(s.n_lf.sum()),
                                 wtd_unemp_per_year=U[0] / len(ys), wtd_lf_per_year=L[0] / len(ys)))
        return pd.DataFrame(rows)

    t1 = ur_table("ur", ["region", "edu"])
    t1.to_csv(os.path.join(OUT, "bay_area_puzzle_acs_unemployment_by_region_edu.csv"), index=False)
    t2 = ur_table("sub", ["region", "sub"])
    t2.to_csv(os.path.join(OUT, "bay_area_puzzle_acs_grad_unemployment_by_subgroup.csv"), index=False)

    # gaps Bay Area minus comparison (independent samples -> SEs add in quadrature)
    rows = []
    for edu in ["ba_plus", "hs_only", "some_college", "all"]:
        a = t1[(t1.region == "bay_area") & (t1.edu == edu)].set_index("period")
        for comp in ["us_ex_bay", "rest_of_ca", "us_ex_ca", "nyc", "ny_metro", "boston", "seattle", "austin", "los_angeles"]:
            b = t1[(t1.region == comp) & (t1.edu == edu)].set_index("period")
            for p in a.index:
                rows.append(dict(edu=edu, comparison=comp, period=p, bay=a.unemp_rate[p], comp=b.unemp_rate[p],
                                 gap_pp=a.unemp_rate[p] - b.unemp_rate[p],
                                 gap_se=np.hypot(a.se[p], b.se[p]), ratio=a.unemp_rate[p] / b.unemp_rate[p]))
    gaps = pd.DataFrame(rows)
    gaps["z"] = gaps.gap_pp / gaps.gap_se
    gaps.to_csv(os.path.join(OUT, "bay_area_puzzle_acs_unemployment_gaps.csv"), index=False)

    # ------------------------------------------------ regression-adjusted gap, averaged over periods
    RG = pd.DataFrame(reg_rows)
    rows = []
    for m, grp in RG.groupby("model"):
        for pname, ys in list(PERIODS.items()) + [("2012-24", years)]:
            x = grp[grp.year.isin(ys)]
            if set(ys) - set(x.year):
                continue
            rows.append(dict(model=m, period=pname, bay_coef_pp=x.bay_coef_pp.mean(),
                             se=float(np.sqrt((x.se ** 2).sum()) / len(x)), n=int(x.n.sum())))
    pd.concat([RG.assign(period=RG.year.astype(str)), pd.DataFrame(rows)]).to_csv(
        os.path.join(OUT, "bay_area_puzzle_acs_grad_unemployment_regression.csv"), index=False)

    # ------------------------------------------------ profile table
    P = S[S.kind == "prof"]
    rows = []
    cols = [c for c in P.columns if c not in ("kind", "year", "region", "edu", "sub", "u", "lf", "pop", "n_unemp", "n_lf", "status", "n")]
    for (reg, st), grp in P.groupby(["region", "status"]):
        for pname, ys in PERIODS.items():
            s = pooled(grp, ys)
            if s is None:
                continue
            Pop = np.sum(np.stack(s["pop"].values), 0)
            rec = dict(region=reg, status=st, period=pname, n=int(s.n.sum()))
            for c in cols:
                X = np.sum(np.stack(s[c].values), 0)
                theta = X[0] / Pop[0]
                var = 0.0
                for _, r in s.iterrows():
                    Xr = X[0] - r[c][0] + r[c]
                    Pr = Pop[0] - r["pop"][0] + r["pop"]
                    var += 4 / 80 * np.sum((Xr[1:] / Pr[1:] - theta) ** 2)
                scale = 1 if c in ("AGEP", "weeks") else 100
                rec[c] = scale * theta
                rec[c + "_se"] = scale * np.sqrt(var)
            rows.append(rec)
    prof = pd.DataFrame(rows).rename(columns={"AGEP": "mean_age", "AGEP_se": "mean_age_se",
                                              "weeks": "mean_weeks_worked_12m", "weeks_se": "mean_weeks_worked_12m_se"})
    prof.to_csv(os.path.join(OUT, "bay_area_puzzle_acs_grad_profile.csv"), index=False)

    # ------------------------------------------------ earnings
    E = pd.DataFrame(earn_rows)
    E.to_csv(os.path.join(OUT, "bay_area_puzzle_acs_ftfy_earnings.csv"), index=False)
    rows = []
    spans = [(2012, 2019), (2012, 2022), (2012, 2023), (2019, 2022), (2019, 2023), (2021, 2022), (2022, 2023),
             (2022, 2024), (2023, 2024), (2012, 2024)]
    for (reg, edu), grp in E.groupby(["region", "edu"]):
        gi = grp.set_index("year")
        for a, b in spans:
            if a in gi.index and b in gi.index:
                rec = dict(region=reg, edu=edu, start=a, end=b)
                for c in ["wage_median", "wage_mean", "wage_p90", "wage_p25", "pernp_median"]:
                    r = (gi[c][b] / gi[c][a]) ** (1 / (b - a)) - 1
                    rec[c + "_growth_pct_yr"] = 100 * r
                    if c + "_se" in gi:
                        rel = np.hypot(gi[c + "_se"][a] / gi[c][a], gi[c + "_se"][b] / gi[c][b])
                        rec[c + "_growth_se"] = 100 * rel / (b - a)
                rows.append(rec)
    G = pd.DataFrame(rows)
    G.to_csv(os.path.join(OUT, "bay_area_puzzle_acs_ftfy_earnings_growth.csv"), index=False)

    pd.set_option("display.width", 250, "display.max_rows", 500, "display.max_columns", 50)
    print(t1[(t1.edu == "ba_plus") & t1.region.isin(["bay_area", "us_ex_bay", "rest_of_ca"])].pivot(index="period", columns="region", values="unemp_rate").round(2))


def composition():
    """Is 'Bay Area above benchmark' specific to graduates? Shift-share on the education mix of the labour force.
    Reads the unemployment table written by analyze()."""
    t = pd.read_csv(os.path.join(OUT, "bay_area_puzzle_acs_unemployment_by_region_edu.csv"))
    edus = ["lt_hs", "hs_only", "some_college", "ba_plus"]
    rows = []
    for p in sorted(t.period.unique()):
        b = t[(t.region == "bay_area") & (t.period == p)].set_index("edu")
        u = t[(t.region == "us_ex_bay") & (t.period == p)].set_index("edu")
        sb = b.wtd_lf_per_year[edus] / b.wtd_lf_per_year[edus].sum()
        su = u.wtd_lf_per_year[edus] / u.wtd_lf_per_year[edus].sum()
        rows.append(dict(period=p, bay_all=b.unemp_rate["all"], us_all=u.unemp_rate["all"],
                         bay_grad_share_lf=100 * sb["ba_plus"], us_grad_share_lf=100 * su["ba_plus"],
                         bay_rates_at_us_mix=float((b.unemp_rate[edus] * su).sum()),
                         us_rates_at_bay_mix=float((u.unemp_rate[edus] * sb).sum()),
                         gap_actual=b.unemp_rate["all"] - u.unemp_rate["all"],
                         gap_within_edu_at_us_mix=float(((b.unemp_rate[edus] - u.unemp_rate[edus]) * su).sum()),
                         gap_from_mix=float((u.unemp_rate[edus] * (sb - su)).sum())
                         + float(((b.unemp_rate[edus] - u.unemp_rate[edus]) * (sb - su)).sum())))
    c = pd.DataFrame(rows)
    c.to_csv(os.path.join(OUT, "bay_area_puzzle_acs_composition_counterfactual.csv"), index=False)
    return c


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "analyze"
    if cmd == "build":
        for y in ([int(a) for a in sys.argv[2:]] or YEARS):
            build_year(y)
    elif cmd == "composition":
        print(composition().round(2).to_string(index=False))
    else:
        analyze()
        composition()
