"""Task 5 - values transcribed by hand from documents fetched in this session.

Every block names the fetched file, the table/page, and the internal arithmetic check that
`task5_build_child_cost.py` runs on it (row sums / column totals printed in the source).
Nothing here comes from memory. Local copies live under data/raw/child_return/task5/<dir>/.
"""

# ---------------------------------------------------------------------------------------------
# 1972-73  BLS Bulletin 1992 (1978), "Consumer Expenditure Survey: Integrated Diary and Interview
# Survey Data, 1972-73".  https://fraser.stlouisfed.org/files/docs/publications/bls/bls_1992_1978.pdf
# Read from the pdftotext -layout text layer (clean OCR); numbers with dropped decimal points in the
# OCR (clothing rows of Table 10) were restored and are verified by the column-sum check below.
# ---------------------------------------------------------------------------------------------
B1992_URL = "https://fraser.stlouisfed.org/files/docs/publications/bls/bls_1992_1978.pdf"

# Table 10 (pp. 90-95) FAMILY COMPOSITION, all urban+rural families and single consumers
T10_COLS = ["all", "hw_total", "hw_only", "hw_oldest_under6", "hw_oldest_6_17", "hw_oldest_18plus",
            "hw_other", "one_parent", "single_other"]
T10 = {
    "universe_000": [71220, 47836, 16292, 5827, 13298, 9308, 3111, 3470, 19913],
    "family_size": [2.9, 3.5, 1.9, 3.3, 4.6, 4.3, 4.5, 3.2, 1.4],
    "children_u18": [1.0, 1.3, 0.0, 1.5, 2.6, 1.2, 1.7, 2.2, 0.2],
    "age_head": [48, 46, 54, 28, 39, 51, 50, 36, 54],
    "total": [8270.48, 9790.83, 7718.63, 9134.71, 10601.01, 12576.17, 10661.51, 6565.77, 4921.55],
    "food": [1595.57, 1909.76, 1416.42, 1583.32, 2245.20, 2521.97, 2344.41, 1414.17, 873.02],
    "alcohol": [110.43, 122.73, 114.24, 106.36, 128.91, 134.86, 152.31, 64.01, 92.76],
    "tobacco": [129.91, 153.01, 123.60, 135.50, 166.95, 185.44, 183.94, 111.31, 77.74],
    "housing": [2550.87, 2895.52, 2386.79, 3288.13, 3194.98, 3150.50, 2807.64, 2445.87, 1741.72],
    "clothing": [565.38, 679.22, 455.56, 588.68, 806.06, 936.73, 707.38, 534.81, 297.26],
    "clothing_children_under2": [14.47, 18.90, 3.99, 73.89, 14.87, 14.91, 23.19, 17.00, 3.38],
    "dry_cleaning": [81.98, 84.46, 80.46, 95.81, 76.38, 91.06, 98.93, 99.89, 72.91],
    "transport": [1597.16, 1953.73, 1509.29, 1751.13, 1883.64, 2840.54, 2309.53, 943.94, 854.77],
    "health": [527.55, 634.15, 584.31, 540.41, 623.32, 769.61, 731.53, 267.65, 317.85],
    "personal_care": [165.21, 196.63, 170.55, 128.47, 214.25, 260.55, 213.51, 126.02, 96.58],
    "recreation": [707.95, 867.74, 721.55, 728.34, 993.45, 1050.59, 810.03, 394.92, 378.44],
    "reading": [47.72, 55.62, 49.30, 50.27, 62.64, 63.30, 45.79, 29.21, 31.97],
    "education": [105.52, 140.40, 25.21, 43.98, 94.06, 462.03, 159.02, 67.70, 28.02],
    "misc": [85.23, 97.85, 81.36, 94.32, 111.18, 108.98, 97.46, 66.26, 58.50],
}
# Table 2 (pp. 36-41) FAMILY SIZE
T2_COLS = ["all", "1", "2", "3", "4", "5", "6plus"]
T2 = {
    "universe_000": [71220, 16761, 19447, 11456, 10668, 6406, 6482],
    "family_size": [2.9, 0.9, 2.0, 2.9, 3.9, 4.9, 6.8],
    "children_u18": [1.0, 0.0, 0.1, 0.7, 1.7, 2.5, 4.2],
    "total": [8270.48, 4442.14, 7487.37, 9289.81, 10710.16, 11487.75, 11725.89],
    "food": [1595.57, 773.45, 1377.93, 1760.73, 2088.85, 2336.38, 2704.69],
    "alcohol": [110.43, 92.37, 107.69, 116.30, 114.45, 131.16, 130.33],
    "tobacco": [129.91, 68.05, 121.04, 152.58, 159.85, 173.81, 183.84],
    "housing": [2550.87, 1648.35, 2356.41, 2835.86, 3172.86, 3309.49, 3202.87],
    "clothing": [565.38, 242.68, 451.34, 632.43, 782.34, 879.75, 955.80],
    "clothing_children_under2": [14.47, 2.17, 4.82, 29.06, 24.67, 18.42, 28.72],
    "dry_cleaning": [81.98, 71.54, 81.21, 89.64, 86.17, 83.34, 89.53],
    "transport": [1597.16, 741.09, 1437.31, 1926.67, 2153.64, 2181.70, 2215.30],
    "health": [527.55, 269.92, 561.56, 576.03, 647.08, 694.94, 645.86],
    "personal_care": [165.21, 85.16, 164.85, 186.43, 205.82, 224.06, 216.68],
    "recreation": [707.95, 355.14, 670.01, 743.24, 956.08, 1034.99, 951.88],
    "reading": [47.72, 29.71, 47.17, 49.45, 62.53, 61.35, 55.05],
    "education": [105.52, 10.96, 29.02, 125.59, 184.35, 260.39, 262.50],
    "misc": [85.23, 53.73, 81.83, 94.86, 96.14, 116.39, 111.55],
}
SUM_ITEMS = ["food", "alcohol", "tobacco", "housing", "clothing", "dry_cleaning", "transport", "health",
             "personal_care", "recreation", "reading", "education", "misc"]   # must add to "total"
