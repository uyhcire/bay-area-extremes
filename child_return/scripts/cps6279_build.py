#!/usr/bin/env python3
"""Build a harmonized person-level file (persons 14+) from the NBER March CPS raw files, 1962-1979.

Run (downloads are untrusted data -> isolated mode, paths as arguments):
    python3 -I child_return/scripts/cps6279_build.py \
        data/raw/child_return/cps_nber data/raw/child_return/cps_public child_return/outputs

Every column position below was read from the NBER codebook PDFs
(https://data.nber.org/cps_asec/docs/<YEAR>/); the PDF file and PDF page (1-based page of the
PDF file, not the printed page number) are recorded in LAYOUT and written to
cps_1962_1979_layouts.csv.  Positions are 1-based inclusive columns of the ASCII line.

Nothing is imputed, smoothed or top-code adjusted.  NIU / not-in-income-sample / blank -> NaN.
"""
import csv
import os
import sys

import numpy as np
import pandas as pd

RAW, OUTDIR, REPDIR = sys.argv[1], sys.argv[2], sys.argv[3]

YEARS = [1962, 1964, 1966, 1967, 1968, 1969, 1971, 1972, 1973, 1974, 1975, 1976, 1977, 1978, 1979]


def regime(y):
    if y == 1962:
        return "A_1962_cps_ocg"
    if y <= 1967:
        return "B_1964_67_family_person"
    if y <= 1975:
        return "C_1968_75_family_person"
    return "D_1976_79_hh_family_person"


# ----------------------------------------------------------------------------------------------
# LAYOUT: per regime -> list of (variable, record type, start, end, implied decimals,
#                                 missing/NIU codes, stated top-code / range, doc pages by year-group)
# ----------------------------------------------------------------------------------------------
DOC62 = "1962/cpsmar1962.pdf"
DOC64 = "<YEAR>/cpsmar1963-1967.pdf"
DOC68 = "<YEAR>/cpsmar1968-1971.pdf"
DOC72 = "1972/cpsmar1972.pdf"
DOC73 = "<YEAR>/cpsmar1973-1975.pdf"

