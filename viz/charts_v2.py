"""Charts and covers for the three fertility posts, redrawn in the new site design.

rural-fertility-gap, what-broke-rural-america-1980s and us-fertility-rate-by-county
(December 28, 2026). Follows ~/.claude/d4tp-process/CHARTS.md, "Rebuilding an older chart":
only the look changes. Nothing is recomputed. The numbers come from the saved files the old
pictures were made from:

- docs/fertility.html, the data built into the published page (41 years, 1982 to 2024
  without 2000 and 2010): post 2's charts, post 1's cover and the county map.
- viz/fertility.html at commit 2dddbdc, read with `git show`: post 1's two charts. The live
  pictures were made from that build, which still had estimates for 2000 and 2010. Those
  points are marked "estimated" in the CSV. All other years match the current data exactly.
- data/processed/_allocation_backtest.json: the table on the map page.

Each chart writes a PNG, a CSV (date, value, series) and a .meta.json to
posts/images/v2/<slug>/. Needs matplotlib, which this project's .venv does not have:

    ../SNAP_Locations/.venv/bin/python viz/charts_v2.py [slug ...]
"""
import csv
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import PathCollection
from matplotlib.colors import LinearSegmentedColormap, to_hex
from matplotlib.path import Path as MPath

sys.path.insert(0, os.path.expanduser("~/.claude/d4tp-process"))
import d4tp_chart_style as d4  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FIRST_BUILD = "2dddbdc:viz/fertility.html"
METHOD = "https://github.com/Data4ThePeople/BirthRate"
BIRTHS = "NCHS natality files; Census Bureau Population Estimates; NCI SEER"
BOLD = {"fontweight": "semibold"}
d4.use()

# One color per group, the same in every chart of the series (slots in d4.SERIES).
METRO, NONMETRO, MINING, OTHER, FARMING = 0, 1, 2, 3, 4


def payload(html):
    return json.loads(re.search(r'id="payload"[^>]*>(.*?)</script>', html, re.S)[1])


D = payload((ROOT / "docs" / "fertility.html").read_text())
YEARS = D["years"]


def first_build():
    return payload(subprocess.run(["git", "-C", str(ROOT), "show", FIRST_BUILD], check=True,
                                  capture_output=True, text=True).stdout)


def must(name, got, want):
    if got != want:
        raise SystemExit(f"{name}: read {got}, published {want}")


class Post:
    def __init__(self, slug):
        self.slug = slug
        self.dir = ROOT / "posts" / "images" / "v2" / slug
        self.dir.mkdir(parents=True, exist_ok=True)

    def out(self, fig, stem, rows, *, source=BIRTHS, through="2024", **meta):
        d4.save(fig, self.dir / f"{stem}.png")
        plt.close(fig)
        with open(self.dir / f"{stem}.csv", "w", newline="") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["date", "value", "series"])
            w.writerows(rows)
        d4.write_meta(self.dir / stem, source=source, data_through=through, method_link=METHOD, **meta)

    def cover(self, kicker, headline, sub, box, draw):
        """1680x1080: words on the left, the chart in box = (left, bottom, width, height) px."""
        fig = plt.figure(figsize=(1680 / 200, 1080 / 200), dpi=200)
        ax = fig.add_axes([box[0] / 1680, box[1] / 1080, box[2] / 1680, box[3] / 1080])
        draw(fig, ax)

        def t(y, s, size, font, c, w):
            fig.text(140 / 1680, 1 - y / 1080, s, fontsize=size * 0.36, family=font, color=c, fontweight=w, va="top")
        y = 300
        fig.add_artist(plt.Rectangle((140 / 1680, 1 - (y + 8) / 1080), 64 / 1680, 8 / 1080, color=d4.ACCENT,
                                     transform=fig.transFigure))
        t(y + 40, kicker, 30, "Inter", d4.ACCENT, "semibold")
        y += 102
        for s in headline:
            t(y, s, 64, "Schibsted Grotesk", d4.TEXT, "bold")
            y += 76
        y += 26
        for s in sub:
            t(y, s, 36, "Inter", d4.TEXT_MUTED, "normal")
            y += 48
        t(942, "Data 4 The People", 28, "Inter", d4.TEXT, "semibold")
        d4.save(fig, self.dir / f"{self.slug}-hero-1680x1080.png")
        plt.close(fig)


