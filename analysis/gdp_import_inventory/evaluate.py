#!/usr/bin/env python3
"""Walk-forward test: can first-print imports/inventories correct first-print GDP?

Truth = real GDP growth as of the first annual revision (see build_panel.py).
Every candidate produces a corrected first print  y_first + predicted_revision,
using only first-print component contributions. Models are refit each quarter
on the quarters whose truth had ALREADY been published by then (real-time
labels), so nothing from the future leaks in.

Candidates
  official    the published first print (predicted revision = 0)
  bias        add the average past revision
  literal     "imports become inventory" taken literally: cancel the whole
              import + inventory contribution (lambda = 1), net of past means
  mismatch    revision = a - lambda * (imports + inventories); lambda learned
  imp_inv     revision = a + b*imports + c*inventories
  all_ridge   ridge on all seven first-print component contributions

Usage: python3 analysis/gdp_import_inventory/evaluate.py   (numpy + pandas only)
"""
import math
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).parent
COMP = ["cons", "bfi", "resid", "inv", "exp", "imp", "gov"]
MIN_TRAIN = 40
ALPHAS = [0.1, 1, 3, 10, 30, 100, 300]


def ols(X, y):
    Xc = np.column_stack([np.ones(len(X)), X])
    return np.linalg.lstsq(Xc, y, rcond=None)[0]


def ridge_loo(X, y):
    """Ridge on standardized X with the penalty chosen by leave-one-out error."""
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z, ym = (X - mu) / sd, y.mean()
    best = None
    for a in ALPHAS:
        A = np.linalg.inv(Z.T @ Z + a * np.eye(Z.shape[1]))
        H = Z @ A @ Z.T + 1.0 / len(y)
        res = (y - ym - Z @ A @ Z.T @ (y - ym)) / (1 - np.diag(H))
        score = (res ** 2).mean()
        if best is None or score < best[0]:
            best = (score, A @ Z.T @ (y - ym))
    return lambda x: ym + ((x - mu) / sd) @ best[1]


def newey_west_var(u, lags=4):
    u = u - u.mean()
    n = len(u)
    v = (u @ u) / n
    for k in range(1, lags + 1):
        v += 2 * (1 - k / (lags + 1)) * (u[k:] @ u[:-k]) / n
    return v / n


def p_two_sided(z):
    return math.erfc(abs(z) / math.sqrt(2))


def hac_ols(X, y, lags=4):
    """OLS with Newey-West standard errors. Returns (beta, se)."""
    Xc = np.column_stack([np.ones(len(X)), X])
    b = np.linalg.lstsq(Xc, y, rcond=None)[0]
    e = y - Xc @ b
    g = Xc * e[:, None]
    S = g.T @ g
    for k in range(1, lags + 1):
        G = g[k:].T @ g[:-k]
        S += (1 - k / (lags + 1)) * (G + G.T)
    B = np.linalg.inv(Xc.T @ Xc)
    return b, np.sqrt(np.diag(B @ S @ B))


def walk_forward(p):
    per = lambda s: pd.PeriodIndex(s, freq="Q")
    v_first, v_target = per(p.v_first), per(p.v_target)
    rev = (p.gdp_final - p.gdp_first).to_numpy()
    F = p[[c + "_first" for c in COMP]].to_numpy()
    imp, inv = p.imp_first.to_numpy(), p.inv_first.to_numpy()
    rows = []
    for i in range(len(p)):
        tr = np.where(v_target <= v_first[i])[0]  # truth already published
        if len(tr) < MIN_TRAIN:
            continue
        g = imp + inv
        r = {"quarter": p.quarter[i], "truth": p.gdp_final[i], "official": 0.0,
             "bias": rev[tr].mean(),
             "literal": rev[tr].mean() - (g[i] - g[tr].mean())}
        b = ols(g[tr, None], rev[tr])
        r["mismatch"], r["lambda"] = b[0] + b[1] * g[i], -b[1]
        b = ols(np.column_stack([imp[tr], inv[tr]]), rev[tr])
        r["imp_inv"] = b[0] + b[1] * imp[i] + b[2] * inv[i]
        r["all_ridge"] = ridge_loo(F[tr], rev[tr])(F[i])
        r["n_train"] = len(tr)
        rows.append(r)
    out = pd.DataFrame(rows)
    models = ["official", "bias", "literal", "mismatch", "imp_inv", "all_ridge"]
    first = p.set_index("quarter").gdp_first.reindex(out.quarter).to_numpy()
    for m in models:
        out[m] = first + out[m]  # corrected first print
    return out, models


