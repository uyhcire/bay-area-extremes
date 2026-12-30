#!/usr/bin/env python3
"""Build a real-time panel: first print vs. first-annual-revision real GDP.

For every quarter t this records, from the Philadelphia Fed RTDSM vintages:
  * the FIRST print of real GDP growth and of each expenditure component's
    contribution to it (all taken from the same vintage, so same base year);
  * the same quantities in the TARGET vintage: Q4 of the calendar year after t,
    i.e. the first vintage that is guaranteed to include the first annual
    revision covering t (BEA's annual update is in July, or late September
    since 2024).

Contributions are approximated as 400 * dX_t / Y_{t-1} in percentage points of
annualized growth (imports enter with a minus sign; for inventories X is the
*change* in private inventories, so dX is its change). This is exact under the
pre-1996 fixed-weight accounts and a close approximation under chain weights.

Run scripts/download_rtdsm.sh first. Output: analysis/gdp_import_inventory/panel.csv
"""
import pathlib
import re
import sys

import pandas as pd

RAW = pathlib.Path("data/raw/philly_rtdsm")
OUT = pathlib.Path(__file__).with_name("panel.csv")
SERIES = {"gdp": "routput", "cons": "rcon", "bfi": "rinvbf", "resid": "rinvresid",
          "inv": "rinvchi", "exp": "rex", "imp": "rimp", "gov": "rg"}
# Vintages in which a comprehensive ("benchmark") revision first appears. These
# change definitions, so a target that straddles one is not a like-for-like truth.
BENCHMARKS = ["1976Q1", "1981Q1", "1986Q1", "1992Q1", "1996Q1", "1999Q4",
              "2004Q1", "2009Q3", "2013Q3", "2018Q3", "2023Q4"]


def load(stem):
    df = pd.read_excel(RAW / f"{stem}QvQd.xlsx")
    df.index = pd.PeriodIndex(df["DATE"].str.replace(":", ""), freq="Q")
    df = df.drop(columns="DATE").apply(pd.to_numeric, errors="coerce")
    cols = []
    for c in df.columns:
        yy, q = re.search(r"(\d\d)Q(\d)$", c).groups()
        year = int(yy) + (1900 if int(yy) >= 65 else 2000)
        cols.append(pd.Period(f"{year}Q{q}", freq="Q"))
    df.columns = pd.PeriodIndex(cols, freq="Q")
    return df


def contributions(data, t, v):
    """Growth and component contributions for quarter t as seen in vintage v."""
    y0 = data["gdp"].at[t - 1, v]
    out = {"gdp": 400 * (data["gdp"].at[t, v] / y0 - 1)}
    for k in SERIES:
        if k == "gdp":
            continue
        d = data[k].at[t, v] - data[k].at[t - 1, v]
        out[k] = (-1 if k == "imp" else 1) * 400 * d / y0
    return out


def main():
    if not RAW.exists():
        sys.exit("Run scripts/download_rtdsm.sh first.")
    data = {k: load(s) for k, s in SERIES.items()}
    gdp = data["gdp"]
    bench = [pd.Period(b, freq="Q") for b in BENCHMARKS]
    rows = []
    for t in gdp.index:
        seen = gdp.loc[t].dropna()
        if seen.empty or t - 1 not in gdp.index:
            continue
        v_first = seen.index[0]
        if v_first == gdp.columns[0]:
            continue  # quarter already existed in the earliest vintage: not a first print
        v_target = pd.Period(f"{t.year + 1}Q4", freq="Q")
        if v_target not in gdp.columns:
            continue
        first, final = contributions(data, t, v_first), contributions(data, t, v_target)
        row = {"quarter": str(t), "v_first": str(v_first), "v_target": str(v_target),
               "print_lag_q": (v_first - t).n,
               "benchmark_between": any(v_first < b <= v_target for b in bench)}
        row.update({f"{k}_first": x for k, x in first.items()})
        row.update({f"{k}_final": x for k, x in final.items()})
        rows.append(row)
    panel = pd.DataFrame(rows).dropna()
    panel.to_csv(OUT, index=False, float_format="%.4f")
    print(f"{len(panel)} quarters {panel.quarter.iloc[0]}..{panel.quarter.iloc[-1]} -> {OUT}")


if __name__ == "__main__":
    main()
