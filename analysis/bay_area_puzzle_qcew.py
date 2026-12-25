#!/usr/bin/env python3
"""Administrative cross-check of the CPS "Bay Area graduate puzzle".

Part A - QCEW (BLS, UI tax records; wages include bonuses, exercised options and
vested RSUs): average weekly wage and employment, nine Bay Area counties vs US,
2010 -> latest, total (own 0), private (own 5), and private NAICS 51 / 54.
  * 2014+   : open-data API  https://data.bls.gov/cew/data/api/<Y>/<a|Q>/area/<FIPS>.csv
  * 2010-13 : the API has dropped these years (404), so the script reads the
              needed area files out of the bulk <Y>_annual_by_area.zip instead.
Part B - LAUS local unemployment via FRED CSV (county unemployed / employed
levels LAUCN<fips>0000000004 / ...5, not seasonally adjusted), aggregated to the
nine counties, vs the US (UNRATENSA) and California (CAURN).

Run:  python3 -I analysis/bay_area_puzzle_qcew.py
Outputs: analysis/output/bay_area_puzzle_qcew_*.csv, bay_area_puzzle_laus_*.csv
"""
import io
import os
import time
import zipfile
import subprocess
import urllib.request
import urllib.error

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw", "qcew_puzzle")
RAWL = os.path.join(ROOT, "data", "raw", "laus_puzzle")
OUT = os.path.join(ROOT, "analysis", "output")
UA = "Mozilla/5.0 (compatible; research-script)"
BAY = {"06001": "Alameda", "06013": "Contra Costa", "06041": "Marin", "06055": "Napa", "06075": "San Francisco",
       "06081": "San Mateo", "06085": "Santa Clara", "06095": "Solano", "06097": "Sonoma"}
AREAS = list(BAY) + ["US000", "06000"]
YEARS = list(range(2010, 2027))
SERIES = {  # label -> (own_code, industry_code)
    "total_all_own": (0, "10"), "private": (5, "10"), "private_naics51_information": (5, "51"),
    "private_naics54_prof_sci_tech": (5, "54"),
    "private_naics5112_software_publ": (5, "5112"), "private_naics5415_computer_systems_design": (5, "5415"),
    "private_naics722_food_service": (5, "722"),
}


def get(url, dest, tries=6, ok404=False):
    if os.path.exists(dest):
        return dest
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=180) as r:
                b = r.read()
            if b[:200].lstrip().lower().startswith((b"<!doctype", b"<html")):
                raise IOError("HTML instead of data")
            with open(dest, "wb") as f:
                f.write(b)
            return dest
        except urllib.error.HTTPError as e:
            if e.code == 404 and ok404:
                return None
            err = e
        except Exception as e:  # noqa
            err = e
        print("  retry", k + 1, url, err, flush=True)
        time.sleep(5 * (k + 1))
    raise SystemExit("failed " + url)


def qcew_area(year, period, area):
    """period: 'a' or 1..4. Returns DataFrame or None."""
    dest = os.path.join(RAW, "%d_%s_%s.csv" % (year, period, area))
    if not os.path.exists(dest):
        p = get("https://data.bls.gov/cew/data/api/%d/%s/area/%s.csv" % (year, period, area), dest, ok404=True)
        if p is None and period == "a" and year <= 2013:
            z = os.path.join(RAW, "bulk", "%d_annual_by_area.zip" % year)
            get("https://data.bls.gov/cew/data/files/%d/csv/%d_annual_by_area.zip" % (year, year), z)
            with zipfile.ZipFile(z) as zf:
                for a in AREAS:
                    m = [n for n in zf.namelist() if (".annual %s " % a) in n]
                    assert len(m) == 1, (year, a, m)
                    with open(os.path.join(RAW, "%d_a_%s.csv" % (year, a)), "wb") as f:
                        f.write(zf.read(m[0]))
            os.remove(z)
        elif p is None:
            return None
    d = pd.read_csv(dest, dtype={"area_fips": str, "industry_code": str})
    return d