L_A = [  # 1962 combined CPS-OCG file, one 480-char record per person 14+
    ("rectype", "person (only record type; 480 chars)", None, None, 0, "4 records with blank CPS portion (OCG data only) dropped", "", DOC62, "1"),
    ("sex", "person", 8, 8, 0, "Recode 7 color-sex: 0 male white,1 female white,2 male nonwhite,3 female nonwhite -> sex=1 if 0/2, 2 if 1/3 (no separate sex field in layout)", "", DOC62, "5"),
    ("wgt", "person", 67, 78, 2, "decimals NOT stated in codebook ('Weight'); 2 implied decimals inferred from weighted total (127.5M)", "", DOC62, "22"),
    ("rotation_group", "person", 94, 94, 0, "groups 4 and 8 not in March income sample (income fields '******')", "", DOC62, "1, 22"),
    ("age", "person", 95, 96, 0, "14-99", "", DOC62, "22"),
    ("armed_forces", "person", 124, 124, 0, "Population status: 0 civilian 14+, 1 Armed Forces, 2 child under 14, 3 inmates", "", DOC62, "26"),
    ("incwage", "person", 133, 138, 0, "'******' (not in income sample / not available) -> NaN; negative printed with '-'", "amount range 00000-99999 (field limit $99,999; no separate top-code stated); loss = negative number", DOC62, "28"),
    ("incse_nonfarm", "person", 139, 144, 0, "same as wage", "same as wage/salary (00000-99999; losses negative)", DOC62, "28"),
    ("incfarm", "person", 145, 150, 0, "same as wage", "same as wage/salary (00000-99999; losses negative)", DOC62, "28"),
    ("(check) unearned / total income", "person", 151, 162, 0, "used only for identity check", "", DOC62, "28"),
    ("weeks_worked_raw", "person", 181, 181, 0, "Feb-March match records only (blank otherwise): 0 none,1 1-13,2 14-26,3 27-39,4 40-47,5 48-49,6 50-52", "", DOC62, "31"),
    ("educ_level_raw", "person", 205, 205, 0, "0 none,1 elementary,2 high school,3 college", "", DOC62, "37"),
    ("educ_raw", "person", 206, 206, 0, "grade ATTENDED within level: 0 none, 1-8 = 1st-8th year", "", DOC62, "37"),
    ("educ_completed_raw", "person", 207, 207, 0, "Finish grade: 6 yes, 7 no", "", DOC62, "37"),
]
L_B = [  # 1964, 1966, 1967: codebook gives 0-based positions; converted here to 1-based
    ("rectype", "family record = word count + '22222' (cols 6-10); person record = '00036'+'55555'", 6, 10, 0, "only '55555' person records kept; every person record is 14+ (file universe 14+ incl. Armed Forces)", "", DOC64, "1, 21"),
    ("wgt", "person", 21, 30, 2, "may be negative ('-' in col 21)", "", DOC64, "1"),
    ("rotation_group", "person", 31, 31, 0, "", "", DOC64, "1"),
    ("age", "person", 34, 35, 0, "14-99", "", DOC64, "1"),
    ("sex", "person", 38, 38, 0, "1 male, 2 female", "", DOC64, "1"),
    ("armed_forces", "person", 61, 61, 0, "Population status: 1 civilian 14+, 2 Armed Forces", "", DOC64, "6"),
    ("educ_level_raw", "person", 78, 78, 0, "1 none,2 elementary,3 high school,4 college", "", DOC64, "11"),
    ("educ_raw", "person", 81, 82, 0, "grade ATTENDED within level: 10 none, 01-08 = 1st-8th year", "", DOC64, "11"),
    ("educ_completed_raw", "person", 83, 83, 0, "Finish grade: 1 yes, 2 no, 9 never attended", "", DOC64, "12"),
    ("income_sample (Feb-March match)", "person", 93, 93, 0, "1 match, 2 no match-not in income sample, 3 no match-other, 9 (documented) armed forces; data also show 4 for armed forces in 1966-67", "", DOC64, "13"),
    ("weeks_worked_raw", "person", 103, 103, 0, "1 none,2 1-13,3 14-26,4 27-39,5 40-47,6 48-49,7 50-52,9 armed forces; blank NIU", "", DOC64, "14"),
    ("incwage", "person", 131, 140, 0, "blank -> NaN; '-' in first position = loss", "amount 00000-99999, loss -00000-99999 (field limit $99,999; no separate top-code stated)", DOC64, "20"),
    ("incse_nonfarm", "person", 141, 150, 0, "blank -> NaN; '-' in first position = loss", "amount 00000-99999, loss -00000-99999", DOC64, "20"),
    ("incfarm", "person", 151, 160, 0, "blank -> NaN; '-' in first position = loss", "amount 00000-99999, loss -00000-99999", DOC64, "20"),
    ("(check) unearned / total income", "person", 161, 180, 0, "used only for identity check", "", DOC64, "20"),
]


def L_C(y):
    if y <= 1971:
        doc, pg = DOC68, dict(p1="20", age="21", ed="27", codes="28", wk="32", wgt="44")
    elif y == 1972:
        doc, pg = DOC72, dict(p1="19", age="20", ed="27", codes="28", wk="32", wgt="44")
    else:
        doc, pg = DOC73, dict(p1="40", age="41", ed="46", codes="47", wk="52", wgt="64")
    inc_note = ("099999 = not in universe -> NaN; '-' in first character = loss "
                "(code list is printed under P85-114 and family income fields; applied to P61-84, confirmed by data)")
    top = "050000 = $50,000 or more; -09999 = loss of $9,999 or more"
    return [
        ("rectype", "col 1: 4 family record; 1 civilian 14+, 2 Armed Forces, 3 person under 14 (person records)", 1, 1, 0, "persons with code 1 or 2 kept", "", doc, pg["p1"]),
        ("armed_forces", "person", 1, 1, 0, "P1 == 2", "", doc, pg["p1"]),
        ("age", "person", 29, 30, 0, "00 under 1, 99 = 99+", "", doc, pg["age"]),
        ("sex", "person", 32, 32, 0, "1 male, 2 female", "", doc, pg["age"]),
        ("educ_raw", "person", 57, 58, 0, "highest grade ATTENDED: 01 none, 02-09 elem 1-8, 10-13 HS 1-4, 14-17 college 1-4, 18 college 5, 19 college 6+, 00 NIU (<14)", "", doc, pg["ed"]),
        ("educ_completed_raw", "person", 59, 59, 0, "grade completed: 1 yes, 2 no, 0 NIU (<14); a handful of undocumented '3' in 1971-72 -> educ_years NaN", "", doc, pg["ed"]),
        ("(check) total income", "person", 61, 66, 0, "used only for identity check", top, doc, pg["ed"]),
        ("incwage", "person", 67, 72, 0, inc_note, top, doc, pg["ed"] + ", " + pg["codes"]),
        ("incse_nonfarm", "person", 73, 78, 0, inc_note, top, doc, pg["ed"] + ", " + pg["codes"]),
        ("incfarm", "person", 79, 84, 0, inc_note, top, doc, pg["ed"] + ", " + pg["codes"]),
        ("(check) unearned income A-E", "person", 85, 114, 0, "used only for identity check", top, doc, pg["codes"]),
        ("weeks_worked_raw", "person", 131, 131, 0, "1 none,2 1-13,3 14-26,4 27-39,5 40-47,6 48-49,7 50-52,0 NIU (armed forces)", "", doc, pg["wk"]),
        ("wgt", "person", 205, 216, 2, "persons supplement weight; may be negative ('-' left of most significant digit)", "", doc, pg["wgt"]),
    ]