def lines(ax, years, series, ticks, *, fmt=str, even=True, lw=3.2, size=d4.TICK_PT, nudge=None, top=None, names=True):
    """series = [(name, slot, values)], labeled at the line ends.

    The old charts put one step between each pair of years in the data, so 1999 to 2001 and
    2009 to 2011 are one step each (even=True). With 2000 and 2010 in the data, as in post 1,
    that is the calendar. Same x labels and same y range as the old charts.
    """
    xs = list(range(len(years)))
    vals = [v for _, _, s in series for v in s]
    pad = (max(vals) - min(vals)) * 0.12
    for name, slot, v in series:
        dash = {"ls": (0, (3, 1.6)), "dash_capstyle": "butt"} if slot == METRO and len(series) > 2 else {}
        ax.plot(xs, v, color=d4.SERIES[slot], lw=lw, zorder=3, **dash)
        ax.plot(xs[-1], v[-1], "o", color=d4.SERIES[slot], ms=lw * 2.6, zorder=5, clip_on=False)
        if names:
            ax.annotate(name, (xs[-1], v[-1]), xytext=(12, (nudge or {}).get(name, 0)), textcoords="offset points",
                        ha="left", va="center", linespacing=1.1, fontsize=size, color=d4.SERIES_TEXT[slot],
                        annotation_clip=False, **BOLD)
    ax.set_yticks(ticks, [fmt(t) for t in ticks])
    ax.set_ylim(min(min(vals) - pad, ticks[0]), max(max(vals) + pad, top or 0))
    ax.set_xlim(xs[0], xs[-1])
    ax.tick_params(axis="x", pad=16)
    n = len(years) - 1
    stops = [0, int(n / 4 + 0.5), int(n / 2 + 0.5), int(3 * n / 4 + 0.5), n]   # as in the old page
    ax.set_xticks(stops, [years[i] for i in stops])


def legend(fig, ax, names, size=12.5, gap=0.035):
    """A cover's series names, in their own colors, in a row above the plot."""
    x = 0
    for name, slot in names:
        t = ax.text(x, 1.04, name, transform=ax.transAxes, fontsize=size, color=d4.SERIES_TEXT[slot], **BOLD)
        x += t.get_window_extent(fig.canvas.get_renderer()).width / ax.bbox.width + gap


def cross(ax, years, a, b):
    """The old charts' dashed line at the first year after the two lines cross."""
    i = next(i for i in range(1, len(years)) if (a[i - 1] > b[i - 1]) != (a[i] > b[i]))
    ax.axvline(i, color=d4.TEXT_MUTED, lw=1, ls=(0, (4, 4)), zorder=1)
    ax.annotate(f"cross {years[i]}", (i, 1), xycoords=("data", "axes fraction"), xytext=(8, -4),
                textcoords="offset points", va="top", fontsize=d4.NOTE_PT, color=d4.TEXT_MUTED)
    return years[i]


def series_rows(years, series, est=()):
    return [(y, x, name.replace("\n", " ") + (", estimated" if y in est else ""))
            for name, _, v in series for y, x in zip(years, v)]


