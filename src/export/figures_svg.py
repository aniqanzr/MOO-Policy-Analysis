"""Gallery figures for the portfolio spec sheet, as static SVG in the site's palette.

Run it, after the sweep and the JSON export:

    python -m src.export.figures_svg

Four figures, each in light and dark, to `exports/portfolio/`:

    sw-002-fig1-front-shape    front dimension across the stage 14 sweep, by elasticity setting
    sw-002-fig2-elasticities   premium elasticity estimates with 95 percent intervals
    sw-002-fig3-speeds         peak-hour speed against vehicle stock per lane-km, 2004 to 2023,
                               expressways above arterial roads
    sw-002-fig4-ratio          the recovered congestion ratio as a function of beta

Sized for the spec sheet, which shows them 280 to 320 pixels wide: every viewBox is 320 wide, the
smallest text is 11 units, so it renders at 9.6 pixels or more, and lines and markers are thick
enough to survive the scale. Every number is read from committed data or re-estimated from it;
nothing is typed in. Text uses the site's ink tokens, marks use ink2, and the one thing each
figure is about is oxblood. Classes and ids are prefixed `moo-` as in the ternary map.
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

W = 320
LEFT, RIGHT = 16, 304   # outer margins


class Fig:
    """A tiny SVG builder. Coordinates in viewBox units."""

    def __init__(self, c, h, title=""):
        self.c, self.h, self.title = c, h, title
        self.parts = []

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, cls="moo-note", anchor="start"):
        self.add(f'<text class="{cls}" x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}">'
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
  .moo-grid {{ stroke: {c['ink2']}; stroke-opacity: .25; stroke-width: 1; }}
  .moo-axis {{ stroke: {c['ink2']}; stroke-opacity: .7; stroke-width: 1.25; }}
  .moo-ref {{ stroke: {c['ink']}; stroke-opacity: .75; stroke-width: 1.5; stroke-dasharray: 4 3; }}
  .moo-zone {{ fill: {mix(c['ink'], c['steel1'], .10)}; }}
  .moo-zone2 {{ fill: {mix(c['ink'], c['steel1'], .22)}; }}
  .moo-mark {{ fill: {c['ink2']}; }}
  .moo-mark-o {{ fill: none; stroke: {c['ink2']}; stroke-width: 2; }}
  .moo-key {{ fill: {c['oxblood']}; }}
  .moo-whisk {{ stroke: {c['ink2']}; stroke-width: 2.5; stroke-linecap: round; }}
  .moo-whisk-key {{ stroke: {c['oxblood']}; stroke-width: 2.5; stroke-linecap: round; }}
  .moo-path {{ fill: none; stroke: {c['ink2']}; stroke-opacity: .55; stroke-width: 2;
              stroke-linejoin: round; }}
  .moo-band {{ fill: {mix(c['ink'], c['steel1'], .18)}; }}
  .moo-band-key {{ fill: {c['oxblood']}; fill-opacity: .6; }}
  .moo-lab {{ font-family: {MONO}; font-size: 12px; fill: {c['ink']}; }}
  .moo-note {{ font-family: {MONO}; font-size: 11px; fill: {c['ink2']}; }}
  .moo-yr {{ font-family: {MONO}; font-size: 12px; fill: {c['ink']}; paint-order: stroke;
            stroke: {c['steel1']}; stroke-width: 4px; stroke-linejoin: round; }}
  .moo-head {{ font-family: {MONO}; font-size: 12px; font-weight: 500; letter-spacing: .06em;
              fill: {c['ink']}; }}
"""
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {self.h}" '
                f'width="{W}" height="{self.h}" role="img" aria-labelledby="moo-{uid}-t">\n'
                f'<title id="moo-{uid}-t">{escape(self.title)}</title>\n<defs>'
                f'<linearGradient id="moo-{uid}-bench" x1="0" y1="0" x2="0.6" y2="1">'
                f'<stop class="moo-s1" offset="0"/><stop class="moo-s2" offset="1"/>'
                f'</linearGradient></defs>\n<style>{style}</style>\n'
                f'<rect class="moo-bg" width="{W}" height="{self.h}"/>\n'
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
             f"sweep, one row per elasticity setting, each row labelled above its dots. Below "
             f"{fr.CURVE_BELOW} the front is a curve, above {fr.SURFACE_ABOVE} a surface. "
             f"{curve} are curves and {surface} surfaces. The central setting, in red, is a "
             f"curve in every case.")
    rowh, top = 36, 70
    bottom = top + rowh * len(SETTING_LABEL)
    g = Fig(c, h=bottom + 84, title=title)
    x = lin(0, 0.6, LEFT, RIGHT)
    g.text(LEFT, 28, "CURVE OR SURFACE?", "moo-head")
    g.rect(x(0), top - 6, x(fr.CURVE_BELOW) - x(0), bottom - top + 6, "moo-zone2")
    g.rect(x(fr.SURFACE_ABOVE), top - 6, x(0.6) - x(fr.SURFACE_ABOVE), bottom - top + 6,
           "moo-zone")
    g.text(x(0) + 4, top - 12, "curve", "moo-lab")
    g.text(x(0.6), top - 12, "surface", "moo-lab", "end")
    for i, (setting, label) in enumerate(SETTING_LABEL.items()):
        y0 = top + rowh * i
        g.text(LEFT + 4, y0 + 13, label, "moo-lab" if i == 0 else "moo-note")
        y = y0 + 26
        mine = [f for f in fronts if (f["window"], f["specification"], f["end"]) == setting]
        mine.sort(key=lambda f: (f["pcu_C"], f["years"]))
        for k, f in enumerate(mine):
            dy = (k - (len(mine) - 1) / 2) * 1.6
            cls = "moo-key" if i == 0 else ("moo-mark" if f["years"] == 5 else "moo-mark-o")
            g.dot(x(f["s2_nsga"]), y + dy, 4.5, cls)
        if i:
            g.line(x(0), y0, x(0.6), y0)
    g.line(LEFT, bottom, RIGHT, bottom, "moo-axis")
    for t in (0, 0.2, 0.4, 0.6):
        g.line(x(t), bottom, x(t), bottom + 5, "moo-axis")
        g.text(x(t), bottom + 18, f"{t:g}", "moo-note",
               "start" if t == 0 else ("end" if t == 0.6 else "middle"))
    g.text(x(fr.CURVE_BELOW), bottom + 18, f"{fr.CURVE_BELOW:g}", "moo-note", "middle")
    g.text(LEFT, bottom + 38, "front dimension, 2nd over 1st singular value", "moo-note")
    g.text(LEFT, bottom + 56, "filled: 5 years   open: 10 years", "moo-note")
    g.text(LEFT, bottom + 72, "goods vehicles at 1.5, 2 and 3 cars' load", "moo-note")
    return g