def qcew():
    rows = []
    for y in YEARS:
        for area in AREAS:
            d = qcew_area(y, "a", area)
            if d is not None:
                for lab, (own, ind) in SERIES.items():
                    s = d[(d.own_code == own) & (d.industry_code == ind)]
                    if len(s) == 0:
                        continue
                    s = s.iloc[0]
                    rows.append(dict(year=y, period="A", area=area, series=lab, emp=s.annual_avg_emplvl,
                                     wages=s.total_annual_wages, weeks=52, disc=str(s.disclosure_code)))
            for q in (1, 2, 3, 4):
                if y < 2014:
                    continue
                d = qcew_area(y, q, area)
                if d is None:
                    continue
                for lab, (own, ind) in SERIES.items():
                    s = d[(d.own_code == own) & (d.industry_code == ind)]
                    if len(s) == 0:
                        continue
                    s = s.iloc[0]
                    rows.append(dict(year=y, period="Q%d" % q, area=area, series=lab,
                                     emp=(s.month1_emplvl + s.month2_emplvl + s.month3_emplvl) / 3,
                                     wages=s.total_qtrly_wages, weeks=13, disc=str(s.disclosure_code)))
        print("qcew", y, flush=True)
    R = pd.DataFrame(rows)
    R["suppressed"] = R.disc.str.strip().eq("N")
    R.to_csv(os.path.join(OUT, "bay_area_puzzle_qcew_county_raw.csv"), index=False)

    R["grp"] = np.where(R.area.isin(BAY), "bay_area_9", np.where(R.area == "US000", "us", "california"))
    core = R[R.area.isin(["06075", "06081", "06085"])].assign(grp="sf_sm_sc")
    R2 = pd.concat([R, core])
    # suppressed county cells have emp=wages=0: report how many, drop from both numerator and denominator
    A = (R2.groupby(["grp", "series", "year", "period"])
         .agg(emp=("emp", "sum"), wages=("wages", "sum"), weeks=("weeks", "first"), n_suppressed=("suppressed", "sum"))
         .reset_index())
    A["avg_wkly_wage"] = A.wages / A.emp / A.weeks
    A.to_csv(os.path.join(OUT, "bay_area_puzzle_qcew_aggregates.csv"), index=False)

    ann = A[A.period == "A"]
    wide = ann.pivot_table(index=["series", "year"], columns="grp", values=["avg_wkly_wage", "emp"])
    wide.columns = ["%s_%s" % c for c in wide.columns]
    wide = wide.reset_index()
    for g in ["bay_area_9", "sf_sm_sc", "us", "california"]:
        wide["wage_growth_pct_" + g] = wide.groupby("series")["avg_wkly_wage_" + g].pct_change() * 100
        wide["emp_growth_pct_" + g] = wide.groupby("series")["emp_" + g].pct_change() * 100
    wide["bay_to_us_wage_ratio"] = wide.avg_wkly_wage_bay_area_9 / wide.avg_wkly_wage_us
    wide.to_csv(os.path.join(OUT, "bay_area_puzzle_qcew_annual.csv"), index=False)

    # annualised growth over spans, and over the CPS period definitions (period = pooled wages / pooled emp-weeks)
    rows = []
    last = int(ann.year.max())
    spans = [(2010, 2019), (2010, 2022), (2011, 2022), (2019, 2022), (2019, 2021), (2021, 2022), (2022, 2023),
             (2023, 2024), (2024, last), (2022, last), (2021, last), (2010, last)]
    for (g, s), grp in ann.groupby(["grp", "series"]):
        gi = grp.set_index("year")
        for a, b in spans:
            if a in gi.index and b in gi.index and b > a:
                rows.append(dict(grp=g, series=s, kind="span", start=str(a), end=str(b),
                                 wage_growth_pct_yr=100 * ((gi.avg_wkly_wage[b] / gi.avg_wkly_wage[a]) ** (1 / (b - a)) - 1),
                                 emp_growth_pct_yr=100 * ((gi.emp[b] / gi.emp[a]) ** (1 / (b - a)) - 1)))
        pers = {"2010-11": [2010, 2011], "2012-15": [2012, 2013, 2014, 2015], "2016-19": [2016, 2017, 2018, 2019],
                "2020-21": [2020, 2021], "2022-23": [2022, 2023], "2024-%d" % (last % 100): list(range(2024, last + 1))}
        lev = {}
        for p, ys in pers.items():
            x = gi.loc[[y for y in ys if y in gi.index]]
            lev[p] = (x.wages.sum() / (x.emp.sum() * 52), np.mean(ys), x.emp.mean())
        names = list(pers)
        for a, b in [(names[0], names[4]), (names[4], names[5]), (names[0], names[2]), (names[2], names[4])]:
            dt = lev[b][1] - lev[a][1]
            rows.append(dict(grp=g, series=s, kind="cps_period", start=a, end=b,
                             wage_growth_pct_yr=100 * ((lev[b][0] / lev[a][0]) ** (1 / dt) - 1),
                             emp_growth_pct_yr=100 * ((lev[b][2] / lev[a][2]) ** (1 / dt) - 1)))
    G = pd.DataFrame(rows)
    G.to_csv(os.path.join(OUT, "bay_area_puzzle_qcew_growth.csv"), index=False)

    # quarterly: year-over-year growth of same quarter (wages are very seasonal: Q1 bonuses / RSU vests)
    Q = A[A.period != "A"].sort_values(["grp", "series", "period", "year"]).copy()
    Q["wage_yoy_pct"] = Q.groupby(["grp", "series", "period"]).avg_wkly_wage.pct_change() * 100
    Q["emp_yoy_pct"] = Q.groupby(["grp", "series", "period"]).emp.pct_change() * 100
    Q[Q.year >= 2019].to_csv(os.path.join(OUT, "bay_area_puzzle_qcew_quarterly_yoy.csv"), index=False)
    return wide, G, Q