def L_D(y):
    doc = f"{y}/cpsmar{y}.pdf"
    pg = {1976: dict(pos="61, 79", pop="89", sex="89", age="90", ed="90", wgt="90", wk="91", inc="95", earn="96"),
          1977: dict(pos="109, 132", pop="141", sex="142", age="142", ed="143", wgt="143", wk="144", inc="149", earn="150"),
          1978: dict(pos="164", pop="172", sex="173", age="173", ed="176", wgt="176", wk="177", inc="182", earn="182"),
          1979: dict(pos="74", pop="84", sex="84", age="85", ed="85, 86", wgt="86", wk="86", inc="91", earn="(not read; same position confirmed by identity check)")}[y]
    return [
        ("rectype", "cols 7-8 (HH-POS/FF-POS/PP-POS): 00 household record, 41-79 family record, 01-39 person record", 7, 8, 0, "person records kept", "", doc, pg["pos"]),
        ("armed_forces", "person", 102, 102, 0, "POP-STAT: 0 noninterview, 1 civilian 14+, 2 Armed Forces, 3 children; persons with 1 or 2 kept", "", doc, pg["pop"]),
        ("sex", "person", 108, 108, 0, "1 male, 2 female", "", doc, pg["sex"]),
        ("age", "person", 110, 111, 0, "00-99", "", doc, pg["age"]),
        ("educ_raw", "person", 115, 116, 0, "HIGH-GRADE attended: 00 children <14, 01 none, 02-09 E1-E8, 10-13 H1-H4, 14-19 C1-C6+", "", doc, pg["ed"]),
        ("educ_completed_raw", "person", 117, 117, 0, "GRADE-COMPL: 0 children <14, 1 yes, 2 no", "", doc, pg["ed"]),
        ("wgt", "person", 118, 128, 2, "MAR-SUPP-WGT (March supplement weight)", "", doc, pg["wgt"]),
        ("weeks_worked_raw", "person", 134, 135, 0, "I34WK: actual weeks 01-52; 00 = NIU (did not work / children)", "", doc, pg["wk"]),
        ("incwage", "person", 191, 195, 0, "I51A: 00000 = NIU/none (kept as 0 for persons 14+)", "valid range 00000-50000 (amounts above $50,000 recoded to 50000)", doc, pg["inc"]),
        ("incse_nonfarm", "person", 196, 201, 0, "I51B: 00000 = NIU/none; leading '-' = loss", "valid range -9999 to 50000", doc, pg["inc"]),
        ("incfarm", "person", 202, 207, 0, "I51C: 00000 = NIU/none; leading '-' = loss", "valid range -9999 to 50000", doc, pg["inc"]),
        ("(check) P-INC-EARN total earnings", "person", 254, 260, 0, "used only for identity check", "-150000 to 150000", doc, pg["earn"]),
    ]


def layout(y):
    r = regime(y)
    if r.startswith("A"):
        return L_A
    if r.startswith("B"):
        return L_B
    if r.startswith("C"):
        return L_C(y)
    return L_D(y)


# ----------------------------------------------------------------------------------------------
# parsing helpers
# ----------------------------------------------------------------------------------------------
NAN = float("nan")


def num(s):
    """signed integer field ('-' anywhere left of digits, blanks allowed); blank/'*' -> NaN"""
    t = s.strip()
    if not t or "*" in t:
        return NAN
    neg = "-" in t
    t = t.replace("-", "").replace(" ", "")
    if not t.isdigit():
        return NAN
    v = float(int(t))
    return -v if neg else v


