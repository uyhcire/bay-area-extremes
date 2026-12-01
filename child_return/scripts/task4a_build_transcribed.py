#!/usr/bin/env python3
"""Task 4a: write the transcribed table of published child-mortality estimates by
parents' schooling (and, where no schooling exists, literacy / father's earnings /
family income, clearly labelled).

Every number below was typed from a document fetched in this session (see
task4a_download.sh and child_return/notes/task4a_child_mortality_sources.md) and
read either from a born-digital text layer or from the rendered page image.
Nothing is converted, smoothed or interpolated. The script only (a) lays the
numbers out one-per-row and (b) runs arithmetic consistency checks against
printed totals, printing every check so failures are visible.

Run:  python3 -I child_return/scripts/task4a_build_transcribed.py
"""
import csv, math, os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "inputs",
                   "task4a_child_mortality_by_parent_schooling_transcribed.csv")
COLS = ["source_short", "full_citation", "url", "table_or_page", "data_years", "population",
        "parent", "schooling_category_as_published", "schooling_years_low", "schooling_years_high",
        "measure", "value", "value_all_groups", "n_births_or_cases", "age_span",
        "transcription_check", "notes"]
rows = []
checks = []


def add(**k):
    rows.append({c: k.get(c, "") for c in COLS})


def chk(label, ok, detail=""):
    checks.append((label, ok, detail))


# ---------------------------------------------------------------- NCHS Series 22 No. 14
S22 = dict(
    source_short="NCHS S22 No14 (MacMahon, Kovar & Feldman 1972)",
    full_citation=("MacMahon B, Kovar MG, Feldman JJ. Infant Mortality Rates: Socioeconomic Factors, "
                   "United States. Vital and Health Statistics Series 22 No. 14. DHEW Pub. No. (HSM) 72-1045. "
                   "Rockville MD: National Center for Health Statistics, March 1972."),
    url="https://www.cdc.gov/nchs/data/series/sr_22/sr22_014acc.pdf",
    data_years="1964-66 (National Natality Survey + National Infant Mortality Survey)",
)
EDU = [("8 years or less", 0, 8), ("9-11 years", 9, 11), ("12 years", 12, 12),
       ("13-15 years", 13, 15), ("16 years or more", 16, "")]
S22_CHECK = ("Read from rendered page image (pdftoppm) and compared with PDF text layer; "
             "birth counts sum to printed 'All levels' total; birth-weighted mean of category rates "
             "reproduces printed all-levels rate (see script checks).")

# Tables 2 and 3, 'All incomes' rows. births in thousands (average annual), rate per 1,000.
T23 = {
    ("father", "All races"): (3482, 23.0, [570, 734, 1263, 422, 493], [33.0, 27.4, 19.0, 20.6, 17.4]),
    ("father", "White"): (3016, 20.8, [433, 604, 1127, 384, 468], [30.3, 23.9, 17.6, 19.0, 17.0]),
    ("father", "Black"): (413, 39.5, [124, 119, 121, 32, 16], [42.4, 44.8, 32.2, 37.6, None]),
    ("mother", "All races"): (3482, 23.0, [423, 868, 1525, 425, 241], [35.2, 27.7, 19.5, 15.9, 20.0]),
    ("mother", "White"): (3016, 20.8, [320, 706, 1375, 391, 224], [32.0, 24.6, 18.0, 15.0, 19.6]),
    ("mother", "Black"): (413, 39.5, [93, 148, 134, 26, 12], [45.9, 41.7, 34.5, 32.1, None]),
}
for (parent, race), (ntot, rall, births, rates) in T23.items():
    tab = "Table 2, p.13, 'All incomes' row" if parent == "father" else "Table 3, p.14, 'All incomes' row"
    chk(f"S22 T2/3 births sum {parent} {race}", abs(sum(births) - ntot) <= 2, f"{sum(births)} vs {ntot}")
    if None not in rates:
        wm = sum(b * r for b, r in zip(births, rates)) / sum(births)
        chk(f"S22 T2/3 weighted rate {parent} {race}", abs(wm - rall) <= 0.35, f"{wm:.2f} vs {rall}")
    for (lab, lo, hi), b, r in zip(EDU, births, rates):
        add(**S22, table_or_page=tab, population=f"{race} legitimate live births, both sexes",
            parent=parent, schooling_category_as_published=lab, schooling_years_low=lo, schooling_years_high=hi,
            measure="infant deaths per 1,000 legitimate live births",
            value="" if r is None else f"{r:.1f}", value_all_groups=f"{rall:.1f}",
            n_births_or_cases=f"{b} thousand (estimated average annual legitimate live births)",
            age_span="0-1", transcription_check=S22_CHECK,
            notes=("Suppressed in source (*: does not meet reliability standard)." if r is None else
                   "All-levels total includes births with education not stated only via survey weighting; "
                   "illegitimate births excluded (education of father not collected for them)."))

