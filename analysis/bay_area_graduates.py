"""Bay Area vs national labour-market slack and wage growth by education, 2010 -> latest month.

  python3 analysis/bay_area_graduates.py     # -> analysis/output/bay_area_graduates_{yearly,periods}.csv

Source: Census basic monthly CPS public-use files (key-free; fixed-width .dat.gz to 2019, CSV from 2020),
all eight rotation groups for labour-force status, outgoing rotation groups for earnings.
Slim per-month extracts are cached in data/raw/cps_basic_slim/.

Bay Area = CBSAs 41860 (San Francisco-Oakland), 41940 (San Jose), 42220 (Santa Rosa), 46700 (Vallejo),
34900 (Napa): the nine counties plus San Benito. Ages 18-64. HS = exactly high school; BA = bachelor's or more.

  u          unemployment rate (PWCMPWGT)
  exit       share of the unemployed with duration under 5 weeks (proxy for the monthly exit rate)
  wk_med     median usual weekly earnings, full-time (35+ usual hours) wage & salary workers, earnings not
             imputed (PWORWGT). A median is exact under top-coding while fewer than half are top-coded.
"""
import gzip, io, os, sys, zipfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cps_org_build as b

RAW, OUT = "data/raw/cps_basic_slim", "analysis/output"
BAY = [41860, 41940, 42220, 46700, 34900]
POS = {"hrmis": (63, 64), "gestfips": (93, 94), "gtcbsa": (96, 100), "prtage": (122, 123), "peeduca": (137, 138),
       "pemlr": (180, 181), "pehrusl1": (218, 219), "prunedur": (407, 409), "peio1cow": (432, 433),
       "prerelg": (498, 499), "ernwa": (527, 534), "pworwgt": (603, 612), "prwernal": (639, 640), "pwcmpwgt": (846, 855)}
CSV = {c: c for c in POS if c != "ernwa"} | {"prernwa": "ernwa", "pternwa": "ernwa"}


def month(ym):
    y, m = ym
    path = f"{RAW}/{y}_{m:02d}.parquet"
    if os.path.exists(path):
        return pd.read_parquet(path)
    stem = f"{b.BASE}/{y}/basic/{b.MON[m - 1]}{y % 100:02d}pub"
    if y >= 2020:
        raw = b.fetch(stem + ".csv")
        if raw is None:
            return None
        d = pd.read_csv(io.BytesIO(raw), usecols=lambda c: c.lower() in CSV, low_memory=False)
        d = d.rename(columns=lambda c: CSV[c.lower()])
    else:
        raw = b.fetch(stem + ".dat.gz")
        if raw is None:
            return None
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        else:                                   # the server sometimes rejects one .dat.gz; the .zip holds the same file
            z = zipfile.ZipFile(io.BytesIO(b.fetch(stem + ".zip")))
            raw = z.read(z.namelist()[0])
        d = pd.read_fwf(io.BytesIO(raw), colspecs=[(a - 1, z) for a, z in POS.values()], names=list(POS), header=None)
    d = d.apply(pd.to_numeric, errors="coerce")
    d = d[d.prtage.between(18, 64) & (d.pwcmpwgt > 0) & ((d.peeduca == 39) | (d.peeduca >= 43))]
    o = pd.DataFrame({"year": y, "month": m, "bay": d.gtcbsa.isin(BAY), "cbsa": d.gtcbsa.where(d.gtcbsa.isin(BAY), 0).astype("int32"),
                      "ba": d.peeduca >= 43, "emp": d.pemlr.isin([1, 2]), "un": d.pemlr.isin([3, 4]),
                      "short": d.pemlr.isin([3, 4]) & d.prunedur.between(0, 4), "wt": d.pwcmpwgt / 1e4})
    ok = (d.prerelg == 1) & d.pemlr.isin([1, 2]) & d.peio1cow.between(1, 5) & (d.ernwa > 0) & (d.pworwgt > 0) & (d.pehrusl1 >= 35)
    o["wk"] = (d.ernwa / 100).where(ok & (d.prwernal != 1)).astype("float32")
    o["wk_any"] = (d.ernwa / 100).where(ok).astype("float32")           # including imputed earnings
    o["orgwt"] = (d.pworwgt / 1e4).where(ok).astype("float32")
    os.makedirs(RAW, exist_ok=True)
    o.to_parquet(path, index=False)
    return o


def wmedian(x, w):
    k = np.argsort(x.values); c = np.cumsum(w.values[k])
    return float(x.values[k][np.searchsorted(c, c[-1] / 2)])


def summarise(g):
    r = {"n_lf": int((g.emp | g.un).sum()), "n_unemp": int(g.un.sum()),
         "u": 100 * g.wt[g.un].sum() / g.wt[g.emp | g.un].sum(),
         "exit": 100 * g.wt[g.short].sum() / g.wt[g.un].sum() if g.un.any() else np.nan}
    e = g[g.wk.notna()]
    r["n_wage"] = len(e); r["wk_med"] = wmedian(e.wk, e.orgwt) if len(e) else np.nan
    a = g[g.wk_any.notna()]
    r["wk_med_incl_imputed"] = wmedian(a.wk_any, a.orgwt) if len(a) else np.nan
    r["pct_at_old_cap"] = 100 * e.orgwt[e.wk >= 2884.61].sum() / e.orgwt.sum() if len(e) else np.nan
    return pd.Series(r)


if __name__ == "__main__":
    today = pd.Timestamp.today()
    yms = [(y, m) for y in range(2010, today.year + 1) for m in range(1, 13) if (y, m) < (today.year, today.month)]
    with ThreadPoolExecutor(6) as ex:
        d = pd.concat([x for x in ex.map(month, yms) if x is not None], ignore_index=True)
    d["area"] = np.where(d.bay, "bay_area", "rest_of_us")
    d["edu"] = np.where(d.ba, "ba", "hs")
    us = d.assign(area="us")
    full = pd.concat([d, us], ignore_index=True)
    yr = full.groupby(["area", "edu", "year"]).apply(summarise, include_groups=False).reset_index()
    yr.to_csv(f"{OUT}/bay_area_graduates_yearly.csv", index=False)
    full["period"] = pd.cut(full.year, [2009, 2011, 2015, 2019, 2021, 2023, 2026],
                            labels=["2010-11", "2012-15", "2016-19", "2020-21", "2022-23", "2024-26"])
    pr = full.groupby(["area", "edu", "period"], observed=True).apply(summarise, include_groups=False).reset_index()
    pr.to_csv(f"{OUT}/bay_area_graduates_periods.csv", index=False)
    pd.set_option("display.width", 220)
    print(d[d.bay].groupby(["year", "cbsa"]).size().unstack().loc[[2010, 2014, 2016, 2019, 2022, 2026]])
    print(yr[(yr.area != "rest_of_us")].round(2).to_string(index=False))
