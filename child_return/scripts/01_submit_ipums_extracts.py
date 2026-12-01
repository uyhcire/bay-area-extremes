#!/usr/bin/env python3
"""Submit the IPUMS extracts used by the child-return inputs (Tasks 1, 2, 5-sibship).

Needs IPUMS_API_KEY. Writes extract ids to data/raw/child_return/extract_ids.json.
Usage: 01_submit_ipums_extracts.py [usa_census|usa_acs_a|usa_acs_b|usa_sibs|cps ...]   (default: all)
"""
import json, os, sys
from pathlib import Path
from ipumspy import IpumsApiClient, MicrodataExtract

OUT = Path("data/raw/child_return"); OUT.mkdir(parents=True, exist_ok=True)
IDS = OUT / "extract_ids.json"

# The API cannot case-select on BIRTHYR (continuous), so select on AGE with a range that
# covers every cohort window (widened one year each side) in each sample group; the exact
# cohort assignment is done locally.
def ages(lo, hi, width=3):
    return [str(a).zfill(width) for a in range(lo, hi + 1)]

USA_VARS = ["YEAR", "SAMPLE", "PERWT", "SLWT", "GQ", "AGE", "BIRTHYR", "BIRTHQTR", "SEX",
            "BPL", "EDUC", "INCWAGE", "INCBUS", "INCFARM", "INCBUS00", "INCEARN",
            "EMPSTAT", "CLASSWKR", "WKSWORK1", "WKSWORK2"]
# ACS has no INCBUS/INCFARM (combined INCBUS00 instead) and no sample-line weight.
ACS_VARS = [v for v in USA_VARS if v not in ("INCBUS", "INCFARM", "SLWT")]

DEFS = {
    "usa_census": dict(
        collection="usa",
        description="child-return: census 1940-2000 1% samples, ages 15-67 (all nativity; BPL kept)",
        samples=["us1940a", "us1950a", "us1960a", "us1970a", "us1980b", "us1990b", "us2000g"],
        variables=USA_VARS, select={"AGE": ages(15, 67)},
    ),
    # 1950 and 1960 asked one combined business+farm question: IPUMS variable INCBUSFM
    # (INCBUS/INCFARM/INCBUS00 do not exist for those samples). Merged on YEAR, SERIAL, PERNUM.
    "usa_selfemp5060": dict(
        collection="usa",
        description="child-return: 1950/1960 business+farm income (INCBUSFM), ages 15-67",
        samples=["us1950a", "us1960a"],
        variables=["YEAR", "SAMPLE", "PERWT", "SLWT", "AGE", "SEX", "INCBUSFM", "INCWAGE"],
        select={"AGE": ages(15, 67)},
    ),
    "usa_acs_a": dict(
        collection="usa",
        description="child-return: ACS 2001-2012, ages 37-67",
        samples=[f"us{y}a" for y in range(2001, 2013)],
        variables=ACS_VARS, select={"AGE": ages(37, 67)},
    ),
    "usa_acs_b": dict(
        collection="usa",
        description="child-return: ACS 2013-2024, ages 49-67",
        samples=[f"us{y}a" for y in range(2013, 2025)],
        variables=ACS_VARS, select={"AGE": ages(49, 67)},
    ),
    "usa_sibs": dict(
        collection="usa",
        description="child-return: co-resident sibship size seen by cohort children",
        samples=["us1930a", "us1940a", "us1950a", "us1960a", "us1970a"],
        variables=["YEAR", "SAMPLE", "PERWT", "GQ", "AGE", "BIRTHYR", "SEX", "BPL",
                   "NSIBS", "MOMLOC", "POPLOC", "RELATE"],
        select={"AGE": ages(5, 15)},
    ),
    # Hourly wages by sex and for private-household/child-care workers (Task 6), and
    # income by education/occupation of prime-age adults for scoring parents (Task 4).
    "usa_wages": dict(
        collection="usa",
        description="child-return: wages by sex/occupation and income by educ/occ, 1940-1980, ages 16-64",
        samples=["us1940a", "us1950a", "us1960a", "us1970a", "us1980b"],
        variables=["YEAR", "SAMPLE", "PERWT", "SLWT", "GQ", "AGE", "SEX", "BPL", "EDUC", "OCC1950",
                   "IND1950", "CLASSWKR", "EMPSTAT", "INCWAGE", "INCTOT", "FTOTINC", "WKSWORK1",
                   "WKSWORK2", "HRSWORK1", "HRSWORK2", "UHRSWORK", "NCHILD"],
        select={"AGE": ages(16, 64)},
    ),
    # Brief 2: children with their parents' own records attached (MOMLOC/POPLOC), 1940-1970.
    "usa_parents": dict(
        collection="usa",
        description="child-return brief 2: children 7-23 with parents' schooling, income, work attached",
        samples=["us1940a", "us1950a", "us1960a", "us1970a"],
        variables=["YEAR", "SAMPLE", "SERIAL", "PERNUM", "PERWT", "SLWT", "GQ", "AGE", "SEX", "BPL", "NSIBS",
                   "MOMLOC", "POPLOC", "EDUC", "HIGRADE", "INCWAGE", "INCTOT", "FTOTINC", "EMPSTAT", "CLASSWKR",
                   "WKSWORK1", "WKSWORK2", "HRSWORK1", "HRSWORK2"],
        attach={v: ["mother", "father"] for v in
                ["AGE", "BPL", "EDUC", "HIGRADE", "INCWAGE", "INCTOT", "FTOTINC", "EMPSTAT", "CLASSWKR",
                 "WKSWORK1", "WKSWORK2", "HRSWORK1", "HRSWORK2", "SLWT"]},
        select={"AGE": ages(7, 23)},
    ),
    "cps": dict(
        collection="cps",
        description="child-return: CPS ASEC 1962-2026 earnings, ages 15-67",
        samples=[f"cps{y}_03s" for y in range(1962, 2027)],
        variables=["YEAR", "ASECWT", "ASECFLAG", "HFLAG", "GQ", "AGE", "SEX", "BPL", "NATIVITY",
                   "EDUC", "INCWAGE", "INCBUS", "INCFARM", "INCLONGJ", "OINCWAGE",
                   "EMPSTAT", "CLASSWKR", "CLASSWLY", "WKSWORK1", "WKSWORK2"],
        select={"AGE": ages(15, 67, 2)},
    ),
}

def main(names):
    client = IpumsApiClient(os.environ["IPUMS_API_KEY"])
    ids = json.loads(IDS.read_text()) if IDS.exists() else {}
    for name in names:
        d = DEFS[name]
        ext = MicrodataExtract(collection=d["collection"], description=d["description"],
                               samples=d["samples"], variables=d["variables"])
        for var, vals in d["select"].items():
            ext.select_cases(var, vals)
        for var, who in d.get("attach", {}).items():
            ext.attach_characteristics(var, who)
        if "EDUC" in d["variables"] and d["collection"] == "usa":
            pass  # EDUCD (detailed) is delivered alongside EDUC by default in IPUMS USA
        client.submit_extract(ext)
        ids[name] = {"collection": d["collection"], "id": ext.extract_id}
        print(name, "->", d["collection"], ext.extract_id)
        IDS.write_text(json.dumps(ids, indent=1))

if __name__ == "__main__":
    main(sys.argv[1:] or list(DEFS))