# Table 1 (pp. 24-35) FAMILY INCOME BEFORE TAXES, complete-reporting classes only
T1_CLASSES = ["<3000", "3000-3999", "4000-4999", "5000-5999", "6000-6999", "7000-7999", "8000-9999",
              "10000-11999", "12000-14999", "15000-19999", "20000-24999", "25000+"]
T1 = {
    # 10th entry is OCR-damaged in the scan ("9,9%"); 9,998 = 67,447 (printed complete-reporting total)
    # minus the other eleven classes.  Used only as a regression weight.
    "universe_000": [9065, 3991, 3624, 3282, 3401, 3251, 6594, 6278, 8375, 9998, 5028, 4560],
    "family_size": [1.4, 1.9, 2.1, 2.4, 2.5, 2.7, 2.8, 3.2, 3.4, 3.6, 3.8, 3.8],
    "total": [3211.25, 4173.28, 4774.31, 5399.71, 6022.86, 6501.42, 7332.13, 8284.48, 9387.65, 11065.34,
              13072.69, 17289.62],
    "food": [721.55, 957.68, 1096.06, 1220.44, 1259.23, 1392.08, 1516.26, 1655.71, 1903.31, 2107.69,
             2405.45, 2844.60],
}

# ---------------------------------------------------------------------------------------------
# 1960-61 and 1950  BLS Bulletin 1570-2 (Nov 1968), "Revised Equivalence Scale for Estimating
# Equivalent Incomes or Budget Costs by Family Type".
# https://fraser.stlouisfed.org/files/docs/publications/bls/bls_1570-2_1968.pdf
# Table 1 (p. 4): scale values, base = 4 persons, head 35-54, 2 children, older 6-15 = 100.  Derived by
# BLS from the 1960-61 CES with the Engel (food share of after-tax income) criterion, elasticity 0.5,
# then GRAPHICALLY SMOOTHED twice by BLS (steps 3-4, p. 3).  Read from text layer and re-read on the
# page image (OCR renders "110" as "no").   None = "--" in the source.
# ---------------------------------------------------------------------------------------------
B1570_URL = "https://fraser.stlouisfed.org/files/docs/publications/bls/bls_1570-2_1968.pdf"
# (n_children, oldest-child age band) -> (head under 35, head 35-54)
BLS_SCALE_1960 = {
    (0, "none"): (49, 60),
    (1, "under6"): (62, 69), (1, "6-15"): (62, 82), (1, "16-17"): (None, 91),
    (2, "under6"): (72, 80), (2, "6-15"): (77, 100), (2, "16-17"): (None, 113),
    (3, "under6"): (87, 97), (3, "6-15"): (96, 116), (3, "16-17"): (None, 128),
    ("4+", "under6"): (101, None), ("4+", "6-15"): (110, 132), ("4+", "16-17"): (None, 146),
}
# Table 2 (p. 8), column "BLS percent of income spent on food in 1950" (specified 4-person family = 100)
BLS_SCALE_1950 = {(0, "none"): 66, (1, "6-15"): 87, (2, "6-15"): 100, (3, "6-15"): 120, ("4+", "6-15"): 137}