# Table 1: by sex. births (thousands) and rates. order: AllM, AllF, WhiteM, WhiteF, BlackM, BlackF
T1_ALL_B = [1794, 1688, 1557, 1459, 212, 200]
T1_ALL_R = [25.6, 20.3, 23.1, 18.2, 43.5, 35.1]
T1 = {
    "father": ([[287, 283, 216, 217, 64, 60], [376, 358, 315, 290, 57, 62], [664, 599, 592, 535, 65, 56],
                [216, 206, 197, 187, 18, 15], [251, 242, 237, 231, 9, 8]],
               [[36.3, 29.7, 33.8, 26.8, 44.7, 39.9], [29.6, 25.1, 24.8, 22.8, 55.3, 35.3],
                [21.6, 16.2, 20.1, 14.8, 34.9, 28.9], [23.4, 17.8, 22.1, 15.8, None, None],
                [20.2, 14.5, 19.7, 14.2, None, None]]),
    "mother": ([[212, 211, 163, 157, 44, 49], [451, 417, 366, 340, 79, 70], [794, 731, 715, 660, 70, 64],
                [218, 206, 201, 189, 14, 11], [119, 122, 112, 112, 5, 7]],
               [[37.6, 32.9, 34.8, 29.2, 48.0, 44.0], [31.0, 24.2, 27.2, 21.8, 47.2, 35.6],
                [22.6, 16.1, 20.8, 14.9, 41.1, 27.2], [14.9, 16.9, 14.6, 15.3, None, None],
                [24.0, 16.0, 23.2, 16.0, None, None]]),
}
GROUPS = [("All races", "male"), ("All races", "female"), ("White", "male"), ("White", "female"),
          ("Black", "male"), ("Black", "female")]
for parent, (B, R) in T1.items():
    for j, (race, sex) in enumerate(GROUPS):
        col = [B[i][j] for i in range(5)]
        chk(f"S22 T1 births sum {parent} {race} {sex}", abs(sum(col) - T1_ALL_B[j]) <= 3,
            f"{sum(col)} vs {T1_ALL_B[j]}")
        rc = [R[i][j] for i in range(5)]
        if None not in rc:
            wm = sum(b * r for b, r in zip(col, rc)) / sum(col)
            chk(f"S22 T1 weighted rate {parent} {race} {sex}", abs(wm - T1_ALL_R[j]) <= 0.4,
                f"{wm:.2f} vs {T1_ALL_R[j]}")
        for i, (lab, lo, hi) in enumerate(EDU):
            r = R[i][j]
            add(**S22, table_or_page="Table 1, p.12", population=f"{race} legitimate live births, {sex}",
                parent=parent, schooling_category_as_published=lab, schooling_years_low=lo,
                schooling_years_high=hi, measure="infant deaths per 1,000 legitimate live births",
                value="" if r is None else f"{r:.1f}", value_all_groups=f"{T1_ALL_R[j]:.1f}",
                n_births_or_cases=f"{B[i][j]} thousand (estimated average annual legitimate live births)",
                age_span="0-1",
                transcription_check=(S22_CHECK + " Zoomed 200-dpi crop used; the PDF text layer mis-reads two "
                                     "cells (598 for 599; 38.9 for 39.9) - image and column sum (1,688) support 599."),
                notes="Suppressed in source (*)." if r is None else "")

# Tables 11 (father) and 12 (mother): by age at death.
AGES = [("under 1 day", "0-1 day"), ("1-6 days", "1-6 days"), ("7-27 days", "7-27 days"),
        ("1-5 months", "1-5 months"), ("6-11 months", "6-11 months")]
