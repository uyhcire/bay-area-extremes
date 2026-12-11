"""Unemployment exit rate by education (high school vs BA+), ages 18-64.

  python3 analysis/job_finding_longrun.py

Monthly exit rate from unemployment, approximated by the share of the unemployed
who have been unemployed for less than 5 weeks (in a steady state, inflows =
outflows, so new entrants / stock = exit hazard). Exits include leaving the
labour force, not only finding a job.

Sources: NBER MORG (outgoing rotation groups) 1979-88 (`prunecat`) and 1994-2024
(`prunedur`); the MORG extracts carry no duration variable for 1989-93. Census
basic monthly files 2024+, restricted to rotation groups 4 and 8 to match.
The 1994 redesign changed how duration is recorded for these rotation groups
(carried forward from the previous interview), which lowers the short-duration
share: levels are not comparable across 1994, the HS/BA ratio is more so.
"""
import io, os, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cps_org_build as b

MORG, OUT = "data/raw/nber_morg", "analysis/output"


def rates(edu, unemp, short, w, year, source):
    r = {"year": year, "source": source}
    for k, m in (("hs", edu == 1), ("ba", edu >= 3)):
        u = m & unemp
        p = w[u & short].sum() / w[u].sum(); n = int(u.sum())
        r[f"exit_{k}"] = 100 * p; r[f"n_unemp_{k}"] = n
        r[f"se_{k}"] = 100 * np.sqrt(p * (1 - p) / n)       # ignores weights/design; a floor
    r["ratio_ba_hs"] = r["exit_ba"] / r["exit_hs"]
    r["se_ratio"] = r["ratio_ba_hs"] * np.hypot(r["se_hs"] / r["exit_hs"], r["se_ba"] / r["exit_ba"])
    return r


def morg(year):
    it = pd.read_stata(f"{MORG}/morg{year % 100:02d}.dta", iterator=True, convert_categoricals=False)
    have = it.variable_labels()
    if "prunecat" not in have and "prunedur" not in have:
        return None
    d = it.read(columns=[c for c in ("age", "gradeat", "gradecp", "grade92", "esr", "lfsr94", "weight", "prunecat", "prunedur") if c in have])
    d = d[d.age.between(18, 64)]
    if "grade92" in d:
        e = d.grade92; edu = np.select([e <= 38, e == 39, e <= 42, e == 43], [0, 1, 2, 3], 4)
    else:
        yrs = d.gradeat - (d.gradecp == 2); edu = np.select([yrs < 12, yrs == 12, yrs < 16, yrs < 18], [0, 1, 2, 3], 4)
    if "prunedur" in d:
        un = d.lfsr94.isin([3, 4]) & d.prunedur.notna(); short = d.prunedur <= 4
    else:
        un = (d.esr == 3) & (d.prunecat > 0); short = d.prunecat == 1
    return rates(pd.Series(edu, index=d.index), un, short, d.weight.fillna(0), year, "nber_morg")


def census_month(ym):
    y, m = ym
    raw = b.fetch(f"{b.BASE}/{y}/basic/{b.MON[m - 1]}{y % 100:02d}pub.csv")
    if raw is None:
        return None
    keep = {"prtage", "peeduca", "pemlr", "pwcmpwgt", "prunedur", "hrmis"}
    d = pd.read_csv(io.BytesIO(raw), usecols=lambda c: c.lower() in keep, low_memory=False)
    d.columns = d.columns.str.lower()
    d = d.apply(pd.to_numeric, errors="coerce")
    return d[d.prtage.between(18, 64) & (d.pwcmpwgt > 0) & d.hrmis.isin([4, 8])].assign(year=y)


if __name__ == "__main__":
    rows = [r for r in (morg(y) for y in range(1979, 2025)) if r]
    today = pd.Timestamp.today()
    yms = [(y, m) for y in range(2024, today.year + 1) for m in range(1, 13) if (y, m) < (today.year, today.month)]
    with ThreadPoolExecutor(6) as ex:
        c = pd.concat([x for x in ex.map(census_month, yms) if x is not None], ignore_index=True)
    e = c.peeduca; c["edu"] = np.select([e <= 38, e == 39, e <= 42, e == 43], [0, 1, 2, 3], 4)
    for y, g in c.groupby("year"):
        rows.append(rates(g.edu, g.pemlr.isin([3, 4]) & (g.prunedur >= 0), g.prunedur <= 4, g.pwcmpwgt, int(y), "census_basic"))
    r = pd.DataFrame(rows); r.to_csv(f"{OUT}/job_finding_longrun.csv", index=False)
    pd.set_option("display.width", 200); print(r.round(2).to_string(index=False))
