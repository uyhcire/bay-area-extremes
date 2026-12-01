#!/usr/bin/env python3
"""Task 3 step 1: harmonise NHIS 1986-2018 person files with the public-use
Linked Mortality Files (follow-up through 2019-12-31).

Run:  python3 -I child_return/scripts/task3_01_build_person_file.py
Reads (all downloaded this session from ftp.cdc.gov, see task3_00_download.sh):
  data/raw/child_return/task3/nhis_person/<yr>/PERSONSX.DAT   fixed width
  data/raw/child_return/task3/nhis_prog/<yr>/personsx.sas     layouts (parsed as text only)
  data/raw/child_return/task3/lmf/NHIS_<yr>_MORT_2019_PUBLIC.dat
Writes data/raw/child_return/task3/derived/persons_25plus.csv.gz (one row per
person aged 25+ at interview with a usable birth year) and a per-year QA table.
"""
import os, sys, glob, gzip, csv, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from task3_layout import parse_sas_input

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
RAW = os.path.join(ROOT, "data", "raw", "child_return", "task3")
OUT = os.path.join(RAW, "derived")
os.makedirs(OUT, exist_ok=True)

def person_path(y):
    c = [p for p in glob.glob(os.path.join(RAW, "nhis_person", str(y), "*"))
         if p.lower().endswith(".dat")]
    assert len(c) == 1, c
    return c[0]

def sl(L, name):
    s, e = L[name]
    return slice(s - 1, e)

def educ4(y, code):
    """Map NHIS education code to 4 groups. Returns '' when unknown."""
    if code is None:
        return ""
    if y <= 1996:            # EDUC = years of school completed, 00-18, 19 unknown
        if code <= 11: return "lt_hs"
        if code == 12: return "hs"
        if code <= 15: return "some_college"
        if code <= 18: return "ba_plus"
        return ""
    else:                    # EDUC (1997-2003) / EDUC1 (2004+): credential based
        if code <= 12: return "lt_hs"       # incl. '12th grade, no diploma'
        if code <= 14: return "hs"          # HS graduate, GED
        if code <= 17: return "some_college"  # some college, AA
        if code <= 21: return "ba_plus"
        return ""            # 96-99

def toint(s):
    s = s.strip()
    return int(s) if s.isdigit() else None

def read_lmf(y):
    d = {}
    with open(os.path.join(RAW, "lmf", f"NHIS_{y}_MORT_2019_PUBLIC.dat"), encoding="latin-1") as f:
        for ln in f:
            pid = ln[0:14]
            elig = toint(ln[14:15]); mort = toint(ln[15:16])
            dq = toint(ln[21:22]); dy = toint(ln[22:26])
            w = ln[26:34].strip()
            w = float(w) if w not in ("", ".") else None
            if w is None:          # 2015-2018: only sample adults are linked -> sample-adult weight
                w2 = ln[34:42].strip()
                w = float(w2) if w2 not in ("", ".") else None
            d[pid] = (elig, mort, dq, dy, w)
    return d

def hh_quarter_2004():
    L = parse_sas_input(os.path.join(RAW, "nhis_hh_prog", "2004", "househld.sas"))
    p = [x for x in glob.glob(os.path.join(RAW, "nhis_hh", "2004", "*")) if x.lower().endswith(".dat")][0]
    q = {}
    with open(p, encoding="latin-1") as f:
        for ln in f:
            q[ln[sl(L, "HHX")]] = toint(ln[sl(L, "INTV_QRT")])
    return q