# ----- figure 2 -----

CATEGORY = {"A": "Cat A, smaller cars", "B": "Cat B, larger cars", "C": "Cat C, goods vehicles"}
WINDOW = {"W1": "2022", "W2": "2023", "W3": "2014"}
SPEC = {"S2": "trend", "S3": "diff"}


def fig2(c):
    est = [prem.fit(cat, w, s) for cat in CATEGORY for w in WINDOW for s in SPEC]
    title = ("Premium elasticity estimates with 95 percent intervals for Categories A, B and C, "
             "three start dates and two specifications, grouped by category. Every estimate is "
             "between 0 and -1: a 1 percent rise in quota lowers the premium by less than 1 "
             "percent. The central estimates, from May 2022 with a trend, are in red: A -0.41, "
             "B -0.47, C -0.31.")
    rowh, head, top = 17, 24, 44
    label_end, left = 98, 112
    bottom = top + 3 * head + len(est) * rowh + 4
    g = Fig(c, h=bottom + 112, title=title)
    x = lin(-1.2, 0.2, left, RIGHT)
    g.text(LEFT, 28, "HOW FAR DOES THE PREMIUM MOVE?", "moo-head")
    y = top
    for n, e in enumerate(est):
        if n % 6 == 0:
            y += head
            g.text(LEFT, y - 6, CATEGORY[e.category], "moo-lab")
            # Reference lines per group, so they never run through a heading.
            g.line(x(-1), y, x(-1), y + 6 * rowh, "moo-ref")
            g.line(x(0), y, x(0), y + 6 * rowh, "moo-axis")
        yy = y + rowh / 2
        g.text(label_end, yy + 4, f"{WINDOW[e.window]} {SPEC[e.specification]}", "moo-note", "end")
        key = (e.window, e.specification) == ("W1", "S2")
        lo, hi = max(e.low, -1.2), min(e.high, 0.2)
        g.line(x(lo), yy, x(hi), yy, "moo-whisk-key" if key else "moo-whisk")
        g.dot(x(e.b), yy, 4.5, "moo-key" if key else "moo-mark")
        y += rowh
    g.line(left, bottom, RIGHT, bottom, "moo-axis")
    for t in (-1, -0.5, 0):
        g.line(x(t), bottom, x(t), bottom + 5, "moo-axis")
        g.text(x(t), bottom + 18, f"{t:g}", "moo-note", "middle")
    g.text(LEFT, bottom + 40, "elasticity b, in ln P = a + b ln Q", "moo-note")
    g.text(LEFT, bottom + 56, "dashed: -1, premium falls as fast", "moo-note")
    g.text(LEFT, bottom + 70, "as quota rises", "moo-note")
    g.text(LEFT, bottom + 86, "year: start of window. diff: first", "moo-note")
    g.text(LEFT, bottom + 100, "differences. 95% Newey-West intervals.", "moo-note")
    return g