def rural_fertility_gap():
    p, old = Post("rural-fertility-gap"), first_build()
    yrs, est = old["years"], (2000, 2010)
    must("years in the first build", len(yrs), 43)
    for g in ("Metro", "Nonmetro"):
        for k in ("gfr", "cfr"):
            must(f"{g} {k}", [v for y, v in zip(yrs, old["metro"][g][k]) if y not in est], D["metro"][g][k])

    def pair(data, k):
        return [("Metro", METRO, data["metro"]["Metro"][k]), ("Nonmetro", NONMETRO, data["metro"]["Nonmetro"][k])]
    s = pair(old, "gfr")
    fig, ax = d4.figure()
    lines(ax, yrs, s, [50, 55, 60, 65, 70])
    must("cross", cross(ax, yrs, s[0][2], s[1][2]), 1987)
    p.out(fig, "01-metro-vs-nonmetro-rate", series_rows(yrs, s, est), cadence="yearly",
          title="Metro and nonmetro fertility rates, 1982 to 2024",
          caption="Births per 1,000 women aged 15–44, metro versus non-metro counties. Counties are held on a fixed 2013 "
                  "classification, so a county does not change groups when a city grows into it.",
          source=BIRTHS + "; USDA Rural-Urban Continuum Codes",
          alt="Line chart of births per 1,000 women aged 15 to 44, 1982 to 2024. The nonmetro line, in orange, falls from "
              "74.2 in 1982 to 61.4 in 1996, climbs back to 71.2 in 2009, then falls to 59.3 in 2024. The metro line, in "
              "blue, starts at 66.0, moves above nonmetro in 1987, drops back below it in the 2000s, and ends at 52.7. A "
              "dashed line marks 1987, when the lines first cross.")
    s = pair(old, "cfr")
    fig, ax = d4.figure()
    lines(ax, yrs, s, [0.95, 1.00, 1.05, 1.10, 1.15], fmt=lambda v: f"{v:.2f}")
    ax.axhline(1, color=d4.TEXT_MUTED, lw=1, ls=(0, (4, 4)), zorder=1)
    must("cross, adjusted", cross(ax, yrs, s[0][2], s[1][2]), 1989)
    p.out(fig, "01-age-standardized", series_rows(yrs, s, est), cadence="yearly",
          title="Metro and nonmetro births, adjusted for age",
          caption="Births actually recorded, divided by the births expected from each group's own age mix. 1.00 is the "
                  "national average for that year.",
          source=BIRTHS + "; USDA Rural-Urban Continuum Codes",
          alt="Line chart of births recorded divided by births expected from each group's ages, 1982 to 2024, where 1.00 is "
              "the national average. Nonmetro, in orange, falls from 1.12 in 1982 to 0.98 in 1994, then climbs to 1.14 in "
              "2024. Metro, in blue, stays close to 1.00 and ends at 0.98. The lines cross twice. A dashed line marks the "
              "first crossing, 1989.")

    def cover(fig, ax):
        lines(ax, YEARS, pair(D, "gfr"), [50, 55, 60, 65, 70], lw=2.6, names=False)
        ax.tick_params(labelsize=11, pad=7)
        legend(fig, ax, [("Metro", METRO), ("Nonmetro", NONMETRO)])
    p.cover("DATA STORY", ["Fertility in", "metro and", "rural America"], ["Births per 1,000 women,", "1982 to 2024"],
            (810, 235, 720, 580), cover)