T1112 = {
    ("father", "All races"): ([23.0, 33.0, 27.4, 19.0, 20.6, 17.4],
                              [[9.8, 12.0, 10.5, 8.5, 10.5, 8.6], [5.6, 6.6, 6.7, 4.9, 5.4, 4.8],
                               [1.7, 3.2, 2.1, 1.2, 1.1, 0.8], [4.3, 8.0, 5.3, 3.4, 2.5, 2.5],
                               [1.7, 3.2, 2.8, 1.1, 1.2, 0.7]]),
    ("father", "White"): ([20.8, 30.3, 23.9, 17.6, 19.0, 17.0],
                          [[9.1, 11.0, 10.2, 8.0, 9.9, 8.1], [5.3, 6.8, 5.7, 4.7, 4.9, 4.8],
                           [1.4, 2.8, 1.7, 1.0, 1.1, 0.9], [3.5, 6.9, 4.0, 3.0, 2.0, 2.4],
                           [1.5, 2.8, 2.3, 0.9, 1.1, 0.8]]),
    ("mother", "All races"): ([23.0, 35.2, 27.7, 19.5, 15.9, 20.0],
                              [[9.8, 12.4, 11.2, 8.9, 7.0, 10.3], [5.6, 7.0, 6.3, 5.1, 4.8, 5.1],
                               [1.7, 3.6, 2.2, 1.2, 0.5, 1.1], [4.3, 8.1, 6.0, 2.9, 2.7, 2.6],
                               [1.7, 4.1, 2.1, 1.3, 0.9, 0.9]]),
    ("mother", "White"): ([20.8, 32.0, 24.6, 18.0, 15.0, 19.6],
                          [[9.1, 11.4, 10.6, 8.5, 6.2, 10.3], [5.3, 6.7, 5.9, 4.8, 5.0, 4.7],
                           [1.4, 3.2, 1.8, 1.1, 0.5, 1.1], [3.5, 7.1, 4.5, 2.6, 2.5, 2.5],
                           [1.5, 3.6, 1.8, 1.1, 0.8, 1.0]]),
}
for (parent, race), (tot, M) in T1112.items():
    tab = "Table 11, p.31" if parent == "father" else "Table 12, p.32"
    for c in range(6):
        s = sum(M[a][c] for a in range(5))
        chk(f"S22 T11/12 age parts sum {parent} {race} col{c}", abs(s - tot[c]) <= 0.25, f"{s:.1f} vs {tot[c]}")
    for a, (alab, aspan) in enumerate(AGES):
        for c, (lab, lo, hi) in enumerate(EDU, start=1):
            add(**S22, table_or_page=tab, population=f"{race} legitimate live births, both sexes",
                parent=parent, schooling_category_as_published=lab, schooling_years_low=lo,
                schooling_years_high=hi,
                measure=f"infant deaths at age {alab} per 1,000 legitimate live births",
                value=f"{M[a][c]:.1f}", value_all_groups=f"{M[a][0]:.1f}", n_births_or_cases="",
                age_span=aspan,
                transcription_check=("Read from rendered page image and PDF text layer (agree, except one OCR "
                                     "glyph '4.%' read as 4.8 from image); five age components sum to printed "
                                     "'Less than 1 year' rate within rounding."),
                notes="Denominator is live births (not survivors to the start of the interval). "
                      "Neonatal = first three rows; postneonatal = last two.")
BLK = {
    "father": ("Table 11, p.31", [[39.5, 42.4, 44.8, 33.5], [14.7, 15.7, 12.1, 15.8], [8.3, 6.6, 12.0, 7.0],
                                  [3.7, 4.8, 4.5, 2.3], [9.9, 11.9, 11.7, 7.1], [2.9, 3.5, 4.6, 1.3]]),
    "mother": ("Table 12, p.32", [[39.5, 45.9, 41.7, 34.0], [14.7, 16.9, 13.1, 14.9], [8.3, 8.6, 8.1, 8.3],
                                  [3.7, 4.9, 4.4, 2.4], [9.9, 11.7, 13.3, 5.9], [2.9, 3.8, 2.8, 2.5]]),
}
BEDU = [("8 years or less", 0, 8), ("9-11 years", 9, 11), ("12 years or more (12, 13-15 and 16+ combined in source)", 12, "")]
BAGES = [("under 1 year (all infant deaths)", "0-1")] + [(f"age {a}", s) for a, s in AGES]
for parent, (tab, M) in BLK.items():
    for c in range(4):
        s = sum(M[a][c] for a in range(1, 6))
        chk(f"S22 T11/12 black age parts sum {parent} col{c}", abs(s - M[0][c]) <= 0.25, f"{s:.1f} vs {M[0][c]}")
    for a, (alab, aspan) in enumerate(BAGES):
        for c, (lab, lo, hi) in enumerate(BEDU, start=1):
            add(**S22, table_or_page=tab, population="Black legitimate live births, both sexes",
                parent=parent, schooling_category_as_published=lab, schooling_years_low=lo,
                schooling_years_high=hi,
                measure=("infant deaths per 1,000 legitimate live births" if a == 0 else
                         f"infant deaths at {alab} per 1,000 legitimate live births"),
                value=f"{M[a][c]:.1f}", value_all_groups=f"{M[a][0]:.1f}", n_births_or_cases="",
                age_span=aspan,
                transcription_check="Read from rendered page image and PDF text layer (agree); age components "
                                    "sum to the printed under-1-year rate within rounding.",
                notes="Source brackets the three highest schooling classes into one figure for Black infants.")

# ---------------------------------------------------------------- Preston & Haines, Fatal Years
FY = dict(
    source_short="Preston & Haines 1991 (Fatal Years) ch.3",
    full_citation=("Preston SH, Haines MR. Fatal Years: Child Mortality in Late Nineteenth-Century America. "
                   "Princeton University Press for NBER, 1991. Chapter 3, 'Differences in Child Mortality "
                   "among Social, Economic, and Residential Groups', pp. 88-136."),
    url="https://www.nber.org/system/files/chapters/c11543/c11543.pdf",
    data_years="1900 census (children ever born / surviving); deaths mostly c.1885-1900",
)
FY_TOT = (1.0088, 13429, 41386, 0.19287)
FY31 = [  # parent, category, index, women, CEB, q5, se
    ("mother", "Wife literate", 0.9382, 11598, 33995, 0.17937, 0.00208),
    ("mother", "Wife illiterate", 1.3467, 1571, 6683, 0.25748, 0.00535),
    ("father", "Husband literate", 0.9545, 11562, 34732, 0.18249, 0.00207),
    ("father", "Husband illiterate", 1.3097, 1333, 5457, 0.25040, 0.00586),
    ("either", "Husband and wife: both literate", 0.9186, 10704, 31352, 0.17563, 0.00215),
    ("either", "Husband and wife: only husband literate", 1.3298, 668, 2891, 0.25424, 0.00810),
    ("either", "Husband and wife: only wife literate", 1.2239, 481, 1852, 0.23400, 0.00984),
    ("either", "Husband and wife: neither literate", 1.3482, 830, 3532, 0.25776, 0.00736),
]
FY_CHECK = ("Text layer of NBER PDF compared with rendered page image (digits agree; text layer shows "
            "'3.532' where image shows 3,532); q(5) = index x 0.19119 (West level 13 standard stated on p.90) "
            "reproduces every printed q(5) to 5 decimals (script check).")
