"""Plot the median college wage premium (top) and the relative unemployment exit rate, BA+ / HS (bottom).

Reads analysis/output/{college_premium,job_finding}_longrun.csv -> analysis/output/job_finding_longrun.png
"""
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SURF, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
BLUE, AQUA = "#2a78d6", "#1baf7a"
r = pd.read_csv("analysis/output/college_premium_longrun.csv")
s = pd.concat([r[r.source == "nber_morg"], r[(r.source == "census_basic") & (r.year > 2024)]]).set_index("year")
j = pd.read_csv("analysis/output/job_finding_longrun.csv")
j = pd.concat([j[j.source == "nber_morg"], j[(j.source == "census_basic") & (j.year > 2024)]]).set_index("year")
last = int(s.index.max())

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11})
fig, (ax, ax2) = plt.subplots(2, 1, figsize=(10.5, 8.2), dpi=200, facecolor=SURF, sharex=True,
                              gridspec_kw={"height_ratios": [3, 2], "hspace": 0.2})
p = 100 * s.adj
ax.plot(p.index, p, color=BLUE, lw=2, solid_capstyle="round")
ax.plot([last], [p.iloc[-1]], "o", ms=6, color=BLUE, mec=SURF, mew=1.5, zorder=5)
pk = p.idxmax()
ax.annotate(f"{p[1979]:.0f}", (1979, p[1979]), xytext=(0, -15), textcoords="offset points", ha="center", color=INK2, fontsize=10)
ax.annotate(f"peak {pk}: {p[pk]:.0f}", (pk, p[pk]), xytext=(-6, 9), textcoords="offset points", ha="right", color=INK2, fontsize=10)
ax.annotate(f"{p.iloc[-1]:.0f}", (last, p.iloc[-1]), xytext=(9, -4), textcoords="offset points", color=INK, fontsize=10.5)
ax.set_title("College wage premium, log points (median regression)", loc="left", color=INK, fontsize=11.5, pad=8)
ax.set_ylim(30, 70); ax.set_yticks(range(30, 71, 10))

ax2.axhline(1, color=INK2, lw=1)
ax2.errorbar(j.index, j.ratio_ba_hs, yerr=j.se_ratio, fmt="o", ms=4, color=AQUA, ecolor=AQUA, elinewidth=1, alpha=0.55, zorder=3)
for seg in (j.loc[:1988], j.loc[1994:]):                  # five-year centred average, never across the 1989-93 gap
    ma = seg.ratio_ba_hs.rolling(5, center=True, min_periods=3).mean()
    ax2.plot(ma.index, ma, color=AQUA, lw=2.2, solid_capstyle="round", zorder=4)
ax2.annotate(f"{j.ratio_ba_hs.iloc[-1]:.2f}", (last, j.ratio_ba_hs.iloc[-1]), xytext=(9, -4), textcoords="offset points", color=INK, fontsize=10.5)
ax2.text(1991, 1.0, "no duration\ndata 1989–93", ha="center", va="center", color=INK2, fontsize=9, backgroundcolor=SURF)
ax2.text(1979.2, 1.125, "graduates leave unemployment faster", color=INK2, fontsize=9, va="top")
ax2.text(1979.2, 0.775, "graduates leave unemployment more slowly", color=INK2, fontsize=9, va="bottom")
ax2.set_title("Relative exit rate from unemployment: college rate divided by high-school rate", loc="left", color=INK, fontsize=11.5, pad=8)
ax2.set_ylim(0.75, 1.15); ax2.set_yticks([0.8, 0.9, 1.0, 1.1])
for a in (ax, ax2):
    a.set_facecolor(SURF); a.yaxis.grid(True, color=GRID, lw=1); a.set_axisbelow(True)
    for sp in ("top", "right", "left"): a.spines[sp].set_visible(False)
    a.spines["bottom"].set_color(GRID); a.tick_params(colors=INK2, length=0)
ax.set_xlim(1978, last + 3.5); ax.set_xticks(range(1980, last + 1, 5))
fig.suptitle("Graduates leave unemployment no faster than high-school workers", x=0.065, y=0.98, ha="left", fontsize=15, color=INK, fontweight="bold")
fig.text(0.065, 0.012, "Source: CPS outgoing rotation groups (NBER extracts 1979–2024, Census basic monthly files 2025–%d, first %d months). \nAges 18–64; bachelor’s or more vs. exactly high school. "
         "Exit rate = share of the unemployed who have been unemployed under 5 weeks \n(monthly, steady-state approximation); exits include leaving the labour force. "
         "Points are single years with ±1 standard error (binomial, ignores survey design); line is a\nfive-year centred average. Duration recording changed in 1994." % (last, int(s.months.iloc[-1])),
         color=INK2, fontsize=8.3, va="bottom")
fig.subplots_adjust(left=0.065, right=0.985, top=0.9, bottom=0.14)
fig.savefig("analysis/output/job_finding_longrun.png", facecolor=SURF)
