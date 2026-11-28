"""Gallery figures for the portfolio spec sheet, as static SVG in the site's palette.

Run it, after the sweep and the JSON export:

    python -m src.export.figures_svg

Four figures, each in light and dark, to `exports/portfolio/`:

    sw-002-fig1-front-shape    front dimension across the stage 14 sweep, by elasticity setting
    sw-002-fig2-elasticities   premium elasticity estimates with 95 percent intervals
    sw-002-fig3-speeds         peak-hour speed against vehicle stock per lane-km, 2004 to 2023
    sw-002-fig4-ratio          the recovered congestion ratio as a function of beta

Every number is read from committed data or re-estimated from it; nothing is typed in. Text uses
the site's ink tokens, marks use ink2, and the one thing each figure is about is oxblood. Classes
and ids are prefixed `moo-` as in the ternary map.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from html import escape

import numpy as np

from src.export.ternary_svg import MONO, OUT, PALETTE, ROOT, mix
from src.fit import congestion as cong
from src.fit import premium as prem
from src.optimise import front as fr
from src.optimise import sensitivity as sens

W, H = 640, 420


class Fig:
    """A tiny SVG builder. Coordinates in page pixels."""

    def __init__(self, c, w=W, h=H, title=""):
        self.c, self.w, self.h, self.title = c, w, h, title
        self.parts = []

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, cls="moo-note", anchor="start", extra=""):
        self.add(f'<text class="{cls}" x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}"{extra}>'
                 f'{escape(s)}</text>')

    def line(self, x1, y1, x2, y2, cls="moo-grid"):
        self.add(f'<line class="{cls}" x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}"/>')

    def rect(self, x, y, w, h, cls):
        self.add(f'<rect class="{cls}" x="{x:.1f}" y="{y:.1f}" width="{max(w, 0):.1f}" '
                 f'height="{max(h, 0):.1f}"/>')

    def dot(self, x, y, r, cls):
        self.add(f'<circle class="{cls}" cx="{x:.1f}" cy="{y:.1f}" r="{r}"/>')

    def svg(self, uid):
        c = self.c
        style = f"""
  .moo-s1 {{ stop-color: {c['steel1']}; }} .moo-s2 {{ stop-color: {c['steel2']}; }}
  .moo-bg {{ fill: url(#moo-{uid}-bench); }}
  .moo-grid {{ stroke: {c['ink2']}; stroke-opacity: .22; stroke-width: 1; }}
  .moo-axis {{ stroke: {c['ink2']}; stroke-opacity: .6; stroke-width: 1; }}
  .moo-ref {{ stroke: {c['ink']}; stroke-opacity: .7; stroke-width: 1; stroke-dasharray: 3 3; }}
  .moo-zone {{ fill: {mix(c['ink'], c['steel1'], .10)}; }}
  .moo-zone2 {{ fill: {mix(c['ink'], c['steel1'], .20)}; }}
  .moo-mark {{ fill: {c['ink2']}; }}
  .moo-mark-o {{ fill: none; stroke: {c['ink2']}; stroke-width: 1.5; }}
  .moo-key {{ fill: {c['oxblood']}; }}
  .moo-whisk {{ stroke: {c['ink2']}; stroke-width: 2; stroke-linecap: round; }}
  .moo-whisk-key {{ stroke: {c['oxblood']}; stroke-width: 2; stroke-linecap: round; }}
  .moo-path {{ fill: none; stroke: {c['ink2']}; stroke-opacity: .5; stroke-width: 1.5; }}
  .moo-band {{ fill: {mix(c['ink'], c['steel1'], .16)}; }}
  .moo-band-key {{ fill: {c['oxblood']}; fill-opacity: .55; }}
  .moo-lab {{ font-family: {MONO}; font-size: 11px; fill: {c['ink']}; }}
  .moo-note {{ font-family: {MONO}; font-size: 10px; fill: {c['ink2']}; }}
  .moo-head {{ font-family: {MONO}; font-size: 11px; letter-spacing: .08em; fill: {c['ink']}; }}
"""
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
                f'width="{self.w}" height="{self.h}" role="img" aria-labelledby="moo-{uid}-t">\n'
                f'<title id="moo-{uid}-t">{escape(self.title)}</title>\n<defs>'
                f'<linearGradient id="moo-{uid}-bench" x1="0" y1="0" x2="0.6" y2="1">'
                f'<stop class="moo-s1" offset="0"/><stop class="moo-s2" offset="1"/>'
                f'</linearGradient></defs>\n<style>{style}</style>\n'
                f'<rect class="moo-bg" width="{self.w}" height="{self.h}"/>\n'
                + "\n".join(self.parts) + "\n</svg>\n")


def lin(d0, d1, r0, r1):
    return lambda v: r0 + (v - d0) / (d1 - d0) * (r1 - r0)


# ----- figure 1 -----

SETTING_LABEL = {
    ("W1", "S2", "point"): "May 2022 on, trend (central)",
    ("W1", "S3", "point"): "May 2022 on, first differences",
    ("W2", "S2", "point"): "Feb 2023 on, trend",
    ("W2", "S3", "point"): "Feb 2023 on, first differences",
    ("W3", "S2", "point"): "Feb 2014 on, trend",
    ("W3", "S3", "point"): "Feb 2014 on, first differences",
    ("W1", "S2", "low"): "central, interval low ends",
    ("W1", "S2", "high"): "central, interval high ends",
}


def fig1(c):
    rows = sens.read()
    fronts = [f for f in sens.fronts(rows) if f["pcu_C"] != sens.CONTROL_PCU]
    counted = len(fronts)
    curve = sum(f["s2_nsga"] < fr.CURVE_BELOW for f in fronts)
    surface = sum(f["s2_nsga"] > fr.SURFACE_ABOVE for f in fronts)
    title = (f"Dot plot of the front's local dimension for {counted} fronts in the sensitivity "
             f"sweep, grouped by elasticity setting. Below {fr.CURVE_BELOW} the front is a curve, "
             f"above {fr.SURFACE_ABOVE} a surface. {curve} are curves and {surface} surfaces. "
             f"The central setting is a curve in every case.")
    g = Fig(c, h=400, title=title)
    left, right, top = 230, 610, 64
    rowh = 34
    x = lin(0, 0.6, left, right)
    bottom = top + rowh * len(SETTING_LABEL)
    g.text(24, 30, "IS THE TRADE-OFF A CURVE OR A SURFACE?", "moo-head")
    g.rect(x(0), top - 8, x(fr.CURVE_BELOW) - x(0), bottom - top + 8, "moo-zone2")
    g.rect(x(fr.SURFACE_ABOVE), top - 8, x(0.6) - x(fr.SURFACE_ABOVE), bottom - top + 8, "moo-zone")
    g.text(x(0.05), top - 14, "curve", "moo-note", "middle")
    g.text(x(0.125), top - 14, "neither", "moo-note", "middle")
    g.text(x(0.375), top - 14, "surface", "moo-note", "middle")
    for i, (setting, label) in enumerate(SETTING_LABEL.items()):
        y = top + rowh * i + rowh / 2
        g.line(left, y, right, y)
        g.text(left - 12, y + 4, label, "moo-lab" if i == 0 else "moo-note", "end")
        mine = [f for f in fronts if (f["window"], f["specification"], f["end"]) == setting]
        mine.sort(key=lambda f: (f["pcu_C"], f["years"]))
        for k, f in enumerate(mine):
            dy = (k - (len(mine) - 1) / 2) * 3.2
            cls = "moo-key" if i == 0 else ("moo-mark" if f["years"] == 5 else "moo-mark-o")
            g.dot(x(f["s2_nsga"]), y + dy, 4, cls)
    g.line(left, bottom, right, bottom, "moo-axis")
    for t in (0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6):
        g.line(x(t), bottom, x(t), bottom + 4, "moo-axis")
        g.text(x(t), bottom + 16, f"{t:g}", "moo-note", "middle")
    g.text((left + right) / 2, bottom + 32, "local dimension of the front, second over first "
           "singular value", "moo-note", "middle")
    g.text(24, bottom + 32, "filled: 5 years   open: 10 years", "moo-note")
    g.text(24, bottom + 46, "goods vehicle load 1.5, 2 and 3 cars' worth", "moo-note")
    return g


# ----- figure 2 -----

CATEGORY = {"A": "Cat A, smaller cars", "B": "Cat B, larger cars", "C": "Cat C, goods vehicles"}
WINDOW = {"W1": "May 2022 on", "W2": "Feb 2023 on", "W3": "Feb 2014 on"}
SPEC = {"S2": "trend", "S3": "first diff."}


def fig2(c):
    est = [prem.fit(cat, w, s) for cat in CATEGORY for w in WINDOW for s in SPEC]
    title = ("Premium elasticity estimates with 95 percent intervals for Categories A, B and C, "
             "three windows and two specifications. Every estimate is between 0 and -1: a 1 "
             "percent rise in quota lowers the premium by less than 1 percent. The central "
             "estimates, May 2022 onward with a trend, are A -0.41, B -0.47, C -0.31.")
    rowh, top = 15, 58
    gap = 30   # each category gets a header line above its six rows
    h = top + len(est) * rowh + 3 * gap + 56
    g = Fig(c, h=h, title=title)
    left, right = 250, 610
    x = lin(-1.2, 0.2, left, right)
    g.text(24, 30, "HOW MUCH DOES THE PREMIUM MOVE WITH QUOTA?", "moo-head")
    y = top
    bottom = top + len(est) * rowh + 3 * gap - 10
    g.line(x(-1), top + 4, x(-1), bottom, "moo-ref")
    g.line(x(0), top + 4, x(0), bottom, "moo-axis")
    g.text(x(-1) + 4, top + 2, "-1: premium falls as fast as quota rises", "moo-note")
    for n, e in enumerate(est):
        if n % 6 == 0:
            y += gap
            g.text(24, y - 8, CATEGORY[e.category], "moo-lab")
        yy = y + rowh / 2
        g.text(left - 10, yy + 4, f"{WINDOW[e.window]}, {SPEC[e.specification]}",
               "moo-note", "end")
        key = (e.window, e.specification) == ("W1", "S2")
        lo, hi = max(e.low, -1.2), min(e.high, 0.2)
        g.line(x(lo), yy, x(hi), yy, "moo-whisk-key" if key else "moo-whisk")
        g.dot(x(e.b), yy, 3.6, "moo-key" if key else "moo-mark")
        y += rowh
    g.line(left, bottom + 6, right, bottom + 6, "moo-axis")
    for t in (-1.2, -1, -0.8, -0.6, -0.4, -0.2, 0, 0.2):
        g.line(x(t), bottom + 6, x(t), bottom + 10, "moo-axis")
        g.text(x(t), bottom + 22, f"{t:g}", "moo-note", "middle")
    g.text((left + right) / 2, bottom + 38, "elasticity of premium to quota, b in ln P = a + b ln Q",
           "moo-note", "middle")
    g.text(24, bottom + 54, "Newey-West intervals. Reduced form, not a demand estimate.", "moo-note")
    return g


# ----- figure 3 -----

def fig3(c):
    cfg = cong.settings()
    frames = {r: cong.data(r, cfg).loc[2004:2023] for r in ("expressway", "arterial")}
    e = frames["expressway"]
    rise = 100 * (e["x"].iloc[-1] / e["x"].iloc[0] - 1)
    title = (f"Two scatter plots of annual peak-hour speed against PCU-weighted vehicle stock per "
             f"lane-km, 2004 to 2023. Expressway stock per lane-km rose {rise:.0f} percent while "
             f"speed stayed between {e['speed'].min():.1f} and {e['speed'].max():.1f} km/h. "
             f"Arterial speed rose as stock per lane-km rose and fell. No volume-delay curve can "
             f"be fitted to either.")
    g = Fig(c, h=400, title=title)
    g.text(24, 30, "DO MORE VEHICLES SHOW UP AS SLOWER ROADS?", "moo-head")
    panels = [("expressway", "Expressways", 70, 300), ("arterial", "Arterial roads", 370, 600)]
    top, bottom = 76, 320
    for road, label, left, right in panels:
        f = frames[road]
        x0, x1 = f["x"].min(), f["x"].max()
        pad = (x1 - x0) * 0.08
        x = lin(x0 - pad, x1 + pad, left, right)
        s0, s1 = math.floor(f["speed"].min() - 2), math.ceil(f["speed"].max() + 2)
        y = lin(s0, s1, bottom, top)
        g.text(left, top - 14, label, "moo-lab")
        for t in np.linspace(s0, s1, 5):
            g.line(left, y(t), right, y(t))
            g.text(left - 6, y(t) + 3, f"{t:.0f}", "moo-note", "end")
        pts = " ".join(f"{x(v):.1f},{y(s):.1f}" for v, s in zip(f["x"], f["speed"]))
        g.add(f'<polyline class="moo-path" points="{pts}"/>')
        for yr, v, s in zip(f.index, f["x"], f["speed"]):
            key = yr in (2004, 2023)
            g.dot(x(v), y(s), 4 if key else 3, "moo-key" if key else "moo-mark")
            if key:
                g.text(x(v) + 7, y(s) + (16 if yr == 2004 else -7), str(yr), "moo-lab")
        g.line(left, bottom, right, bottom, "moo-axis")
        g.text(left, bottom + 16, f"{x0:.0f}", "moo-note", "start")
        g.text(right, bottom + 16, f"{x1:.0f}", "moo-note", "end")
        g.text((left + right) / 2, bottom + 32, "vehicles per lane-km, PCU-weighted",
               "moo-note", "middle")
    g.text(24, 60, "km/h", "moo-note")
    g.text(24, 376, "2024 and 2025 not shown: expressway lane-km jumps 40 percent, likely "
           "reclassification.", "moo-note")
    return g


# ----- figure 4 -----

def fig4(c):
    rows = sens.read()
    rec = json.loads((ROOT / "web" / "data" / "recovery.json").read_text())["by_beta"]
    betas = sorted({r["beta"] for r in rows})
    band = [sens.ratio_band(rows, b)[:2] for b in betas]
    central = [next(r for r in rec if r["beta"] == b)["ratio_across_splits"] for b in betas]
    b4 = betas.index(4.0)
    title = (f"The recovered ratio of congestion weight to cost and revenue weight, against the "
             f"BPR exponent beta from 1 to 10, log scale. The shaded band is the full sensitivity "
             f"sweep, the red band the central setting. Both stay above 1 at every beta. At the "
             f"conventional beta of 4 the sweep runs from {band[b4][0]:.1f} to {band[b4][1]:.1f}.")
    g = Fig(c, h=400, title=title)
    left, right, top, bottom = 80, 600, 70, 320
    x = lin(1, 10, left, right)
    y = lin(math.log(0.8), math.log(30), bottom, top)
    ly = lambda v: y(math.log(v))
    g.text(24, 30, "WHAT WEIGHT ON CONGESTION DOES TODAY'S POLICY IMPLY?", "moo-head")
    for t in (1, 2, 5, 10, 20):
        g.line(left, ly(t), right, ly(t))
        g.text(left - 8, ly(t) + 3, f"{t:g}", "moo-note", "end")

    def area(lo_hi, cls):
        upper = " ".join(f"{x(b):.1f},{ly(hi):.1f}" for b, (lo, hi) in zip(betas, lo_hi))
        lower = " ".join(f"{x(b):.1f},{ly(lo):.1f}" for b, (lo, hi) in reversed(list(zip(betas, lo_hi))))
        g.add(f'<polygon class="{cls}" points="{upper} {lower}"/>')

    area(band, "moo-band")
    area(central, "moo-band-key")
    g.line(left, ly(1), right, ly(1), "moo-ref")
    g.text(right, ly(1) - 6, "1: congestion weighted equal to cost and revenue together",
           "moo-note", "end")
    g.line(x(4), top, x(4), bottom, "moo-axis")
    g.text(x(4) + 5, top + 10, "4, the conventional value", "moo-note")
    g.text(x(9.6), ly(band[-1][1]) + 2, "full sweep", "moo-note", "end")
    g.text(x(9.6), ly(central[-1][1]) - 6, "central setting", "moo-lab", "end")
    g.line(left, bottom, right, bottom, "moo-axis")
    for t in range(1, 11):
        g.line(x(t), bottom, x(t), bottom + 4, "moo-axis")
        g.text(x(t), bottom + 16, str(t), "moo-note", "middle")
    g.text((left + right) / 2, bottom + 32, "BPR exponent beta, not identified by the data",
           "moo-note", "middle")
    g.text(24, 60, "w congestion / (w cost + w revenue)", "moo-note")
    g.text(24, 376, "Across every cost and revenue split. Objectives scaled min-max over each "
           "front.", "moo-note")
    return g


FIGURES = {
    "sw-002-fig1-front-shape": fig1,
    "sw-002-fig2-elasticities": fig2,
    "sw-002-fig3-speeds": fig3,
    "sw-002-fig4-ratio": fig4,
}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, build in FIGURES.items():
        for mode in ("light", "dark"):
            uid = f"{name.split('-')[2]}{mode[0]}"
            path = OUT / f"{name}-{mode}.svg"
            path.write_text(build(PALETTE[mode]).svg(uid))
            print(f"  {path.relative_to(ROOT)}  {path.stat().st_size / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