for parent, lab, idx, w, ceb, q5, se in FY31:
    chk(f"FY q5=index*.19119 {lab}", abs(idx * 0.19119 - q5) < 6e-5, f"{idx*0.19119:.5f} vs {q5}")
    common = dict(**FY, table_or_page="Table 3.1 panel 5 (Literacy), p.91",
                  population="Currently married women married 0-24 years, all races, 1900 census sample",
                  parent=parent, schooling_category_as_published=lab + " (able to read and write any language)",
                  n_births_or_cases=f"{ceb} children ever born; {w} women", age_span="0-5 (index pools exposure up to ~age 20, scaled to q(5))",
                  transcription_check=FY_CHECK)
    add(**common, measure="child mortality index (ratio of actual to expected child deaths; West level 13 standard)",
        value=f"{idx:.4f}", value_all_groups=f"{FY_TOT[0]:.4f}",
        notes="Literacy, not years of schooling: the 1900 census asked only ability to read/write. "
              "Index of 1 = national average of sample.")
    add(**common, measure="q(5) (proportion dying before age 5, = index x 0.19119)",
        value=f"{q5:.5f}", value_all_groups=f"{FY_TOT[3]:.5f}",
        notes=f"Printed standard error {se:.5f}. Derived by the authors from the index, not independently estimated.")
chk("FY T3.6 total ratio = 1.3467/0.9382", abs(1.3467 / 0.9382 - 1.44) < 0.01, f"{1.3467/0.9382:.3f} vs 1.44")
FY36 = [("All women", 1.50, 1.51, 1.44), ("White", 1.33, 1.39, 1.33), ("Native white", 1.78, 1.44, 1.39),
        ("Native white, native mother", 2.12, 1.45, 1.47), ("Native white, foreign mother", 1.27, 0.93, 1.04),
        ("Foreign-born white", 1.13, 1.16, 1.14), ("Black", 1.18, 1.06, 1.03)]
for grp, urb, rur, tot in FY36:
    for place, v in (("Total", tot), ("Urban", urb), ("Rural", rur)):
        add(**FY, table_or_page="Table 3.6, p.117",
            population=f"{grp}; {place}; currently married women married 0-24 years, 1900",
            parent="mother", schooling_category_as_published="Illiterate relative to literate women",
            measure="ratio of child mortality index of illiterate women to that of literate women",
            value=f"{v:.2f}", value_all_groups="", n_births_or_cases="",
            age_span="0-5 (index; see Table 3.1 rows)",
            transcription_check="Text layer compared with 170-dpi page image (agree); 'All women / Total' 1.44 "
                                "reproduced from Table 3.1 indices 1.3467/0.9382.",
            notes="A ratio of two group indices, not a rate. City-size columns of the table not transcribed.")

# ---------------------------------------------------------------- Woodbury 1925 (father's earnings, no schooling)
WB = dict(
    source_short="Woodbury 1925 (Children's Bureau Pub. 142)",
    full_citation=("Woodbury RM. Causal Factors in Infant Mortality: A Statistical Study Based on Investigations "
                   "in Eight Cities. U.S. Department of Labor, Children's Bureau Publication No. 142. "
                   "Washington: GPO, 1925."),
    url="https://archive.org/download/causalfactorsini00unit/causalfactorsini00unit.pdf",
    data_years="births 1911-1915 (seven cities for the earnings tabulation)",
)
WB134 = [("Less than $450", 3085, 515, 166.9, 55.8), ("$450-$549", 2827, 355, 125.6, 46.0),
         ("$550-$649", 2908, 339, 116.6, 43.3), ("$650-$849", 5050, 543, 107.5, 46.5),
         ("$850-$1,049", 3345, 277, 82.8, 38.0), ("$1,050-$1,249", 1391, 89, 64.0, 33.1),
         ("$1,250 and over", 2252, 133, 59.1, 38.2), ("No earnings", 313, 66, 210.9, 60.7),
         ("Not reported", 365, 51, 139.7, 41.1)]