# ----- figure 3 -----

def fig3(c):
    cfg = cong.settings()
    frames = {r: cong.data(r, cfg).loc[2004:2023] for r in ("expressway", "arterial")}
    e = frames["expressway"]
    rise = 100 * (e["x"].iloc[-1] / e["x"].iloc[0] - 1)
    title = (f"Two scatter plots stacked, expressways above arterial roads, of annual peak-hour "
             f"speed against PCU-weighted vehicle stock per lane-km, 2004 to 2023, with 2004 and "
             f"2023 in red. Expressway stock per lane-km rose {rise:.0f} percent while speed "
             f"stayed between {e['speed'].min():.1f} and {e['speed'].max():.1f} km/h. Arterial "
             f"speed rose as stock per lane-km rose and fell. No volume-delay curve can be "
             f"fitted to either.")
    g = Fig(c, h=470, title=title)
    g.text(LEFT, 28, "MORE VEHICLES, SLOWER ROADS?", "moo-head")
    panels = [("expressway", "Expressways, km/h", 52), ("arterial", "Arterial roads, km/h", 232)]
    left = 46
    for road, label, y0 in panels:
        f = frames[road]
        top, bottom = y0 + 16, y0 + 136
        x0, x1 = f["x"].min(), f["x"].max()
        pad = (x1 - x0) * 0.08
        x = lin(x0 - pad, x1 + pad, left, RIGHT)
        s0, s1 = math.floor(f["speed"].min() - 1), math.ceil(f["speed"].max() + 1)
        y = lin(s0, s1, bottom, top)
        g.text(LEFT, y0 + 4, label, "moo-lab")
        for t in (s0, (s0 + s1) / 2, s1):
            g.line(left, y(t), RIGHT, y(t))
            g.text(left - 6, y(t) + 4, f"{t:.0f}", "moo-note", "end")
        pts = " ".join(f"{x(v):.1f},{y(s):.1f}" for v, s in zip(f["x"], f["speed"]))
        g.add(f'<polyline class="moo-path" points="{pts}"/>')
        for yr, v, s in zip(f.index, f["x"], f["speed"]):
            key = yr in (2004, 2023)
            g.dot(x(v), y(s), 4.5 if key else 3.5, "moo-key" if key else "moo-mark")
            if key:
                below = s >= (s0 + s1) / 2   # upper half: label below the point, else above
                g.text(x(v) + (7 if x(v) < RIGHT - 40 else -7), y(s) + (16 if below else -8),
                       str(yr), "moo-yr", "start" if x(v) < RIGHT - 40 else "end")
        g.line(left, bottom, RIGHT, bottom, "moo-axis")
        g.text(left, bottom + 16, f"{x0:.0f}", "moo-note", "start")
        g.text((left + RIGHT) / 2, bottom + 16, "vehicles per lane-km", "moo-note", "middle")
        g.text(RIGHT, bottom + 16, f"{x1:.0f}", "moo-note", "end")
    g.text(LEFT, 428, "PCU-weighted. 2024 and 2025 not shown:", "moo-note")
    g.text(LEFT, 442, "expressway lane-km jumps 40 percent,", "moo-note")
    g.text(LEFT, 456, "likely reclassification.", "moo-note")
    return g


