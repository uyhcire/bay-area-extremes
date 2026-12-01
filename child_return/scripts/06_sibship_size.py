#!/usr/bin/env python3
"""Sibship size from the child's point of view (Task 5 add-on).

Children of each cohort are observed in the census taken when they were about 8-12:
1920 cohort -> 1930 census, 1930 -> 1940, 1940 -> 1950, 1950 -> 1960, 1960 -> 1970.
Sibship size = 1 + NSIBS (own siblings living in the same household), weighted by children.
"""
import duckdb, numpy as np, pandas as pd
P = "data/raw/child_return/ipums_usa_sibs/usa_sibs.parquet"
d = duckdb.connect().sql(f"select YEAR, AGE, BPL, NSIBS, MOMLOC, POPLOC, GQ, PERWT w from '{P}'").df()
d["b"] = d.YEAR - d.AGE                       # census day is 1 April; age-based birth year, +/- 1
d["cohort"] = d.YEAR - 10
d = d[(np.abs(d.b - d.cohort) <= 2) & (d.BPL < 100)]
rows = []
for c, g in d.groupby("cohort"):
    y = int(c) + 10
    wp = g[(g.MOMLOC > 0) | (g.POPLOC > 0)]
    size = (1 + wp.NSIBS).clip(upper=9).astype(int)
    tot = wp.w.sum()
    for k in range(1, 10):
        m = size == k
        rows.append(dict(cohort=int(c), census_year=y, child_ages=f"{int(g.AGE.min())}-{int(g.AGE.max())}",
                         sibship_size="9+" if k == 9 else str(k), share_of_children=round(wp.w[m].sum() / tot, 4),
                         n_unweighted=int(m.sum()),
                         mean_sibship_size=round(np.average(1 + wp.NSIBS, weights=wp.w), 3),
                         share_children_not_with_a_parent=round(1 - tot / g.w.sum(), 4),
                         n_unweighted_children=len(g),
                         source=f"IPUMS USA {y} 1% sample; native-born children living with >=1 parent; 1+NSIBS, PERWT",
                         flag=("n_lt_100;" if m.sum() < 100 else "") + "co-resident siblings only: older siblings who left "
                              "home and siblings not yet born are missed (understates completed sibship)"))
o = pd.DataFrame(rows); o.to_csv("child_return/outputs/sibship_size_by_cohort.csv", index=False)
print(o.pivot(index="sibship_size", columns="cohort", values="share_of_children").to_string())
print(o.groupby("cohort")[["mean_sibship_size", "share_children_not_with_a_parent", "n_unweighted_children"]].first())