chk("Woodbury births sum", sum(r[1] for r in WB134) == 21536, str(sum(r[1] for r in WB134)))
chk("Woodbury deaths sum", sum(r[2] for r in WB134) == 2368, str(sum(r[2] for r in WB134)))
chk("Woodbury total rate", abs(2368 / 21536 * 1000 - 110.0) < 0.06, f"{2368/21536*1000:.2f}")
for lab, b, d, imr, nmr in WB134:
    chk(f"Woodbury rate {lab}", abs(d / b * 1000 - imr) < 0.06, f"{d/b*1000:.2f} vs {imr}")
    base = dict(**WB, table_or_page="Table 134, p.148",
                population="Live births in seven cities (legitimate; all colors and nativities)",
                parent="father", schooling_category_as_published=f"NOT SCHOOLING - father's annual earnings: {lab}",
                transcription_check=("Read from 300-dpi crop of scanned page; live births and infant deaths sum "
                                     "exactly to printed totals (21,536; 2,368); deaths/births x 1,000 reproduces "
                                     "every printed infant mortality rate. Neonatal rates read from image; four of "
                                     "them (60.7, 55.8, 33.1, 38.2) are repeated in the text on p.151."),
                notes="No parental schooling or literacy tabulation exists in this report (Preston & Haines 1991 "
                      "p.117 state mother's literacy was dropped from the final report as a weak correlate). "
                      "Earnings rows included only as a socioeconomic proxy for the 1911-15 period.")
    add(**base, measure="infant deaths per 1,000 live births", value=f"{imr:.1f}", value_all_groups="110.0",
        n_births_or_cases=f"{b} live births; {d} infant deaths", age_span="0-1")
    add(**base, measure="neonatal deaths (under 1 month) per 1,000 live births", value=f"{nmr:.1f}",
        value_all_groups="44.4", n_births_or_cases=f"{b} live births", age_span="0-1 month")

# ---------------------------------------------------------------- Rochester 1923 (Baltimore; mother's literacy)
RO = dict(
    source_short="Rochester 1923 (Children's Bureau Pub. 119, Baltimore)",
    full_citation=("Rochester A. Infant Mortality: Results of a Field Study in Baltimore, Md., Based on Births in "
                   "One Year. U.S. Department of Labor, Children's Bureau Publication No. 119. Washington: GPO, 1923."),
    url="https://archive.org/download/infantmortalityr00roch/infantmortalityr00roch.pdf",
    data_years="live births in 1915 (Baltimore, Md.)",
)
RO127 = [  # group, lit births, lit deaths, lit rate, illit births, illit deaths, illit rate
    ("All mothers", 9746, 979, 100.5, 1041, 136, 130.6),
    ("Native white mothers", 6610, 622, 94.1, 127, 24, 189.0),
    ("Foreign-born white mothers", 1987, 174, 87.6, 761, 89, 117.0),
    ("Colored mothers", 1149, 183, 159.3, 153, 23, 150.3),
]
chk("Rochester T127 literate births sum", 6610 + 1987 + 1149 == 9746)
chk("Rochester T127 literate deaths sum", 622 + 174 + 183 == 979)
chk("Rochester T127 illiterate births sum", 127 + 761 + 153 == 1041)
chk("Rochester T127 illiterate deaths sum", 24 + 89 + 23 == 136)
for grp, lb, ld, lr, ib, idd, ir in RO127:
    for lab, b, d, r in (("Literate mothers", lb, ld, lr), ("Illiterate mothers", ib, idd, ir)):
        chk(f"Rochester T127 rate {grp} {lab}", abs(d / b * 1000 - r) < 0.06, f"{d/b*1000:.2f} vs {r}")
        add(**RO, table_or_page="Table 127, p.332 (group header rows)",
            population=f"{grp}; legitimate live births in Baltimore, 1915", parent="mother",
            schooling_category_as_published=lab + " (literacy = able to read and write; not years of schooling)",
            measure="infant deaths per 1,000 live births", value=f"{r:.1f}", value_all_groups="",
            n_births_or_cases=f"{b} live births; {d} infant deaths", age_span="0-1",
            transcription_check="Read from 150-dpi scan image; deaths/births x 1,000 reproduces each printed rate; "
                                "native white + foreign-born white + colored births and deaths sum exactly to the "
                                "'All mothers' row.",
            notes="No literate+illiterate combined rate is printed in this table. One city, one birth year. "
                  "Rows by father's earnings within literacy (same table) not transcribed.")
RO128 = [("Total", 118, 119.9), ("Native white mothers", 23, 14.9), ("Jewish mothers", 8, 7.2),
         ("Polish mothers", 38, 44.4), ("Italian mothers", 19, 18.0),
         ("All other foreign-born white mothers", 11, 12.9), ("Colored mothers", 19, 22.5)]