# ---------------------------------------------------------------------------------------------
# Historical Statistics of the United States, Colonial Times to 1970, Part 1, Chapter G (Census, 1975)
# https://www2.census.gov/library/publications/1975/compendia/hist_stats_colonial-1970/hist_stats_colonial-1970p1-chG.pdf
# Read from page images (pp. 320-323 of the volume); each column re-added to its printed total.
# ---------------------------------------------------------------------------------------------
HSUS_URL = ("https://www2.census.gov/library/publications/1975/compendia/hist_stats_colonial-1970/"
            "hist_stats_colonial-1970p1-chG.pdf")
# Series G 602-622: ALL families of 2+ persons in cities of 2,500+, 1960-61, "all income classes" column
HSUS_1960_ALL = dict(family_size=3.5, income_after_tax=6509, total=5954, food=1451, alcohol=95, tobacco=106,
                     housing=1723, clothing=626, auto=790, other_transport=98, medical=394, personal_care=172,
                     recreation=243, reading=53, education=70, misc=133)
# Series G 623-626: ALL families of 2+ persons in cities of 2,500+, 1950 (only these rows transcribed)
HSUS_1950_ALL = dict(n_sample=10791, family_size=3.3, income_after_tax=4224, total=4119)
# Series G 495-514: city wage- and clerical-worker families of 2+, 1950, "all income classes"
HSUS_1950_WAGE = dict(n_sample=7007, family_size=3.4, total=3925, food=1205, alcohol=70, tobacco=79, housing=415,
                      fuel=163, hh_operation=155, furnishings=278, clothing=453, auto=472, other_transport=69,
                      medical=200, personal_care=91, recreation=177, reading=34, education=17, misc=47)
# Series G 515-533: families of employed wage earners and clerical workers, cities 50,000+, 1934-36
# (this is the BLS "Money Disbursements" survey of 1934-36, NOT the 1935-36 Study of Consumer Purchases)
HSUS_1934_WAGE = dict(n_sample=14469, family_size=3.6, total=1463, food=508, tobacco=29, housing=259, fuel=108,
                      hh_operation=58, furnishings=60, clothing=160, auto=87, other_transport=38, medical=59,
                      personal_care=30, recreation=38, reading=15, education=7, misc=7)

# ---------------------------------------------------------------------------------------------
# 1917-19  BLS Bulletin 357 (1924), Table 2 (p. 5), "All incomes" row, 12,096 white families in 92 centers
# https://fraser.stlouisfed.org/files/docs/publications/bls/bls_0357_1924.pdf
# and the food-consumption scale stated on p. 70 (adult male 15+ = 1.00).
# ---------------------------------------------------------------------------------------------
B357_URL = "https://fraser.stlouisfed.org/files/docs/publications/bls/bls_0357_1924.pdf"
B357_ALL = dict(n_families=12096, persons=4.9, eam=3.32, food=548.51, clothing=237.60, rent=186.55,
                fuel_light=74.28, furniture=73.22, misc=306.11, total=1434.37)
# rent & fuel averages exclude 301 families with combined rent+fuel, so the six items add to 1,426.27, not 1,434.37
B357_FOOD_SCALE = {"adult_male_15plus": 1.00, "adult_female": 0.90, "child_11_14": 0.90, "child_7_10": 0.75,
                   "child_4_6": 0.40, "child_0_3": 0.15}

