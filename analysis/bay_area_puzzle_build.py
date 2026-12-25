"""Extended CPS basic-monthly extract for the Bay Area graduate puzzle (used by bay_area_puzzle_cps.py).

  python3 -I analysis/bay_area_puzzle_build.py            # download 2010-01 .. latest into data/raw/cps_basic_ext/
  python3 -I analysis/bay_area_puzzle_build.py verify     # parse Jan 2020 both ways (.dat.gz with POS vs .csv) and compare

Source: https://www2.census.gov/programs-surveys/cps/datasets/<YEAR>/basic/<mon><yy>pub.{dat.gz,zip,csv}
  2010-2019 fixed-width (.dat.gz, falling back to .zip when the server returns an HTML rejection page),
  2020+     CSV.
Keeps persons aged 18-64 with a positive composite weight. One parquet per month.
Positions (1-indexed inclusive) are from the official record layouts (jan10dd, may12dd, January 2013/2014/2015/2017
layouts, 2020 layout): identical in every era for every variable used here.
"""
import gzip, io, os, sys, time, urllib.request, urllib.error, zipfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd

OUT = "data/raw/cps_basic_ext"
BASE = "https://www2.census.gov/programs-surveys/cps/datasets"
MON = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
UA = "Mozilla/5.0 (compatible; research-script)"

POS = {
    "hrhhid": (1, 15), "hrmonth": (16, 17), "hryear4": (18, 21), "hrmis": (63, 64), "hrhhid2": (71, 75),
    "gestfips": (93, 94), "gtcbsa": (96, 100), "prtage": (122, 123), "pemaritl": (125, 126), "pesex": (129, 130),
    "peeduca": (137, 138), "ptdtrace": (139, 140), "pulineno": (147, 148), "pehspnon": (157, 158),
    "penatvty": (163, 165), "prcitshp": (172, 173), "prinusyr": (176, 177), "pemlr": (180, 181),
    "pehrusl1": (218, 219), "prftlf": (397, 398), "prunedur": (407, 409), "pruntype": (412, 413),
    "prwkstat": (416, 417), "peio1cow": (432, 433), "prdtind1": (472, 473), "prdtocc1": (476, 477),
    "prmjind1": (482, 483), "prmjocc1": (486, 487), "prerelg": (498, 499), "ernwa": (527, 534), "ptwk": (535, 535),
    "peschenr": (575, 576), "pworwgt": (603, 612), "prnmchld": (635, 636), "prwernal": (639, 640),
    "pwcmpwgt": (846, 855),
}
CSV = {c: c for c in POS if c != "ernwa"} | {"prernwa": "ernwa", "pternwa": "ernwa", "prinuyer": "prinusyr"}


def fetch(url, binary_magic=None):
    """GET with retries/backoff. Returns None on 404. If binary_magic is given, a body not starting with it
    (e.g. the server's HTML 'Request Rejected' page) counts as a failure."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    err = None
    for attempt in range(5):
        try:
            raw = urllib.request.urlopen(req, timeout=900).read()
            if binary_magic is not None and raw[: len(binary_magic)] != binary_magic:
                err = IOError(f"unexpected body for {url}: {raw[:60]!r}")
            elif binary_magic is None and raw[:200].lstrip().lower().startswith((b"<html", b"<!doctype")):
                err = IOError(f"HTML body for {url}")
            else:
                return raw
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            err = e
        except Exception as e:
            err = e
        time.sleep(5 * (attempt + 1))
    raise err


def read_fwf_bytes(raw):
    lines = raw.split(b"\n")
    lines = [l for l in lines if len(l) > 800]
    cols = {}
    for name, (a, z) in POS.items():
        s = np.char.strip(np.array([l[a - 1:z] for l in lines], dtype="S"))
        cols[name] = pd.to_numeric(pd.Series(s).str.decode("ascii"), errors="coerce")
    return pd.DataFrame(cols)


def read_month_fwf(y, m):
    stem = f"{BASE}/{y}/basic/{MON[m - 1]}{y % 100:02d}pub"
    try:
        raw = fetch(stem + ".dat.gz", b"\x1f\x8b")
        if raw is None:
            return None
        raw = gzip.decompress(raw)
    except IOError:
        z = zipfile.ZipFile(io.BytesIO(fetch(stem + ".zip", b"PK")))
        raw = z.read(z.namelist()[0])
    return read_fwf_bytes(raw)


def read_month_csv(y, m):
    stem = f"{BASE}/{y}/basic/{MON[m - 1]}{y % 100:02d}pub"
    raw = fetch(stem + ".csv")
    if raw is None:
        return None
    d = pd.read_csv(io.BytesIO(raw), usecols=lambda c: c.lower() in CSV, low_memory=False)
    d = d.rename(columns=lambda c: CSV[c.lower()])
    for c in POS:
        if c not in d:
            d[c] = np.nan          # e.g. prinusyr is absent from some CSV vintages
    return d[list(POS)].apply(pd.to_numeric, errors="coerce")


def build(ym):
    y, m = ym
    dst = f"{OUT}/{y}_{m:02d}.parquet"
    if os.path.exists(dst):
        return f"have {y}-{m:02d}"
    d = read_month_csv(y, m) if y >= 2020 else read_month_fwf(y, m)
    if d is None:
        return f"MISSING {y}-{m:02d}"
    assert d.hryear4.eq(y).all() and d.hrmonth.eq(m).all(), (y, m)
    d = d[d.prtage.between(18, 64) & (d.pwcmpwgt > 0)].reset_index(drop=True)
    for c in d:
        if c in ("hrhhid", "ernwa", "pworwgt", "pwcmpwgt"):
            d[c] = d[c].fillna(-1).astype("int64")
        else:
            d[c] = d[c].fillna(-9).astype("int32")
    d.to_parquet(dst + ".tmp", index=False)
    os.replace(dst + ".tmp", dst)
    return f"ok   {y}-{m:02d} n={len(d)}"


def verify():
    a = read_month_fwf(2020, 1)
    b = read_month_csv(2020, 1)
    print("rows", len(a), len(b))
    bad = 0
    # the two files list records in a different order and code blanks differently (-1 vs empty), so compare
    # after mapping blanks to -1 and sorting both on every column that exists in both
    cols = [c for c in POS if not b[c].isna().all()]
    for c in POS:
        if c not in cols:
            print(f"{c:10s} not in CSV -- cannot verify against CSV; fwf values: {a[c].value_counts().head(6).to_dict()}")
    a2 = a[cols].fillna(-1).sort_values(cols).reset_index(drop=True)
    b2 = b[cols].fillna(-1).sort_values(cols).reset_index(drop=True)
    for c in cols:
        same = (a2[c].values == b2[c].values).mean()
        print(f"{c:10s} share identical after joint sort: {same:.6f}")
        bad += same < 0.999999
    print("ALL VERIFIED" if not bad else f"{bad} MISMATCHED")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "verify":
        verify(); sys.exit()
    os.makedirs(OUT, exist_ok=True)
    today = pd.Timestamp.today()
    yms = [(y, m) for y in range(2010, today.year + 1) for m in range(1, 13) if (y, m) < (today.year, today.month)]
    with ThreadPoolExecutor(4) as ex:
        for msg in ex.map(build, yms):
            print(msg, flush=True)