chk("Rochester T128 actual sum", sum(r[1] for r in RO128[1:]) == 118)
chk("Rochester T128 expected sum", abs(sum(r[2] for r in RO128[1:]) - 119.9) < 0.05)
for grp, act, exp in RO128:
    for meas, v in (("actual infant deaths among infants of illiterate mothers", str(act)),
                    ("expected infant deaths among infants of illiterate mothers (at rates of all infants in the "
                     "same nationality and father's-earnings group)", f"{exp:.1f}")):
        add(**RO, table_or_page="Table 128, p.333",
            population=f"{grp}; births in 1915 to illiterate mothers, Baltimore (father's earnings 'none'/'not reported' omitted)",
            parent="mother", schooling_category_as_published="Illiterate mothers",
            measure=meas, value=v, value_all_groups="", n_births_or_cases="997 live births to illiterate mothers in total (1,041 less 44 omitted)" if grp == "Total" else "",
            age_span="0-1",
            transcription_check="Read from 220-dpi crop of scan; group actual deaths sum to 118 and expected to 119.9 "
                                "as printed; 118 = 136 (Table 127) less the 18 omitted deaths stated in the footnote.",
            notes="Source prints actual and expected deaths, not their ratio. Standardised for mother's color/"
                  "nationality and father's earnings.")

# ---------------------------------------------------------------- Mare 1982
MA = dict(
    source_short="Mare 1982 (AJPH)",
    full_citation=("Mare RD. Socioeconomic effects on child mortality in the United States. American Journal "
                   "of Public Health 1982;72(6):539-547. (Erratum AJPH 72(10):1106 concerns only a grant number.)"),
    url="https://pmc.ncbi.nlm.nih.gov/articles/PMC1650137/",
    data_years="June 1975 CPS fertility supplement; children born June 1955-June 1975",
)
MA_CHECK = ("Read from PMC page-scan PNG (816x1088) enlarged 3x; ln(alpha) recomputed from the two printed "
            "percentages and compared with printed ln(alpha) (script check; agreement within rounding unless "
            "flagged in notes).")


def lnalpha(lo, hi):
    return math.log((lo / (100 - lo)) / (hi / (100 - hi)))


MA2 = [  # race-sex, years since birth, n_lo, pct_lo, n_hi, pct_hi, printed lnalpha
    ("White males", "0-4", 1034, 1.94, 3018, 1.53, .24), ("White males", "5-9", 1172, 2.98, 3173, 1.96, .43),
    ("White males", "10-14", 1429, 3.36, 3441, 1.94, .56), ("White males", "15-19", 1547, 3.81, 3528, 2.18, .59),
    ("White females", "0-4", 970, 1.24, 2816, 0.99, .22), ("White females", "5-9", 1134, 1.85, 3059, 1.34, .33),
    ("White females", "10-14", 1399, 1.79, 3426, 1.52, .17), ("White females", "15-19", 1428, 2.31, 3304, 1.66, .33),
    ("Black males", "0-9", 427, 2.34, 638, 1.41, .52), ("Black males", "10-19", 621, 3.22, 532, 1.50, .78),
    ("Black females", "0-9", 405, 1.72, 643, 2.18, -.24), ("Black females", "10-19", 579, 2.94, 567, 2.47, .18),
]
for grp, yrs, nlo, plo, nhi, phi, la in MA2:
    c = lnalpha(plo, phi)
    ok = abs(c - la) <= 0.02
    chk(f"Mare T2 lnalpha {grp} {yrs}", ok, f"{c:.3f} vs {la}")
    for lab, lo, hi, n, p in (("Less than 12 grades", 0, 11, nlo, plo), ("12 grades or more", 12, "", nhi, phi)):
        add(**MA, table_or_page="Table 2, p.542", population=f"{grp}; children born {yrs} years before June 1975",
            parent="mother", schooling_category_as_published=lab, schooling_years_low=lo, schooling_years_high=hi,
            measure="percentage of children ever born who had died by June 1975",
            value=f"{p:.2f}", value_all_groups="", n_births_or_cases=f"{n} births", age_span=f"birth to survey (children aged {yrs} if alive)",
            transcription_check=MA_CHECK,
            notes=(f"Printed ln(alpha) {la:+.2f}; recomputed {c:+.3f}"
                   + ("" if ok else " (DISCREPANT - check digits)") +
                   ". Author states CPS undercounts child deaths by ~25% (whites) and ~50% (blacks); "
                   "mortality cumulated from birth, so it mixes infant and later deaths."))
MA4 = [("Males", "0-9", 2.15, 1.74, 1.96), ("Males", "10-19", 3.68, 2.13, 2.59),
       ("Females", "0-9", 1.60, 1.23, 1.32), ("Females", "10-19", 2.08, 1.59, 1.74)]