def what_broke():
    p, T = Post("what-broke-rural-america-1980s"), D["countyTypes"]
    nm = D["metro"]["Nonmetro"]["gfr"]
    must("down 17%", round(100 * (nm[YEARS.index(1996)] / nm[0] - 1)), -17)
    typology = BIRTHS + "; USDA Economic Research Service county typology"
    fig, ax = d4.figure()
    lines(ax, YEARS, [("Nonmetro", NONMETRO, nm)], [60, 65, 70, 75], names=False, top=77.2)
    end = YEARS.index(1996)
    ax.axvspan(0, end, color=d4.TEXT, alpha=0.07, lw=0, zorder=0)
    ax.annotate("1982–96: down 17%", (end / 2, 76.1), ha="center", va="center", fontsize=d4.LABEL_PT, color=d4.TEXT, **BOLD)
    p.out(fig, "02-rural-collapse", series_rows(YEARS, [("Nonmetro", 1, nm)]), cadence="yearly",
          title="The fertility rate in nonmetro counties, 1982 to 2024",
          caption="Births per 1,000 women aged 15–44 in non-metro counties. The shaded years are the ones this post is about.",
          source=BIRTHS + "; USDA Rural-Urban Continuum Codes",
          alt="Line chart of births per 1,000 women aged 15 to 44 in nonmetro counties, 1982 to 2024. The rate falls 17% in "
              "the shaded span, from 74.2 in 1982 to 61.4 in 1996. It recovers to 71.2 in 2009, then falls again to 59.3 "
              "in 2024.")

    parts = ["Mining", "Farming", "Persistent poverty", "Government", "Manufacturing", "Retirement destination"]
    color = {"All non-metro": d4.SERIES[NONMETRO], "Mining": d4.SERIES[MINING], "Farming": d4.SERIES[FARMING],
             "Metro": d4.SERIES[METRO]}
    order = ["All non-metro", *parts, "Metro"]
    ys = [0, *[1.5 + i for i in range(6)], 8]
    v = [T[k]["change8287"] for k in order]
    fig, ax = d4.figure(1600, 1050)
    ax.barh(ys, v, height=0.6, color=[color.get(k, d4.CONTEXT) for k in order])
    for k, y, x in zip(order, ys, v):
        ax.annotate(f"−{abs(x):.1f}%", (x, y), xytext=(-8, 0), textcoords="offset points", ha="right", va="center",
                    fontsize=d4.TICK_PT, **BOLD)
        ax.annotate(k, (0, y), xytext=(10, 0), textcoords="offset points", ha="left", va="center", fontsize=d4.TICK_PT,
                    fontweight="normal" if k in parts else "bold", annotation_clip=False)
    ax.plot([12.3, 12.7, 12.7, 12.3], [1.2, 1.2, 6.8, 6.8], color=d4.TEXT_MUTED, lw=1)
    ax.text(12.7, 0.95, "by type", ha="right", va="bottom", fontsize=d4.NOTE_PT, color=d4.TEXT_MUTED)
    ax.text(-21.9, 8.75, "← larger fall", ha="left", va="center", fontsize=d4.NOTE_PT, color=d4.TEXT_MUTED)
    ax.plot([0, 0], [-0.5, 8.5], color=d4.TEXT_MUTED, lw=1)
    ax.set_xlim(-26, 13)
    ax.set_ylim(9.1, -0.6)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.grid(False)
    ax.spines["bottom"].set_visible(False)
    p.out(fig, "02-fall-by-county-type", [("1982 to 1987", x, k) for k, x in zip(order, v)], source=typology, through="1987",
          title="Fall in the fertility rate by type of county, 1982–87",
          caption="Fall in the fertility rate, 1982–87. The top bar is every non-metro county; the bracketed bars break that "
                  "group out by what its economies ran on in 1975–79. Metro counties sit apart as the comparison.",
          alt="Bar chart of the fall in the fertility rate, 1982 to 1987. All nonmetro counties fell 11.6%. By type: mining "
              "21.9%, farming 14.8%, persistent poverty 12.3%, government 9.1%, manufacturing 8.6% and retirement "
              "destinations 8.3%. Metro counties, shown apart for comparison, fell 0.2%.")

    s = [("Mining", MINING, T["Mining"]["gfr"]), ("Farming", FARMING, T["Farming"]["gfr"]),
         ("All other\nnon-metro", OTHER, T["All other non-metro"]["gfr"]), ("Metro", METRO, T["Metro"]["gfr"])]
    fig, ax = d4.figure()
    lines(ax, YEARS, s, [55, 65, 75, 85], nudge={"All other\nnon-metro": 20, "Mining": -10})
    p.out(fig, "02-sector-trajectories", series_rows(YEARS, s), cadence="yearly", source=typology,
          title="Fertility rates in mining, farming and other counties",
          caption="Births per 1,000 women aged 15–44, 1982 to 2024. \"All other non-metro\" is every non-metro county with "
                  "neither a mining nor a farming flag — 1,208 counties, against 140 mining and 604 farming. Metro counties "
                  "are shown for comparison.",
          alt="Line chart of births per 1,000 women aged 15 to 44, 1982 to 2024, for four county groups. Mining (black) and "
              "farming (green) start together near 83 and fall together in the 1980s. By 2024 mining is at 57.9, about the "
              "same as all other nonmetro counties (light blue) at 58.3, while farming is higher at 67.3. Metro (dashed "
              "blue) starts at 66.0 and ends lowest, at 52.7.")

    R = D["rucc"]
    fig, ax = d4.figure(1600, 1350)
    y = np.arange(len(R))
    rows = []
    for k, (key, name) in enumerate((("change_era1", "1982–1994"), ("change_era2", "1994–2024"))):
        x = [r[key] for r in R]
        yy = y + (-0.19 if k == 0 else 0.19)
        ax.barh(yy, x, height=0.36, color=d4.SERIES[k], zorder=3)
        for a, b in zip(x, yy):
            ax.annotate(f"{'+' if a > 0 else '−'}{abs(a):.1f}", (a, b), xytext=(6 if a > 0 else -6, 0),
                        textcoords="offset points", ha="left" if a > 0 else "right", va="center_baseline",
                        fontsize=d4.NOTE_PT, bbox={"fc": d4.BG, "ec": "none", "pad": 1}, zorder=2.5)   # hides the gridline, stays behind the bars
        ax.annotate(name, (0, 1), xycoords="axes fraction", xytext=(0 if k == 0 else 120, 44), textcoords="offset points",
                    fontsize=d4.LABEL_PT, color=d4.SERIES_TEXT[k], annotation_clip=False, **BOLD)
        rows += [(name.replace("–", " to "), a, r["cls"]) for a, r in zip(x, R)]
    ax.set_yticks(y, [r["cls"] for r in R])
    ax.tick_params(axis="y", labelcolor=d4.TEXT)
    ax.xaxis.tick_top()
    ax.set_xticks([-20, -10, 0, 10], ["−20%", "−10%", "0%", "10%"])
    ax.set_xlim(-27.5, 10.5)
    ax.set_ylim(len(R) - 0.45, -0.55)
    ax.grid(False)
    ax.grid(True, axis="x")
    ax.axvline(0, color=d4.TEXT_MUTED, lw=1, zorder=4)
    ax.spines["bottom"].set_visible(False)
    p.out(fig, "02-gradient-by-era", rows, source=BIRTHS + "; USDA Rural-Urban Continuum Codes",
          title="Change in the fertility rate, big city to remote rural",
          caption="Change in the fertility rate across the nine rural–urban classes, 1982–1994 against 1994–2024. Read down "
                  "the rows: the first era's bars grow as the counties get more rural, the second era's shrink.",
          alt="Paired bar chart of the change in the fertility rate for nine county classes, from large metro to remote "
              "rural. From 1982 to 1994 (blue), large metro rose 4.4%, small metro fell 8.8%, remote small towns fell 19.5% "
              "and remote rural counties fell 22.3%. From 1994 to 2024 (orange), large metro fell 23.2%, small metro 13.2% "
              "and remote small towns 3.0%, while remote rural counties rose 4.0%.")

    def cover(fig, ax):
        lines(ax, YEARS, s, [55, 65, 75, 85], lw=2.4, names=False)
        ax.tick_params(labelsize=11, pad=7)
        legend(fig, ax, [("Mining", MINING), ("Farming", FARMING), ("Other non-metro", OTHER), ("Metro", METRO)])
    p.cover("DATA STORY", ["Rural America’s", "fertility", "collapse"], ["Births per 1,000 women,", "1982 to 2024"],
            (810, 235, 720, 580), cover)


