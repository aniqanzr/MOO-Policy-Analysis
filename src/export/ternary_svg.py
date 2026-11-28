"""The ternary preference map as static SVG, in the portfolio site's palette.

Run it, after `python -m src.export.artifacts`:

    python -m src.export.ternary_svg

Reads only the JSON in `web/data/`, so the picture is exactly what the frontend would show. No
charting library: the triangle is plain geometry and the files are hand-written SVG.

What it draws. Every weight vector on the 0.01 grid, at the conventional BPR exponent of 4,
coloured by the policy it picks, binned into six equal steps of that policy's congestion on the
front (min-max). Lightest is the policy with the least congestion, which is the fewest added
vehicles; darkest the most. Congestion is the top corner, cost bottom left, revenue bottom right,
so a band running across the triangle means the cost and revenue split barely matters. The line
is the current policy: for each split of weight between cost and revenue, the congestion weight
under which it comes closest to optimal (stage 13). It is never exactly optimal.

Outputs, in `exports/portfolio/`:

    sw-002-ternary.svg               tile, 210 x 230, colours from the page's CSS custom
                                     properties (--steel1, --ink and so on) with light fallbacks,
                                     for inlining so it follows the site's theme switch
    sw-002-ternary-light.svg         tile, light palette baked in, for an <img>
    sw-002-ternary-dark.svg          tile, dark palette baked in
    sw-002-ternary-gallery-light.svg labelled version for the spec sheet, 640 x 600
    sw-002-ternary-gallery-dark.svg
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "web" / "data"
OUT = ROOT / "exports" / "portfolio"

BETA = "4.0"
BANDS = 6
# Share of ink mixed into the bench steel for each band, least congestion first. Sequential, one
# hue (the site's ink), light to dark in light mode and dark to light in dark mode.
INK_SHARE = (0.06, 0.18, 0.30, 0.42, 0.55, 0.68)

# The site's tokens (website repo, src/styles/tokens.ts).
PALETTE = {
    "light": {"steel1": "#CDD2D5", "steel2": "#B4BBBF", "ink": "#16191B", "ink2": "#3E464B",
              "oxblood": "#7E1F14", "teal": "#0B4A44"},
    "dark": {"steel1": "#2F3539", "steel2": "#1C2023", "ink": "#EEF1F2", "ink2": "#B8C0C4",
             "oxblood": "#E8806E", "teal": "#6FD3C6"},
}
MONO = "'IBM Plex Mono', ui-monospace, monospace"


def mix(a, b, share):
    """share of colour a over colour b, in sRGB, as hex."""
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x * share + y * (1 - share)):02X}" for x, y in zip(ca, cb))


def load():
    simplex = json.loads((DATA / "simplex.json").read_text())
    front = json.loads((DATA / "front.json").read_text())
    recovery = json.loads((DATA / "recovery.json").read_text())
    W = np.array(simplex["weights"])
    winner = np.array(simplex["winner_by_beta"][BETA])
    o2 = np.array(front["road_load_ratio"]) ** float(BETA)
    z = (o2 - o2.min()) / (o2.max() - o2.min())
    band = np.minimum((z[winner] * BANDS).astype(int), BANDS - 1)
    today = next(b for b in recovery["by_beta"] if b["beta"] == float(BETA))["splits"]
    return W, band, today, simplex["step"]


class Triangle:
    """Barycentric (w_cost, w_congestion, w_revenue) to page coordinates."""

    def __init__(self, cx, top, side):
        h = side * math.sqrt(3) / 2
        self.T = np.array([cx, top])                  # congestion
        self.L = np.array([cx - side / 2, top + h])   # cost
        self.R = np.array([cx + side / 2, top + h])   # revenue
        self.h = h

    def xy(self, w_cost, w_cong):
        w_rev = 1 - w_cost - w_cong
        return w_cost * self.L + w_cong * self.T + w_rev * self.R

    def outline(self):
        return " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in (self.T, self.R, self.L))


def band_paths(tri, W, band, step):
    """One path per band, built from horizontal runs along each row of constant congestion
    weight. Rows and runs overlap by a hair so no seams show between them."""
    half, eps = step / 2, step * 0.06
    paths = {k: [] for k in range(BANDS)}
    rows = np.round(W[:, 1] / step).astype(int)
    for j in np.unique(rows):
        idx = np.flatnonzero(rows == j)
        idx = idx[np.argsort(W[idx, 0])]
        v = j * step
        lo_c2, hi_c2 = max(v - half - eps, 0.0), min(v + half + eps, 1.0)
        start = 0
        for k in range(1, len(idx) + 1):
            if k == len(idx) or band[idx[k]] != band[idx[start]]:
                a, b = W[idx[start], 0], W[idx[k - 1], 0]
                c_lo, c_hi = a - half - eps, b + half + eps
                pts = []
                for c2 in (lo_c2, hi_c2):
                    cap = 1 - c2
                    pts.append((max(min(c_lo, cap), 0.0), c2))
                    pts.append((max(min(c_hi, cap), 0.0), c2))
                quad = [pts[0], pts[1], pts[3], pts[2]]
                coords = [tri.xy(*p) for p in quad]
                paths[band[idx[start]]].append(
                    "M" + "L".join(f"{x:.2f} {y:.2f}" for x, y in coords) + "Z")
                start = k
    return {k: "".join(v) for k, v in paths.items()}


def today_line(tri, today):
    pts = [tri.xy((1 - s["w_congestion"]) * s["cost_share"], s["w_congestion"]) for s in today]
    return " ".join(f"{x:.2f},{y:.2f}" for x, y in pts), pts


def colours(mode):
    p = PALETTE[mode]
    return {**p, **{f"b{k}": mix(p["ink"], p["steel1"], s) for k, s in enumerate(INK_SHARE)}}


def var_colours():
    """CSS values that read the page's custom properties, with the light palette as fallback."""
    p = PALETTE["light"]
    out = {k: f"var(--{k}, {v})" for k, v in p.items()}
    for k, s in enumerate(INK_SHARE):
        out[f"b{k}"] = (f"color-mix(in srgb, var(--ink, {p['ink']}) {round(s * 100)}%, "
                        f"var(--steel1, {p['steel1']}))")
    return out