for sex, yrs, plo, phi, ptot in MA4:
    chk(f"Mare T4 total between groups {sex} {yrs}", min(plo, phi) <= ptot <= max(plo, phi), f"{phi}<= {ptot} <={plo}")
    for lab, lo, hi, p in (("<12", 0, 11, plo), (">=12", 12, "", phi)):
        add(**MA, table_or_page="Table 4, p.543, 'Total' (all incomes) column",
            population=f"White {sex.lower()}; children born {yrs} years before June 1975; families reporting income",
            parent="mother", schooling_category_as_published=lab + " grades", schooling_years_low=lo,
            schooling_years_high=hi, measure="percentage of children ever born who had died by June 1975",
            value=f"{p:.2f}", value_all_groups=f"{ptot:.2f}",
            n_births_or_cases=("sample N (both schooling groups) from Table 5: " +
                               {"Males0-9": "8014", "Males10-19": "9269", "Females0-9": "7622",
                                "Females10-19": "8898"}[sex + yrs]),
            age_span=f"birth to survey (children aged {yrs} if alive)",
            transcription_check="Read from PMC page-scan PNG enlarged 2.5x; printed Total lies between the two "
                                "schooling groups (script check). Only table in this source with an all-groups figure.",
            notes="Restricted to families reporting 1974 income, so not identical to pooling Table 2 rows.")
MA6 = [("0-5", 2.54, 1.98, .319, 1.86, 1.48, .278), ("5-10", 0.32, 0.20, .469, 0.19, 0.13, .409),
       ("10-15", 0.31, 0.18, .561, 0.16, 0.13, .197), ("15-20", 0.59, 0.36, .512, 0.29, 0.20, .378)]
for age, mlo, mhi, mla, flo, fhi, fla in MA6:
    for sex, plo, phi, la in (("males", mlo, mhi, mla), ("females", flo, fhi, fla)):
        c = lnalpha(plo, phi)
        ok = abs(c - la) <= 0.005 / plo + 0.005 / phi + 0.002  # 2-decimal rounding of the q's
        chk(f"Mare T6 lnalpha {sex} {age}", ok, f"{c:.3f} vs {la}")
        for lab, lo, hi, p in (("<12", 0, 11, plo), (">=12", 12, "", phi)):
            add(**MA, table_or_page="Table 6, p.545", population=f"US white {sex}",
                parent="mother", schooling_category_as_published=lab + " grades (mother's schooling)",
                schooling_years_low=lo, schooling_years_high=hi,
                measure="nqx x 100 (probability of dying between exact ages x and x+n, conditional on survival to x)",
                value=f"{p:.2f}", value_all_groups="", n_births_or_cases="", age_span=age,
                transcription_check=MA_CHECK,
                notes=(f"Printed ln(alpha) {la:.3f}; recomputed from the two-decimal q's {c:.3f}"
                       + ("" if ok else " - DOES NOT MATCH beyond what 2-decimal rounding of the q's allows: the "
                          "source row is internally inconsistent (or ln(alpha) was computed from unpublished "
                          "figures); digits re-read twice from the enlarged scan; erratum does not address it") +
                       ". MODEL-BASED: author adjusted Table 2 percentages for undercount and interpolated in "
                       "Coale-Demeny West model life tables; not a direct tabulation."))

# ---------------------------------------------------------------- Health US 1995 (linked files)
HU = dict(
    source_short="NCHS Health US 1995, Table 21 (linked birth/infant death files)",
    full_citation=("National Center for Health Statistics. Health, United States, 1995. Hyattsville MD: Public "
                   "Health Service, 1996. Table 21: Infant mortality rates for mothers 20 years of age and over, "
                   "according to educational attainment, detailed race of mother, and Hispanic origin of mother: "
                   "Selected States, 1983-91 birth cohorts."),
    url="https://www.cdc.gov/nchs/data/hus/hus95.pdf",
)
HU21 = {  # (race): {edu: (1983, 1983-85)}
    "All mothers": [(16.2, 15.7), (10.5, 10.4), (8.2, 7.9)],
    "White": [(13.8, 13.4), (9.0, 8.8), (7.2, 6.9)],
    "Black": [(22.9, 21.8), (17.7, 17.7), (15.4, 15.4)],
}
HEDU = [("Less than 12 years of education", 0, 11), ("12 years of education", 12, 12),
        ("13 or more years of education", 13, "")]
for race, vals in HU21.items():
    chk(f"HUS95 monotone {race}", vals[0][0] > vals[1][0] > vals[2][0], str(vals))
    for (lab, lo, hi), (v83, v8385) in zip(HEDU, vals):
        for yrs, v in (("1983 birth cohort", v83), ("1983-85 birth cohorts", v8385)):
            add(**HU, table_or_page="Table 21, p.99 (PDF p.107)", data_years=yrs,
                population=f"{race}; mothers aged 20 and over; 47 States and DC (excludes CA, TX, WA)",
                parent="mother", schooling_category_as_published=lab, schooling_years_low=lo,
                schooling_years_high=hi, measure="infant deaths per 1,000 live births",
                value=f"{v:.1f}", value_all_groups="", n_births_or_cases="", age_span="0-1",
                transcription_check="Born-digital PDF; copied from pdftotext -layout output and re-read against "
                                    "column headers; rates fall monotonically with education in every row.",
                notes="No all-education figure printed in this table. Mothers under 20 excluded by the source. "
                      "Far later than the five cohorts (born 1920-60); included as the end-point of the series.")