# ---------------------------------------------------------------------------------------------
# 1960-61 USDA per-capita estimates: Jean L. Pennock, "Cost of Raising a Child", talk at the 47th Annual
# Agricultural Outlook Conference, 18 Feb 1970 (USDA ARS).  https://ageconsearch.umn.edu/record/325537/files/1970-19.pdf
# Table 1C (pp. 16-17 of the talk): urban child, low-cost food plan level, husband-wife families with 1-5
# children, 1961 prices, by single year of age (0..17).  Read from page images (tables are rotated; the OCR
# layer is unusable).  Columns: food total, clothing, housing, medical, education, transportation, all other.
# Each tuple = (ages covered, printed total, components).
# ---------------------------------------------------------------------------------------------
PENNOCK_URL = "https://ageconsearch.umn.edu/record/325537/files/1970-19.pdf"
PENNOCK_1C = {
    "North Central": [
        ([0], 919, (155, 50, 373, 44, 0, 190, 107)), ([1], 955, (190, 50, 373, 44, 0, 190, 107)),
        ([2, 3], 885, (184, 73, 321, 42, 0, 165, 100)), ([4, 5], 929, (228, 73, 321, 42, 0, 165, 100)),
        ([6], 915, (225, 105, 291, 41, 14, 157, 108)),       # printed total 915; components add to 941 (see notes)
        ([7, 8, 9], 985, (268, 105, 291, 41, 14, 157, 108)), ([10, 11], 1028, (311, 105, 291, 41, 14, 157, 108)),
        ([12], 1098, (315, 148, 297, 41, 13, 169, 115)), ([13, 14, 15], 1127, (344, 148, 297, 41, 13, 169, 115)),
        ([16, 17], 1264, (389, 205, 306, 41, 12, 187, 123))],
    "South": [
        ([0], 889, (151, 52, 357, 44, 0, 178, 107)), ([1], 919, (181, 52, 357, 44, 0, 178, 107)),
        ([2, 3], 843, (175, 76, 301, 42, 0, 151, 98)), ([4, 5], 880, (213, 76, 301, 42, 0, 151, 98)),
        ([6], 888, (211, 106, 268, 40, 15, 143, 105)), ([7, 8, 9], 926, (249, 106, 268, 40, 15, 143, 105)),
        ([10, 11], 965, (288, 106, 268, 40, 15, 143, 105)), ([12], 1035, (291, 147, 272, 40, 14, 158, 113)),
        ([13, 14, 15], 1062, (318, 147, 272, 40, 14, 158, 113)), ([16, 17], 1151, (361, 167, 279, 40, 14, 170, 119))],
    "Northeast": [
        ([0], 754, (166, 44, 317, 37, 0, 122, 68)), ([1], 789, (201, 44, 317, 37, 0, 122, 68)),
        ([2, 3], 756, (194, 72, 274, 36, 0, 110, 70)), ([4, 5], 796, (234, 72, 274, 36, 0, 110, 70)),
        ([6], 814, (232, 100, 252, 36, 7, 106, 81)), ([7, 8, 9], 857, (275, 100, 252, 36, 7, 106, 81)),
        ([10, 11], 905, (323, 100, 252, 36, 7, 106, 81)), ([12], 967, (328, 132, 257, 36, 6, 121, 87)),
        ([13, 14, 15], 995, (356, 132, 257, 36, 6, 121, 87)), ([16, 17], 1071, (404, 147, 259, 35, 6, 129, 91))],
    "West": [
        ([0], 932, (160, 48, 367, 54, 0, 191, 113)), ([1], 967, (195, 48, 367, 54, 0, 191, 113)),
        ([2, 3], 906, (189, 72, 319, 51, 0, 167, 107)), ([4, 5], 956, (239, 72, 319, 51, 0, 167, 107)),
        ([6], 990, (238, 106, 299, 51, 11, 165, 120)), ([7, 8, 9], 1033, (281, 106, 299, 51, 11, 165, 120)),
        ([10, 11], 1081, (329, 106, 299, 51, 11, 165, 120)), ([12], 1149, (333, 144, 306, 51, 10, 179, 126)),
        ([13, 14, 15], 1178, (362, 144, 306, 51, 10, 179, 126)), ([16, 17], 1270, (412, 147, 313, 50, 9, 201, 138))],
}
# printed 18-year column totals: (total, food, clothing, housing, medical, education, transportation, other)
PENNOCK_1C_TOTALS = {
    "North Central": (18435, 4945, 2024, 5576, 748, 160, 3032, 1968),
    "South": (17373, 4609, 1966, 5172, 736, 174, 2790, 1926),
    "Northeast": (15936, 5130, 1798, 4788, 648, 78, 2062, 1432),
    "West": (19097, 5193, 1890, 5654, 922, 124, 3158, 2154),
}
# Table 5 (last page): urban; annual average cost all ages, average disposable family income, cost as % of income
PENNOCK_T5_URBAN = {"North Central": (1020, 6560, 16), "South": (970, 5690, 17), "Northeast": (890, 5370, 17),
                    "West": (1060, 6700, 16)}