def score(out, models, mask, label):
    d = out[mask]
    lines = []
    e0 = (d.official - d.truth).to_numpy()
    for m in models:
        e = (d[m] - d.truth).to_numpy()
        diff = e ** 2 - e0 ** 2
        if m == "official":
            z, pv = float("nan"), float("nan")
        else:
            z = diff.mean() / math.sqrt(newey_west_var(diff))
            pv = p_two_sided(z)
        lines.append({"sample": label, "n": len(d), "model": m,
                      "rmse": math.sqrt((e ** 2).mean()), "mae": np.abs(e).mean(),
                      "rmse_vs_official_pct": 100 * (math.sqrt((e ** 2).mean()) / math.sqrt((e0 ** 2).mean()) - 1),
                      "share_quarters_closer": float((np.abs(e) < np.abs(e0)).mean()) if m != "official" else float("nan"),
                      "dm_p": pv})
    return lines


def main():
    p = pd.read_csv(HERE / "panel.csv")
    out, models = walk_forward(p)
    meta = p.set_index("quarter").reindex(out.quarter)
    year = out.quarter.str[:4].astype(int).to_numpy()
    covid = out.quarter.isin(["2020Q1", "2020Q2", "2020Q3", "2020Q4"]).to_numpy()
    imp_abs = (meta.imp_first - meta.imp_first.mean()).abs().to_numpy()
    shock = imp_abs >= np.quantile(imp_abs[~covid], 0.90)
    samples = [
        ("all", np.ones(len(out), bool)),
        ("excl. 2020", ~covid),
        ("1996+ excl. 2020", (year >= 1996) & ~covid),
        ("big import swings, excl. 2020", shock & ~covid),
        ("no benchmark in target, excl. 2020", ~meta.benchmark_between.to_numpy() & ~covid),
    ]
    res = pd.DataFrame([l for lab, m in samples for l in score(out, models, m, lab)])
    pd.set_option("display.width", 200)
    print(f"Walk-forward evaluation: {out.quarter.iloc[0]}..{out.quarter.iloc[-1]}\n")
    print(res.round(3).to_string(index=False))

    print("\nIn-sample mechanism checks (excl. 2020; Newey-West s.e.; pp of annualized growth)")
    q = p[~p.quarter.str.startswith("2020")]
    X = q[["imp_first", "inv_first"]].to_numpy()
    for name, y in [("GDP revision", q.gdp_final - q.gdp_first),
                    ("inventory revision", q.inv_final - q.inv_first),
                    ("import revision", q.imp_final - q.imp_first),
                    ("final-sales revision", (q.gdp_final - q.inv_final - q.imp_final)
                     - (q.gdp_first - q.inv_first - q.imp_first))]:
        b, se = hac_ols(X, y.to_numpy())
        print(f"  {name:22s} = {b[0]:+.2f} {b[1]:+.3f}*imports (t={b[1]/se[1]:+.1f}) "
              f"{b[2]:+.3f}*inventories (t={b[2]/se[2]:+.1f})   sd(y)={y.std():.2f}")
    print(f"  corr(first-print imports, first-print inventories) = "
          f"{np.corrcoef(q.imp_first, q.inv_first)[0, 1]:+.2f}")

    lam = out.set_index("quarter")["lambda"]
    print("\nLearned lambda (share of import+inventory contribution to cancel) over time:")
    print("  " + "  ".join(f"{k}: {lam[k]:+.2f}" for k in lam.index[::24]) + f"  {lam.index[-1]}: {lam.iloc[-1]:+.2f}")

    show = out[out.quarter.isin(["2022Q1", "2025Q1", "2025Q2", "2025Q3", "2025Q4"])]
    print("\nRecent import-swing quarters (annualized growth, %):")
    print(show[["quarter", "truth"] + models].round(2).to_string(index=False))

    out.round(4).to_csv(HERE / "walk_forward_predictions.csv", index=False)
    res.round(4).to_csv(HERE / "results.csv", index=False)


if __name__ == "__main__":
    main()