# ---------------------------------------------------------------- Singh & Yu 1996 (family income, not schooling)
SYC = dict(
    source_short="Singh & Yu 1996a (AJPH, childhood)",
    full_citation=("Singh GK, Yu SM. US childhood mortality, 1950 through 1993: trends and socioeconomic "
                   "differentials. American Journal of Public Health 1996;86(4):505-512."),
    url="https://pmc.ncbi.nlm.nih.gov/articles/PMC1380550/",
    data_years="National Longitudinal Mortality Study, 1979-1985 follow-up",
)
SY_NOTE = ("NOT SCHOOLING - family income. This paper's only education variable is county-level (Area Resource "
           "File regression), not parental schooling. Cox hazard ratio controlling for sex, race and rural/urban "
           "residence. ")
SY_CHK = "Read from PMC page-scan PNG enlarged 2-2.4x; figures appear in running text, no totals to check against."
add(**SYC, table_or_page="text, pp.509", population="Children aged 1-4 at baseline (39,152 children; 42 deaths in 5-year follow-up)",
    parent="either", schooling_category_as_published="NOT SCHOOLING - family income < $10,000 (reference >= $15,000)",
    measure="hazard ratio of death (all causes) relative to family income >= $15,000",
    value="3", value_all_groups="", n_births_or_cases="39,152 children; 42 deaths", age_span="1-4",
    transcription_check=SY_CHK, notes=SY_NOTE + "Printed as '3' with 95% CI 1.39, 8.05.")
add(**SYC, table_or_page="text, p.509", population="Children aged 1-4 at baseline (39,152 children; 42 deaths in 5-year follow-up)",
    parent="either", schooling_category_as_published="NOT SCHOOLING - family income $10,000-$14,999 (reference >= $15,000)",
    measure="hazard ratio of death (all causes) relative to family income >= $15,000",
    value="3.4", value_all_groups="", n_births_or_cases="39,152 children; 42 deaths", age_span="1-4",
    transcription_check=SY_CHK, notes=SY_NOTE + "95% CI 1.16, 7.85.")
add(**SYC, table_or_page="text, pp.509-510", population="Children aged 5-14 in 1979-81 (102,292 children; 150 deaths)",
    parent="either", schooling_category_as_published="NOT SCHOOLING - family income < $20,000 (reference >= $20,000)",
    measure="hazard ratio of death (all causes) relative to family income >= $20,000",
    value="1.62", value_all_groups="", n_births_or_cases="102,292 children; 150 deaths", age_span="5-14",
    transcription_check=SY_CHK, notes=SY_NOTE + "95% CI 1.08, 2.41. Source reports no consistent gradient across finer income classes.")
SYY = dict(
    source_short="Singh & Yu 1996b (AJPH, adolescents/young adults)",
    full_citation=("Singh GK, Yu SM. Trends and differentials in adolescent and young adult mortality in the "
                   "United States, 1950 through 1993. American Journal of Public Health 1996;86(4):560-564."),
    url="https://pmc.ncbi.nlm.nih.gov/articles/PMC1380561/",
    data_years="National Longitudinal Mortality Study, 1979-1985 follow-up",
)
for lab, hr, ci in (("< $10,000", "1.67", "1.30, 2.15"), ("$10,000-$14,999", "1.52", "1.15, 2.01"),
                    ("$15,000-$19,999", "1.19", "0.86, 1.64"), ("$20,000-$24,999", "1.14", "0.82, 1.58"),
                    ("Income unknown", "1.78", "1.22, 2.59")):
    add(**SYY, table_or_page="Table 2, p.563, Total mortality, Crude hazard ratio",
        population="US adolescents and young adults aged 15-24 (n = 114,706)", parent="either",
        schooling_category_as_published=f"NOT SCHOOLING - family income {lab} (reference >= $25,000)",
        measure="crude hazard ratio of death (all causes) relative to family income >= $25,000",
        value=hr, value_all_groups="", n_births_or_cases="114,706 persons (all income groups)", age_span="15-24",
        transcription_check="Read from PMC page-scan PNG enlarged 2.4x; each hazard ratio lies inside its printed 95% CI.",
        notes=f"NOT SCHOOLING - family income (household of residence; for older youths not necessarily the "
              f"parental household). 95% CI {ci}. The table's education rows are the youth's OWN education "
              f"(ages 20-24), so were not transcribed.")
    lo, hi = (float(x) for x in ci.split(","))
    chk(f"SinghYu youth HR in CI {lab}", lo <= float(hr) <= hi, f"{lo}<={hr}<={hi}")

# ---------------------------------------------------------------- write + report
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=COLS)
    w.writeheader()
    w.writerows(rows)
bad = [c for c in checks if not c[1]]
print(f"rows written: {len(rows)} -> {os.path.normpath(OUT)}")
print(f"checks: {len(checks)} run, {len(bad)} failed")
for lab, ok, det in bad:
    print("  FAILED:", lab, "|", det)
by = {}
for r in rows:
    by[r["source_short"]] = by.get(r["source_short"], 0) + 1
for k, v in by.items():
    print(f"  {v:4d}  {k}")
