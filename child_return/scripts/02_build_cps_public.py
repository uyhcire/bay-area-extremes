#!/usr/bin/env python3
"""Harmonize the key-free public CPS ASEC files into one person file (ages 15-67).

  survey years 1980-2018: CEPR March CPS uniform extracts (ceprdata.org)
  survey years 2019-2026: Census Bureau public-use ASEC CSV (pppubYY.csv)
Output: data/raw/child_return/cps_public/cps_asec_1980_2026.parquet
Run with: python3 -I child_return/scripts/02_build_cps_public.py
"""
import io, sys, zipfile
from pathlib import Path
import numpy as np, pandas as pd

RAW = Path("data/raw/child_return")
OUT = RAW / "cps_public"; OUT.mkdir(exist_ok=True)

def cepr(year):
    z = zipfile.ZipFile(RAW / "cps_cepr" / f"cepr_march_{year}.zip")
    name = [n for n in z.namelist() if n.endswith(".dta")][0]
    want = ["year", "wgt", "age", "female", "forborn", "educ", "educ92",
            "incp_wag", "incp_wag_tc", "incp_senf", "incp_senf_tc", "incp_sefrm", "incp_sefrm_tc"]
    rd = pd.read_stata(io.BytesIO(z.read(name)), iterator=True, convert_categoricals=False)
    have = [c for c in want if c in rd.variable_labels()]
    d = pd.read_stata(io.BytesIO(z.read(name)), columns=have, convert_categoricals=False)
    for c in want:
        if c not in d: d[c] = np.nan
    d = d[(d.age >= 15) & (d.age <= 67)]
    # CEPR educ: 1 LTHS, 2 HS, 3 some college, 4 college, 5 advanced
    e = d.educ.map({1: "lt_hs", 2: "hs", 3: "some_college", 4: "ba_plus", 5: "ba_plus"})
    return pd.DataFrame({
        "year": year, "age": d.age.astype("int16"), "sex": np.where(d.female == 1, 2, 1).astype("int8"),
        "educ4": e, "native": np.where(d.forborn.isna(), np.nan, 1 - d.forborn),
        "incwage": d.incp_wag, "incse_nonfarm": d.incp_senf, "incfarm": d.incp_sefrm,
        "tc_wage": d.incp_wag_tc, "tc_senf": d.incp_senf_tc, "tc_farm": d.incp_sefrm_tc,
        "wgt": d.wgt, "src": "CEPR"})

def census(year):
    yy = str(year)[2:]
    z = zipfile.ZipFile(RAW / "cps_census" / f"asecpub{yy}csv.zip")
    name = [n for n in z.namelist() if n.lower().split("/")[-1].startswith("pppub")][0]
    hdr = pd.read_csv(z.open(name), nrows=0).columns
    want = ["A_AGE", "A_SEX", "A_HGA", "PRCITSHP", "PENATVTY", "WSAL_VAL", "SEMP_VAL", "FRSE_VAL",
            "MARSUPWT", "TCERNVAL", "TCWSVAL", "TCSEVAL", "TCFFMVAL", "ERN_VAL", "ERN_SRCE", "ERN_YN",
            "WS_VAL", "SE_VAL", "FRM_VAL"]
    d = pd.read_csv(z.open(name), usecols=[c for c in want if c in hdr])
    d = d[(d.A_AGE >= 15) & (d.A_AGE <= 67)]
    g = d.A_HGA  # 31-38 <HS, 39 HS/GED, 40-42 some college/associate, 43-46 BA+
    e = pd.Series(np.select([g <= 38, g == 39, g <= 42, g >= 43],
                            ["lt_hs", "hs", "some_college", "ba_plus"], default=None), index=d.index)
    def col(c): return d[c] if c in d else np.nan
    return pd.DataFrame({
        "year": year, "age": d.A_AGE.astype("int16"), "sex": d.A_SEX.astype("int8"),
        "educ4": e, "native": (d.PENATVTY == 57).astype(float),  # born in the 50 states/DC
        "incwage": d.WSAL_VAL, "incse_nonfarm": d.SEMP_VAL, "incfarm": d.FRSE_VAL,
        "tc_wage": col("TCWSVAL"), "tc_senf": col("TCSEVAL"), "tc_farm": col("TCFFMVAL"),
        "wgt": d.MARSUPWT / 100.0, "src": "Census"})

if __name__ == "__main__":
    parts = []
    for y in range(1980, 2027):
        f = cepr if y <= 2018 else census
        p = f(y); parts.append(p)
        m = p[(p.age.between(25, 54)) & (p.sex == 1)]
        print(y, len(p), f"pop15-67={p.wgt.sum()/1e6:.1f}M native_known={p.native.notna().mean():.2f}",
              f"men25-54 mean wage={np.average(m.incwage.fillna(0), weights=m.wgt):.0f}",
              f"max wage={p.incwage.max():.0f} tc_wage share={(p.tc_wage.fillna(0) > 0).mean():.4f}",
              f"educNA={p.educ4.isna().mean():.3f}", flush=True)
    pd.concat(parts, ignore_index=True).to_parquet(OUT / "cps_asec_1980_2026.parquet")
