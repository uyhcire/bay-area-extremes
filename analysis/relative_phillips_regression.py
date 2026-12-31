"""Relative wage Phillips curve: yearly change in the college premium on the log HS/BA unemployment ratio.

Reads analysis/output/{college_premium,unemployment_gap}_longrun.csv and unemployment_gap_may_1969_1987.csv
(all committed), so it runs without the raw microdata. Writes analysis/output/relative_phillips_regression.csv.

  d_premium_t (log points x100) = a + b * ln(u_hs_t / u_ba_t) + e_t
  neutral ratio = exp(-a / b): the ratio at which the premium neither rises nor falls.
"""
import numpy as np, pandas as pd

r = pd.read_csv("analysis/output/college_premium_longrun.csv")
s = pd.concat([r[(r.source == "nber_may") & (r.year < 1979)], r[r.source == "nber_morg"],
               r[(r.source == "census_basic") & (r.year > 2024)]]).set_index("year")
u = pd.read_csv("analysis/output/unemployment_gap_longrun.csv")
m = pd.read_csv("analysis/output/unemployment_gap_may_1969_1987.csv")
u = pd.concat([m[m.year < 1979], u[(u.source == "nber_morg") & (u.year < 2025)],
               u[(u.source == "census_basic") & (u.year > 2024)]]).set_index("year")

d = pd.DataFrame({"premium": s.adj, "ratio": u.u_hs / u.u_ba}).dropna()
d["d_premium"] = 100 * d.premium.diff()
d["ln_ratio"] = np.log(d.ratio)
d = d[d.index.to_series().diff() == 1].dropna()      # consecutive years only


def ols(y, x):
    X = np.column_stack([np.ones(len(x)), x])
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    e = y - X @ b
    xtxi = np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(xtxi) * (e @ e) / (len(y) - 2))
    hc = np.sqrt(np.diag(xtxi @ (X.T * e**2) @ X @ xtxi))          # heteroskedasticity-robust
    return b, se, hc, 1 - (e @ e) / ((y - y.mean()) @ (y - y.mean()))


rows = []
for label, sub in (("all years", d), ("1980 on (annual files only)", d[d.index >= 1980])):
    b, se, hc, r2 = ols(sub.d_premium.values, sub.ln_ratio.values)
    rows.append(dict(sample=label, first=int(sub.index.min()), last=int(sub.index.max()), n=len(sub),
                     intercept=b[0], slope=b[1], se_slope=se[1], se_slope_robust=hc[1], r2=r2,
                     neutral_ratio=np.exp(-b[0] / b[1])))
out = pd.DataFrame(rows)
out.to_csv("analysis/output/relative_phillips_regression.csv", index=False)
print(out.round(3).to_string(index=False))
last = d.iloc[-1]
print(f"\n{int(d.index[-1])}: ratio {last.ratio:.2f}, fitted change "
      f"{out.intercept[0] + out.slope[0] * last.ln_ratio:+.2f} log points, actual {last.d_premium:+.2f}")