BREAKS = [-25, -15, -5, 5, 15, 25]      # the map's own seven bins
RAMP = LinearSegmentedColormap.from_list("d4", [d4.SERIES[6], "#e9ebee", d4.SERIES[0]])  # CHARTS.md, middle value
BINS = [to_hex(RAMP(i / 6)) for i in range(7)]


def svg_path(d):
    """'M x,y L x,y ... Z M ...' as a matplotlib path, y pointing down."""
    pts, codes = [], []
    for ring in re.findall(r"M([^M]+)", d):
        r = [tuple(map(float, q.split(","))) for q in ring.replace("Z", "").split("L") if q.strip()]
        pts += r + [r[0]]
        codes += [MPath.MOVETO] + [MPath.LINETO] * (len(r) - 1) + [MPath.CLOSEPOLY]
    return MPath(pts, codes)


def us_fertility_rate_by_county():
    p = Post("us-fertility-rate-by-county")
    b = json.loads((ROOT / "data" / "processed" / "_allocation_backtest.json").read_text())
    must("small counties", (b["counties"], sum(r["n"] for r in b["bands"])), (2685, 2685))
    head, xs, height = ["Births in\nthe county", "Counties", "Median\nabsolute error"], [0.03, 0.55, 0.97], 800
    fig = plt.figure(figsize=(8, height / d4.DPI), dpi=d4.DPI)
    y0, step = 145, (height - 145 - 40) / len(b["bands"])
    for i, h in enumerate(head):
        fig.text(xs[i], 1 - (y0 - 14) / height, h, fontsize=d4.LABEL_PT, color=d4.TEXT_MUTED, va="bottom",
                 ha="right" if i else "left", linespacing=1.15)
    fig.add_artist(plt.Line2D([xs[0], xs[-1]], [1 - y0 / height] * 2, color=d4.TEXT, lw=1.2))
    for j, r in enumerate(b["bands"]):
        for i, cell in enumerate((r["band"].replace("-", "–"), f"{r['n']:,}", f"{r['median_abs']:.1f}%")):
            fig.text(xs[i], 1 - (y0 + step * (j + 0.5)) / height, cell, fontsize=18, va="center",
                     ha="right" if i else "left", fontweight="normal" if i == 1 else "semibold")
        fig.add_artist(plt.Line2D([xs[0], xs[-1]], [1 - (y0 + step * (j + 1)) / height] * 2, color=d4.GRID, lw=0.8))
    p.out(fig, "map-allocation-error", [("1986", r[k], f"{r['band']} births: {n}") for r in b["bands"]
                                        for k, n in (("n", "counties"), ("median_abs", "median absolute error, percent"))],
          through="1986", title="How far the estimates miss, by size of county",
          source="NCHS natality files", caption="Reconstructing 1986 - a year in which every county is named - by the method "
          "used for 1989 and 1990, over 2,685 small counties. The error scales with how many births there are to place.",
          alt="Table of the median absolute error when 1986 county births are rebuilt with the method used for 1989 and 1990, "
              "by births in the county. " + " ".join(
                  f"{r['band'].replace('-', ' to ').replace('+', ' or more')} births: {r['median_abs']}% across {r['n']} counties."
                  for r in b["bands"]))

    chg = D["chg"][-1]
    must("last year", (YEARS[-1], len(chg), chg.count(None)), (2024, 3098, 0))
    fips = list(D["geo"])
    paths = [svg_path(D["geo"][f]) for f in fips]
    fill = [BINS[sum(chg[D["geoUnit"][f]] >= k for k in BREAKS)] for f in fips]
    states = [svg_path(s) for s in D["states"].values()]

    def cover(fig, ax):
        ax.set_axis_off()
        ax.add_collection(PathCollection(paths, facecolors=fill, edgecolors=fill, linewidths=0.15, offsets=[(0, 0)],
                                         offset_transform=matplotlib.transforms.IdentityTransform(),
                                         transform=ax.transData))
        ax.add_collection(PathCollection(states, facecolors="none", edgecolors=d4.BG, linewidths=0.5, offsets=[(0, 0)],
                                         offset_transform=matplotlib.transforms.IdentityTransform(),
                                         transform=ax.transData))
        pts = np.vstack([q.vertices for q in paths])
        ax.set_xlim(pts[:, 0].min(), pts[:, 0].max())
        ax.set_ylim(pts[:, 1].max(), pts[:, 1].min())
        ax.set_aspect("equal", anchor="C")
        x0, w = 860, 80
        for i, c in enumerate(BINS):
            fig.add_artist(plt.Rectangle(((x0 + i * w) / 1680, 215 / 1080), (w - 3) / 1680, 20 / 1080, color=c, lw=0,
                                         transform=fig.transFigure))
        for i, k in enumerate(BREAKS):
            fig.text((x0 + (i + 1) * w - 1.5) / 1680, 203 / 1080, f"{'−' if k < 0 else '+'}{abs(k)}%", ha="center",
                     va="top", fontsize=9.5, color=d4.TEXT_MUTED)
        fig.text(x0 / 1680, 250 / 1080, "Fell", fontsize=12, color=d4.SERIES_TEXT[6], va="bottom", **BOLD)
        fig.text((x0 + 7 * w - 3) / 1680, 250 / 1080, "Rose", fontsize=12, color=d4.SERIES_TEXT[0], ha="right", va="bottom",
                 **BOLD)
    p.cover("INTERACTIVE MAP", ["U.S. fertility", "rate by", "county"], ["Change from 1982–84", "to 2024"],
            (690, 320, 860, 560), cover)


POSTS = {"rural-fertility-gap": rural_fertility_gap, "what-broke-rural-america-1980s": what_broke,
         "us-fertility-rate-by-county": us_fertility_rate_by_county}

if __name__ == "__main__":
    for slug in sys.argv[1:] or POSTS:
        POSTS[slug]()
        print("done", slug)