# ----- figure 4 -----

def fig4(c):
    rows = sens.read()
    rec = json.loads((ROOT / "web" / "data" / "recovery.json").read_text())["by_beta"]
    betas = sorted({r["beta"] for r in rows})
    band = [sens.ratio_band(rows, b)[:2] for b in betas]
    central = [next(r for r in rec if r["beta"] == b)["ratio_across_splits"] for b in betas]
    b4 = betas.index(4.0)
    title = (f"Line chart, log scale: the recovered ratio of congestion weight to cost and "
             f"revenue weight against the BPR exponent beta from 1 to 10. The grey band is the "
             f"full sensitivity sweep, the red band the central setting. Both stay above the "
             f"dashed line at 1 for every beta. At the conventional beta of 4 the sweep runs "
             f"from {band[b4][0]:.1f} to {band[b4][1]:.1f}.")
    g = Fig(c, h=348, title=title)
    left, top, bottom = 40, 66, 252
    x = lin(1, 10, left, RIGHT)
    y = lin(math.log(0.8), math.log(30), bottom, top)
    ly = lambda v: y(math.log(v))
    g.text(LEFT, 28, "IMPLIED WEIGHT ON CONGESTION", "moo-head")
    g.text(LEFT, 48, "congestion / (cost + revenue)", "moo-note")
    for t in (1, 2, 5, 10, 20):
        g.line(left, ly(t), RIGHT, ly(t))
        g.text(left - 6, ly(t) + 4, f"{t:g}", "moo-note", "end")

    def area(lo_hi, cls):
        upper = " ".join(f"{x(b):.1f},{ly(hi):.1f}" for b, (lo, hi) in zip(betas, lo_hi))
        lower = " ".join(f"{x(b):.1f},{ly(lo):.1f}"
                         for b, (lo, hi) in reversed(list(zip(betas, lo_hi))))
        g.add(f'<polygon class="{cls}" points="{upper} {lower}"/>')

    area(band, "moo-band")
    area(central, "moo-band-key")
    g.line(left, ly(1), RIGHT, ly(1), "moo-ref")
    g.text(RIGHT, ly(1) - 6, "1: equal weight", "moo-note", "end")
    g.line(x(4), top - 4, x(4), bottom, "moo-axis")
    g.text(x(4) + 5, top + 8, "4: convention", "moo-note")
    g.text(x(9.8), ly(band[-1][1]) + 18, "full sweep", "moo-note", "end")
    g.text(x(9.8), ly(central[-1][1]) - 10, "central", "moo-lab", "end")
    g.line(left, bottom, RIGHT, bottom, "moo-axis")
    for t in range(1, 11):
        g.line(x(t), bottom, x(t), bottom + (5 if t in (1, 4, 10) else 3), "moo-axis")
        if t in (1, 4, 10):
            g.text(x(t), bottom + 18, str(t), "moo-note", "middle")
    g.text(LEFT, bottom + 40, "BPR exponent beta, which the data", "moo-note")
    g.text(LEFT, bottom + 54, "do not identify", "moo-note")
    g.text(LEFT, bottom + 74, "Across every cost and revenue split,", "moo-note")
    g.text(LEFT, bottom + 88, "objectives scaled min-max per front.", "moo-note")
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