def main():
    qa = []
    fo = gzip.open(os.path.join(OUT, "persons_25plus.csv.gz"), "wt", newline="")
    w = csv.writer(fo)
    w.writerow(["svy_year", "sex", "age_int", "birth_date", "birth_year", "birth_src", "t_int",
                "educ", "educ_years", "weight", "dead", "t_exit"])
    for y in range(1986, 2019):
        L = parse_sas_input(os.path.join(RAW, "nhis_prog", str(y), "personsx.sas"))
        lmf = read_lmf(y)
        hhq = hh_quarter_2004() if y == 2004 else None
        if y <= 1996:
            # layouts for 1986-1996 share these columns (1986 names them PX_25 etc.)
            c_sex, c_age = slice(24, 25), slice(26, 28)
            c_bm, c_by, c_ed = slice(33, 35), slice(35, 39), slice(50, 52)
            c_q = sl(L, "QUARTER")
            c_w = sl(L, "WTFA")
            pid_of = lambda ln: ln[2:16]
        else:
            c_sex, c_age = sl(L, "SEX"), sl(L, "AGE_P")
            c_bm = sl(L, "DOB_M") if "DOB_M" in L else None
            c_by = sl(L, "DOB_Y_P") if "DOB_Y_P" in L else None
            c_ed = sl(L, "EDUC") if "EDUC" in L else sl(L, "EDUC1")
            c_q = sl(L, "INTV_QRT") if "INTV_QRT" in L else None
            c_w = sl(L, "WTFA")
            if y <= 2003:
                pid_of = lambda ln: ln[2:16]            # SRVY_YR+HHX+FMX+PX
            else:
                s_y, s_h, s_f, s_p = sl(L, "SRVY_YR"), sl(L, "HHX"), sl(L, "FMX"), sl(L, "FPX")
                pid_of = lambda ln: ln[s_y] + ln[s_h] + ln[s_f] + ln[s_p]
        n = n_match = n_25 = n_elig = n_out = n_dead = n_noby = n_noed = 0
        with open(person_path(y), encoding="latin-1") as f:
            for ln in f:
                n += 1
                pid = pid_of(ln)
                rec = lmf.get(pid)
                if rec is None:
                    continue
                n_match += 1
                age = toint(ln[c_age])
                if age is None or age < 25:
                    continue
                n_25 += 1
                elig, mort, dq, dy, wnew = rec
                if elig != 1:
                    continue
                n_elig += 1
                sex = toint(ln[c_sex])
                q = hhq.get(ln[sl(L, "HHX")]) if y == 2004 else toint(ln[c_q])
                t_int = y + ((q - 0.5) / 4.0 if q in (1, 2, 3, 4) else 0.5)
                by = toint(ln[c_by]) if c_by is not None else None
                bm = toint(ln[c_bm]) if c_bm is not None else None
                top_age = 99 if y <= 1996 else 85
                if by is not None and 1880 <= by <= 2000 and age < top_age:
                    if bm is not None and 1 <= bm <= 12:
                        b = by + (bm - 0.5) / 12.0; src = "ym"
                    else:
                        b = by + 0.5; src = "y"
                    # guard: reported age must be consistent with birth year (+-1)
                    if abs((t_int - b) - (age + 0.5)) > 1.6:
                        b = t_int - age - 0.5; src = "age_inconsistent"
                elif age < top_age:
                    b = t_int - age - 0.5; src = "age"
                else:
                    n_noby += 1
                    continue
                ed_code = toint(ln[c_ed])
                ed = educ4(y, ed_code)
                # single years of schooling, only meaningful in 1986-1996 (00-18)
                ed_years = ed_code if (y <= 1996 and ed_code is not None and ed_code <= 18) else ""
                if ed == "":
                    n_noed += 1
                # weight: LMF eligibility-adjusted weight (wgt_new, else sa_wgt_new);
                # 1986 LMF carries no adjusted weight -> NHIS WTFA
                wt = wnew if wnew is not None else None
                if wt is None:
                    wt_s = ln[c_w].strip()
                    wt = float(wt_s) if wt_s.replace(".", "").isdigit() else 0.0
                if mort == 1 and dy is not None:
                    t_exit = dy + ((dq - 0.5) / 4.0 if dq in (1, 2, 3, 4) else 0.5)
                    dead = 1
                    if t_exit <= t_int:      # death in interview quarter (or perturbed date)
                        t_exit = t_int + 0.0625
                    n_dead += 1
                else:
                    t_exit = 2020.0; dead = 0
                w.writerow([y, sex, age, f"{b:.4f}", int(math.floor(b)), src, f"{t_int:.3f}",
                            ed, ed_years, f"{wt:.1f}", dead, f"{t_exit:.4f}"])
                n_out += 1
        qa.append([y, n, len(lmf), n_match, n_25, n_elig, n_out, n_dead, n_noby, n_noed])
        print(qa[-1], flush=True)
    fo.close()
    with open(os.path.join(OUT, "qa_by_survey_year.csv"), "w", newline="") as f:
        cw = csv.writer(f)
        cw.writerow(["svy_year", "n_person_records", "n_lmf_records", "n_matched_publicid", "n_age25plus",
                     "n_eligible", "n_written", "n_dead", "n_dropped_topcoded_age", "n_educ_unknown"])
        cw.writerows(qa)

if __name__ == "__main__":
    main()