STYLE = """
  .bg {{ fill: url(#bench); }}
  .s1 {{ stop-color: {steel1}; }}
  .s2 {{ stop-color: {steel2}; }}
  {bands}
  .edge {{ fill: none; stroke: {ink2}; stroke-width: {edge}; stroke-opacity: .55; }}
  .today {{ fill: none; stroke: {oxblood}; stroke-width: {line}; stroke-linecap: round;
           stroke-linejoin: round; stroke-dasharray: 400; stroke-dashoffset: 0;
           animation: draw 1.6s .4s ease-out both; }}
  .dot {{ fill: {oxblood}; }}
  .lab {{ font-family: {mono}; font-size: {font}px; letter-spacing: .08em; fill: {ink2}; }}
  .lab.strong {{ fill: {ink}; }}
  .note {{ font-family: {mono}; font-size: {small}px; fill: {ink2}; }}
  @keyframes draw {{ from {{ stroke-dashoffset: 400; }} to {{ stroke-dashoffset: 0; }} }}
  @media (prefers-reduced-motion: reduce) {{ .today {{ animation: none; }} }}
"""


def style(c, edge, line, font, small):
    bands = "\n  ".join(f".b{k} {{ fill: {c[f'b{k}']}; }}" for k in range(BANDS))
    return STYLE.format(bands=bands, edge=edge, line=line, font=font, small=small, mono=MONO, **c)


def tile(c, data, title_id="moo-t"):
    W, band, today, step = data
    w, h = 210, 230
    tri = Triangle(105, 40, 172)
    paths = band_paths(tri, W, band, step)
    line, pts = today_line(tri, today)
    end = pts[0]   # all weight off cost: the revenue-side edge, so the label sits outside
    by = tri.L[1]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="{title_id}">
<title id="{title_id}">Ternary preference map: each point is a weighting of cost, congestion and revenue, shaded by the policy it picks. The red line is where today's policy comes closest to optimal.</title>
<defs>
  <linearGradient id="bench" x1="0" y1="0" x2="0.6" y2="1"><stop class="s1" offset="0"/><stop class="s2" offset="1"/></linearGradient>
  <clipPath id="tri-clip"><polygon points="{tri.outline()}"/></clipPath>