def educ_level_grade(level_none, lvl, grade, notdone):
    """years completed from (level, grade attended within level, not-completed flag)."""
    if lvl is None:
        return NAN
    if level_none:
        return 0.0
    if grade is None or grade < 1:
        return NAN
    base = {"elem": 0, "hs": 8, "col": 12}[lvl]
    yrs = min(base + grade, 18)
    if notdone is None:
        return NAN
    return float(yrs - 1 if notdone else yrs)


def educ_code(code, comp):
    """1968-79: code 01 none, 02..19 -> years attended = code-1 (19 = college 6+ = 18)."""
    if not code.isdigit():
        return NAN
    c = int(code)
    if c == 0 or c > 19:
        return NAN
    if c == 1:
        return 0.0
    if comp == "1":
        return float(c - 1)
    if comp == "2":
        return float(c - 2)
    return NAN


COLS = ["year", "age", "sex", "educ_years", "educ_raw", "educ_completed_raw", "educ_level_raw",
        "incwage", "incse_nonfarm", "incfarm", "wgt", "weeks_worked_raw", "rectype", "popstat_raw",
        "armed_forces", "income_sample", "rotation_group"]


def datfile(y):
    return os.path.join(RAW, str(y), f"cpsmar{str(y)[2:]}.dat")


def parse(y):
    rows = []
    info = {"lines": 0, "dropped": 0, "ident_n": 0, "ident_ok": 0}
    reg = regime(y)
    with open(datfile(y), "rb") as fh:
        for raw in fh:
            l = raw.rstrip(b"\r\n").decode("latin1")
            if len(l) < 100:
                continue
            info["lines"] += 1
            if reg.startswith("A"):
                if not l[94:96].strip() or not l[66:78].strip():
                    info["dropped"] += 1
                    continue
                age = int(l[94:96])
                sexc = l[7]
                sex = 1 if sexc in "02" else 2 if sexc in "13" else NAN
                lv, g, f = l[204], l[205], l[206]
                lvl = {"0": "none", "1": "elem", "2": "hs", "3": "col"}.get(lv)
                ey = educ_level_grade(lvl == "none", lvl, int(g) if g.isdigit() else None,
                                      {"6": False, "7": True}.get(f))
                w, s, fm = num(l[132:138]), num(l[138:144]), num(l[144:150])
                un, tot = num(l[150:156]), num(l[156:162])
                rot = l[93]
                insamp = 0 if rot in "48" else 1
                if not any(np.isnan(v) for v in (w, s, fm, un, tot)):
                    info["ident_n"] += 1
                    info["ident_ok"] += (w + s + fm + un == tot)
                rows.append((y, age, sex, ey, g, f, lv, w, s, fm, int(l[66:78]) / 100.0, l[180].strip(),
                             "P", l[123], 1 if l[123] == "1" else 0, insamp, rot))
            elif reg.startswith("B"):
                if l[5:10] != "55555":
                    continue
                age = int(l[33:35])
                sex = int(l[37])
                lv, g, f = l[77], l[80:82], l[82]
                lvl = {"1": "none", "2": "elem", "3": "hs", "4": "col"}.get(lv)
                ey = educ_level_grade(lvl == "none", lvl, int(g) if g.isdigit() else None,
                                      {"1": False, "2": True}.get(f))
                w, s, fm = num(l[130:140]), num(l[140:150]), num(l[150:160])
                un, tot = num(l[160:170]), num(l[170:180])
                if not any(np.isnan(v) for v in (w, s, fm, un, tot)):
                    info["ident_n"] += 1
                    info["ident_ok"] += (w + s + fm + un == tot)
                insamp = 0 if l[92] == "2" else 1
                rows.append((y, age, sex, ey, g, f, lv, w, s, fm, num(l[20:30]) / 100.0, l[102].strip(),
                             "55555", l[60], 1 if l[60] == "2" else 0, insamp, l[30]))
            elif reg.startswith("C"):
                p1 = l[0]
                if p1 not in "12":
                    continue
                age = int(l[28:30])
                sex = int(l[31])
                code, comp = l[56:58], l[58]
                ey = educ_code(code, comp)

                def inc(a, b):
                    t = l[a:b]
                    return NAN if t == "099999" else num(t)
                w, s, fm, tot = inc(66, 72), inc(72, 78), inc(78, 84), inc(60, 66)
                oth = [inc(84 + 6 * k, 90 + 6 * k) for k in range(5)]
                if not any(np.isnan(v) for v in [w, s, fm, tot] + oth):
                    info["ident_n"] += 1
                    info["ident_ok"] += (w + s + fm + sum(oth) == tot)
                rows.append((y, age, sex, ey, code, comp, "", w, s, fm, num(l[204:216]) / 100.0, l[130].strip(),
                             p1, p1, 1 if p1 == "2" else 0, 1, ""))
            else:
                pos = l[6:8]
                if not ("01" <= pos <= "39"):
                    continue
                ps = l[101]
                if ps not in "12":
                    continue
                age = int(l[109:111])
                sex = int(l[107])
                code, comp = l[114:116], l[116]
                ey = educ_code(code, comp)
                w, s, fm = num(l[190:195]), num(l[195:201]), num(l[201:207])
                earn = num(l[253:260])
                if not any(np.isnan(v) for v in (w, s, fm, earn)):
                    info["ident_n"] += 1
                    info["ident_ok"] += (w + s + fm == earn)
                rows.append((y, age, sex, ey, code, comp, "", w, s, fm, num(l[117:128]) / 100.0, l[133:135],
                             "P" + pos, ps, 1 if ps == "2" else 0, 1, ""))
    df = pd.DataFrame(rows, columns=COLS)
    return df, info