def fred(series):
    """FRED drops Python's urllib connections, so shell out to curl (its default User-Agent)."""
    dest = os.path.join(RAWL, series + ".csv")
    os.makedirs(RAWL, exist_ok=True)
    for k in range(6):
        if os.path.exists(dest) and open(dest).readline().startswith("observation_date"):
            break
        subprocess.run(["curl", "-sL", "--max-time", "120", "-o", dest,  # default curl UA: FRED rejects browser-like ones
                        "https://fred.stlouisfed.org/graph/fredgraph.csv?id=" + series], check=False)
        time.sleep(1 + 5 * k)
    else:
        raise SystemExit("failed FRED " + series)
    d = pd.read_csv(dest)
    d.columns = ["date", "value"]
    d["date"] = pd.to_datetime(d.date)
    d["value"] = pd.to_numeric(d.value, errors="coerce")
    return d.set_index("date").value


def laus():
    U = pd.DataFrame({c: fred("LAUCN%s0000000004" % c) for c in BAY})
    E = pd.DataFrame({c: fred("LAUCN%s0000000005" % c) for c in BAY})
    idx = U.dropna().index.intersection(E.dropna().index)
    U, E = U.loc[idx], E.loc[idx]
    m = pd.DataFrame({"bay_unemployed": U.sum(1), "bay_employed": E.sum(1)})
    core = ["06075", "06081", "06085"]
    m["bay_area_9_ur"] = 100 * m.bay_unemployed / (m.bay_unemployed + m.bay_employed)
    m["sf_sm_sc_ur"] = 100 * U[core].sum(1) / (U[core].sum(1) + E[core].sum(1))
    for c, nm in BAY.items():
        m["ur_" + nm.lower().replace(" ", "_")] = 100 * U[c] / (U[c] + E[c])
    for s, nm in [("UNRATENSA", "us_ur_nsa"), ("CAURN", "ca_ur_nsa"), ("SANF806URN", "sf_oak_msa_ur_nsa"),
                  ("SANJ906URN", "sj_msa_ur_nsa"), ("LNU04027662", "us_ba_plus_25up_ur_nsa"),
                  ("LNU04027660", "us_hs_only_25up_ur_nsa")]:
        m[nm] = fred(s).reindex(m.index)
    m = m[m.index >= "2010-01-01"]
    m.to_csv(os.path.join(OUT, "bay_area_puzzle_laus_monthly.csv"))
    cols = ["bay_area_9_ur", "sf_sm_sc_ur", "us_ur_nsa", "ca_ur_nsa", "sf_oak_msa_ur_nsa", "sj_msa_ur_nsa",
            "us_ba_plus_25up_ur_nsa", "us_hs_only_25up_ur_nsa"] + [c for c in m.columns if c.startswith("ur_")]
    y = m[cols].groupby(m.index.year).mean()
    y["n_months"] = m.groupby(m.index.year).size()
    y["bay_minus_us"] = y.bay_area_9_ur - y.us_ur_nsa
    y["bay_over_us"] = y.bay_area_9_ur / y.us_ur_nsa
    y.index.name = "year"
    y.to_csv(os.path.join(OUT, "bay_area_puzzle_laus_annual.csv"))
    per = pd.cut(m.index.year, [2009, 2011, 2015, 2019, 2021, 2023, 2026],
                 labels=["2010-11", "2012-15", "2016-19", "2020-21", "2022-23", "2024-26"])
    p = m[cols[:8]].groupby(np.asarray(per)).mean()
    p["bay_minus_us"] = p.bay_area_9_ur - p.us_ur_nsa
    p["bay_over_us"] = p.bay_area_9_ur / p.us_ur_nsa
    p["last_month"] = pd.Series(m.index, index=np.asarray(per)).groupby(level=0).max().dt.strftime("%Y-%m")
    p.index.name = "period"
    p.to_csv(os.path.join(OUT, "bay_area_puzzle_laus_periods.csv"))
    return y, p


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    pd.set_option("display.width", 250, "display.max_rows", 500, "display.max_columns", 50)
    y, p = laus()
    print(p.round(2))
    print(y[["bay_area_9_ur", "sf_sm_sc_ur", "us_ur_nsa", "ca_ur_nsa", "bay_minus_us", "n_months"]].round(2))
    wide, G, Q = qcew()
    for s in SERIES:
        w = wide[wide.series == s]
        print("\n==", s)
        print(w[["year", "avg_wkly_wage_bay_area_9", "avg_wkly_wage_sf_sm_sc", "avg_wkly_wage_us", "wage_growth_pct_bay_area_9",
                 "wage_growth_pct_sf_sm_sc", "wage_growth_pct_us", "emp_growth_pct_bay_area_9", "emp_growth_pct_us",
                 "bay_to_us_wage_ratio"]].round(2).to_string(index=False))
    print(G[G.grp.isin(["bay_area_9", "us", "sf_sm_sc"])].pivot_table(index=["series", "kind", "start", "end"], columns="grp",
                                                           values=["wage_growth_pct_yr", "emp_growth_pct_yr"]).round(2))