</defs>
<style>{style(c, 0.75, 2, 8, 7)}</style>
<rect class="bg" width="{w}" height="{h}"/>
<g clip-path="url(#tri-clip)">
{"".join(f'  <path class="b{k}" d="{d}"/>' + chr(10) for k, d in paths.items() if d)}</g>
<polygon class="edge" points="{tri.outline()}"/>
<polyline class="today" points="{line}"/>
<circle class="dot" cx="{end[0]:.2f}" cy="{end[1]:.2f}" r="2.4"/>
<text class="lab" x="{tri.T[0]:.1f}" y="{tri.T[1] - 9:.1f}" text-anchor="middle">CONGESTION</text>
<text class="lab" x="{tri.L[0] - 2:.1f}" y="{by + 15:.1f}" text-anchor="start">COST</text>
<text class="lab" x="{tri.R[0] + 2:.1f}" y="{by + 15:.1f}" text-anchor="end">REVENUE</text>
<text class="lab strong" x="{end[0] + 6:.1f}" y="{end[1] + 3:.1f}">today</text>
</svg>
"""


def gallery(c, data, title_id="moo-g"):
    W, band, today, step = data
    w, h = 640, 600
    tri = Triangle(300, 70, 430)
    paths = band_paths(tri, W, band, step)
    line, pts = today_line(tri, today)
    end = pts[0]
    by = tri.L[1]
    lx, ly, sw = 40, 528, 46
    legend = "".join(
        f'<rect class="b{k}" x="{lx + k * sw}" y="{ly}" width="{sw - 2}" height="12" rx="2"/>'
        for k in range(BANDS))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="{title_id}">
<title id="{title_id}">Ternary preference map. Each point inside the triangle is a weighting of cost of ownership, congestion and bid revenue that sums to one. Shading shows which policy on the front that weighting picks, from fewest added vehicles, lightest, to most, darkest. The shading runs in rough horizontal bands, so the weight on congestion decides the pick and the split between cost and revenue matters much less. The red line marks the weightings under which today's policy comes closest to optimal, at a congestion weight of about 0.62 to 0.65. BPR exponent 4, the conventional value. Objectives scaled min-max over the front.</title>
<defs>
  <linearGradient id="bench" x1="0" y1="0" x2="0.6" y2="1"><stop class="s1" offset="0"/><stop class="s2" offset="1"/></linearGradient>
  <clipPath id="tri-clip"><polygon points="{tri.outline()}"/></clipPath>
</defs>
<style>{style(c, 1, 2.5, 12, 11)}</style>
<rect class="bg" width="{w}" height="{h}"/>
<g clip-path="url(#tri-clip)">
{"".join(f'  <path class="b{k}" d="{d}"/>' + chr(10) for k, d in paths.items() if d)}</g>
<polygon class="edge" points="{tri.outline()}"/>
<polyline class="today" points="{line}"/>
<circle class="dot" cx="{end[0]:.2f}" cy="{end[1]:.2f}" r="3.5"/>
<text class="lab" x="{tri.T[0]:.1f}" y="{tri.T[1] - 14:.1f}" text-anchor="middle">ALL WEIGHT ON CONGESTION</text>
<text class="lab" x="{tri.L[0]:.1f}" y="{by + 22:.1f}" text-anchor="start">ALL ON COST</text>
<text class="lab" x="{tri.R[0]:.1f}" y="{by + 22:.1f}" text-anchor="end">ALL ON REVENUE</text>
<text class="lab strong" x="{end[0] + 10:.1f}" y="{end[1] - 4:.1f}">today's policy</text>
<text class="note" x="{end[0] + 10:.1f}" y="{end[1] + 11:.1f}">closest to optimal here,</text>
<text class="note" x="{end[0] + 10:.1f}" y="{end[1] + 25:.1f}">never exactly</text>
<text class="note" x="{lx}" y="{ly - 8}">Policy picked</text>
{legend}
<text class="note" x="{lx}" y="{ly + 28}">fewest added vehicles</text>
<text class="note" x="{lx + BANDS * sw - 2}" y="{ly + 28}" text-anchor="end">most</text>
<text class="note" x="{w - 40}" y="{ly + 2}" text-anchor="end">BPR exponent 4, convention not estimate</text>
<text class="note" x="{w - 40}" y="{ly + 16}" text-anchor="end">objectives scaled min-max over the front</text>
<text class="note" x="{w - 40}" y="{ly + 30}" text-anchor="end">central elasticities, May 2022 onward</text>
</svg>
"""


CLASSES = ("bg", "s1", "s2", "edge", "today", "dot", "lab", "strong", "note",
           *(f"b{k}" for k in range(BANDS)))
IDS = ("bench", "tri-clip")


def namespace(svg, kind):
    """Prefix every class and id. An inlined SVG's <style> applies to the whole page, so bare
    names like .bg or .lab would collide with the site's own CSS."""
    import re
    for name in IDS:
        svg = svg.replace(f'id="{name}"', f'id="moo-{kind}-{name}"')
        svg = svg.replace(f"url(#{name})", f"url(#moo-{kind}-{name})")
    svg = re.sub(r'class="([^"]+)"',
                 lambda m: 'class="' + " ".join(f"moo-{c}" for c in m.group(1).split()) + '"', svg)
    for name in sorted(CLASSES, key=len, reverse=True):
        svg = re.sub(rf"\.{re.escape(name)}(?=[\s.{{,])", f".moo-{name}", svg)
    return svg.replace("@keyframes draw", "@keyframes moo-draw").replace(
        "animation: draw", "animation: moo-draw")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.parse_args(argv)
    data = load()
    OUT.mkdir(parents=True, exist_ok=True)
    files = {
        "sw-002-ternary.svg": tile(var_colours(), data),
        "sw-002-ternary-light.svg": tile(colours("light"), data),
        "sw-002-ternary-dark.svg": tile(colours("dark"), data),
        "sw-002-ternary-gallery-light.svg": gallery(colours("light"), data),
        "sw-002-ternary-gallery-dark.svg": gallery(colours("dark"), data),
    }
    for name, svg in files.items():
        svg = namespace(svg, "g" if "gallery" in name else "t")
        path = OUT / name
        path.write_text(svg)
        print(f"  {path.relative_to(ROOT)}  {path.stat().st_size / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