# ----------------------------------------------------------------------------------------------
# validation
# ----------------------------------------------------------------------------------------------
def wmean(x, w):
    m = x.notna() & w.notna()
    return float((x[m] * w[m]).sum() / w[m].sum()) if m.any() and w[m].sum() != 0 else NAN


def validate(y, df, info):
    w = df["wgt"]
    out = {"year": y, "income_year": y - 1, "regime": regime(y), "n_persons_14plus": len(df),
           "n_age_lt14_dropped": info.get("n_lt14", 0),
           "n_records_skipped_blank_cps": info["dropped"],
           "wgt_sum_income_nonmissing_millions": round(w[df.incwage.notna()].sum() / 1e6, 3),
           "wgt_sum_millions": round(w.sum() / 1e6, 3),
           "n_negative_wgt": int((w < 0).sum()),
           "n_armed_forces": int(df.armed_forces.sum()),
           "share_male_w": round(wmean((df.sex == 1).astype(float), w), 4),
           "mean_age_w": round(wmean(df.age.astype(float), w), 2),
           "n_income_nonmissing": int(df.incwage.notna().sum())}
    for sx, nm in ((1, "men"), (2, "women")):
        g = df[(df.sex == sx) & df.age.between(25, 54) & df.incwage.notna()]
        out[f"share_poswage_{nm}_25_54_w"] = round(wmean((g.incwage > 0).astype(float), g.wgt), 4)
        gp = g[g.incwage > 0]
        out[f"mean_wage_{nm}_25_54_poswage_w"] = round(wmean(gp.incwage, gp.wgt), 1)
    for v in ("incwage", "incse_nonfarm", "incfarm"):
        x = df[v].dropna()
        mx = x.max()
        out[f"{v}_max"] = mx
        out[f"{v}_n_at_max"] = int((x == mx).sum())
        out[f"{v}_share_at_max_of_nonzero"] = round(float((x == mx).sum() / max((x != 0).sum(), 1)), 5)
        out[f"{v}_min"] = x.min()
        out[f"{v}_n_at_min"] = int((x == x.min()).sum()) if x.min() < 0 else 0
        out[f"{v}_n_negative"] = int((x < 0).sum())
        out[f"{v}_n_nan"] = int(df[v].isna().sum())
    out["mean_educ_years_w"] = round(wmean(df.educ_years, w), 3)
    out["n_educ_nan"] = int(df.educ_years.isna().sum())
    ed = df.educ_years.dropna().astype(int)
    tot = max(len(ed), 1)
    for k in range(19):
        out[f"educ_share_{k:02d}"] = round(float((ed == k).sum() / tot), 4)
    out["income_identity_n"] = info["ident_n"]
    out["income_identity_share_ok"] = round(info["ident_ok"] / max(info["ident_n"], 1), 5)
    return out


