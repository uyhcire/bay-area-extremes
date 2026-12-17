"""Share of prime-age men (25-54) who did not work at all in the previous calendar year.

  python3 analysis/prime_age_men_nonwork.py [FIRST_SURVEY_YEAR] [LAST_SURVEY_YEAR]   # default 2023 2026

Source: CPS Annual Social and Economic Supplement public-use files (key-free),
https://www2.census.gov/programs-surveys/cps/datasets/<YEAR>/march/asecpub<yy>csv.zip (person file pppub<yy>.csv).
The March <YEAR> supplement asks about work in calendar year <YEAR>-1. Weighted by MARSUPWT.
Age is as of the March interview, as in the published series of this kind.
"""
import io, os, sys, urllib.request, zipfile
import pandas as pd

RAW, OUT = "data/raw/cps_asec", "analysis/output"


def person_file(y):
    path = f"{RAW}/asecpub{y % 100:02d}csv.zip"
    if not os.path.exists(path):
        os.makedirs(RAW, exist_ok=True)
        req = urllib.request.Request(f"https://www2.census.gov/programs-surveys/cps/datasets/{y}/march/asecpub{y % 100:02d}csv.zip",
                                     headers={"User-Agent": "research-script/1.0"})
        with urllib.request.urlopen(req, timeout=600) as r, open(path + ".part", "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        os.rename(path + ".part", path)
    z = zipfile.ZipFile(path)
    name = next(n for n in z.namelist() if n.lower().split("/")[-1].startswith("pppub") and n.lower().endswith(".csv"))
    keep = {"A_AGE", "A_SEX", "WKSWORK", "WORKYN", "MARSUPWT"}
    return pd.read_csv(io.BytesIO(z.read(name)), usecols=lambda c: c.upper() in keep).rename(columns=str.upper)


if __name__ == "__main__":
    y0 = int(sys.argv[1]) if len(sys.argv) > 1 else 2023
    y1 = int(sys.argv[2]) if len(sys.argv) > 2 else 2026
    rows = []
    for y in range(y0, y1 + 1):
        d = person_file(y)
        m = d[(d.A_SEX == 1) & d.A_AGE.between(25, 54) & (d.MARSUPWT > 0)]
        none = m.WKSWORK == 0
        p = m.MARSUPWT[none].sum() / m.MARSUPWT.sum()
        rows.append({"survey_year": y, "work_year": y - 1, "n_men_25_54": len(m), "pct_no_work": 100 * p,
                     "se_simple": 100 * (p * (1 - p) / len(m)) ** 0.5,          # ignores survey design; a floor
                     "pct_workyn_no": 100 * m.MARSUPWT[m.WORKYN == 2].sum() / m.MARSUPWT.sum()})
        print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(f"{OUT}/prime_age_men_nonwork.csv", index=False)