NOTES = {
    1962: "Combined CPS-OCG file, persons 14+ only. Rotation groups 4 and 8 (18,180 persons) were not in the income sample: "
          "income NaN, income_sample=0; wgt is the full-sample weight (sum 127.5M), income-sample weights sum to ~95.4M. "
          "Weight decimals not stated in codebook (2 inferred). Losses all end in digit 5 (e.g. -1005), floor -9995; delivered as recorded.",
    1964: "File holds only the 6 income-sample rotation groups (1,2,3,5,6,7); weights sum to full population. Losses end in digit 5, floor -9995.",
    1966: "WEIGHT LEVEL ANOMALY: weights sum to 271.6M = 2x population. 110,055 persons (vs ~72k expected); two weight clusters by PSU "
          "(~71k persons at ~1,850 and ~38k persons at ~3,000-4,000, each summing to ~1x population; 340 vs 118 PSU codes). "
          "Consistent with two separately full-weighted samples in one file. Shares/means look continuous with 1964 and 1967; do not use weighted totals without rescaling. "
          "Not explained in the codebook. Losses end in digit 5, floor -9995.",
    1967: "WEIGHT LEVEL ANOMALY: weights sum to 90.3M = ~0.66x population; 68,676 persons with all 8 rotation groups, all PSU ranges and regions present in "
          "normal proportions (file looks like a ~2/3 subset carrying full-sample weights). Shares/means continuous with adjacent years; "
          "do not use weighted totals without rescaling. Not explained in the codebook. Losses end in digit 5, floor -9995.",
    1974: "Codebook control counts (cpsmar1973-1975.pdf p.68): civilian 14+ 99,467 + Armed Forces 662 = 100,129 persons, weighted 156,217,123.91 + 1,067,146.91 = 157,284,270.82 -> reproduced exactly.",
    1976: "Codebook (cpsmar1976.pdf p.5) states 135,351 person records and 49,212 family records -> reproduced exactly.",
}


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    os.makedirs(REPDIR, exist_ok=True)
    # layouts csv
    with open(os.path.join(REPDIR, "cps_1962_1979_layouts.csv"), "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["year", "regime", "variable", "record_type", "col_start", "col_end", "implied_decimals",
                     "missing_niu_codes_and_notes", "topcode_or_range_as_stated_in_codebook",
                     "codebook_file", "codebook_pdf_page"])
        for y in YEARS:
            for (v, rt, a, b, dec, miss, top, doc, pg) in layout(y):
                wr.writerow([y, regime(y), v, rt, a, b, dec, miss, top, doc.replace("<YEAR>", str(y)), pg])
    frames, val = [], []
    for y in YEARS:
        df, info = parse(y)
        n_lt14 = int((df.age < 14).sum())
        info["n_lt14"] = n_lt14
        df = df[df.age >= 14]
        v = validate(y, df, info)
        v["notes"] = NOTES.get(y, "")
        frames.append(df)
        val.append(v)
        print(f"{y}: persons14+={len(df):7d} (age<14 dropped {n_lt14}) wsum={v['wgt_sum_millions']:8.2f}M male={v['share_male_w']:.3f} "
              f"age={v['mean_age_w']:.1f} posw m/f={v['share_poswage_men_25_54_w']:.3f}/{v['share_poswage_women_25_54_w']:.3f} "
              f"meanwage m={v['mean_wage_men_25_54_poswage_w']:.0f} f={v['mean_wage_women_25_54_poswage_w']:.0f} "
              f"max w/se/f={v['incwage_max']:.0f}/{v['incse_nonfarm_max']:.0f}/{v['incfarm_max']:.0f} "
              f"n@max={v['incwage_n_at_max']}/{v['incse_nonfarm_n_at_max']}/{v['incfarm_n_at_max']} "
              f"educ={v['mean_educ_years_w']:.2f} ident={v['income_identity_share_ok']:.4f} (n={v['income_identity_n']})",
              flush=True)
    vd = pd.DataFrame(val)
    vd.to_csv(os.path.join(REPDIR, "cps_1962_1979_validation.csv"), index=False)
    allp = pd.concat(frames, ignore_index=True)
    for c in ("year", "age", "armed_forces", "income_sample"):
        allp[c] = allp[c].astype("int16")
    allp["sex"] = allp["sex"].astype("int8")
    for c in ("educ_raw", "educ_completed_raw", "educ_level_raw", "weeks_worked_raw", "rectype", "popstat_raw", "rotation_group"):
        allp[c] = allp[c].astype("string")
    allp["weeks_worked_coding"] = np.where(allp.year >= 1976, "actual_weeks_00_niu", "bracket_code_see_layouts")
    out = os.path.join(OUTDIR, "cps_asec_1962_1979.parquet")
    allp.to_parquet(out, index=False)
    print("wrote", out, allp.shape)
    print(allp.dtypes)


if __name__ == "__main__":
    main()
