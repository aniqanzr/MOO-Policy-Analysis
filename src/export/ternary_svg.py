"""The ternary preference map as static SVG, in the portfolio site's palette.

Run it, after `python -m src.export.artifacts`:

    python -m src.export.ternary_svg

Reads only the JSON in `web/data/`, so the picture is exactly what the frontend would show. No
charting library: the triangle is plain geometry and the files are hand-written SVG.

What it draws. Every weight vector in the triangle, at the conventional BPR exponent of 4,
coloured by the policy it picks, binned into six equal steps of that policy's congestion on the
front (min-max). The winner is recomputed here from the front in `front.json` on a grid about 900
points across, finer than the 0.01 grid in `simplex.json` (the two agree wherever they overlap;
tests/test_ternary_svg.py checks it). Each band boundary is traced with marching squares,
simplified and lightly smoothed, and the bands are drawn as nested layers: the region at least as
dark as band k is one filled shape laid over the band below it. No two bands share an edge, so no
seam can show between them. Lightest is the policy with the least congestion, which is the fewest added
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
    sw-002-ternary-gallery-light.svg labelled version for the spec sheet, 320 x 380, sized for
                                     a display width of 280 to 320 pixels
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


SQRT3_2 = math.sqrt(3) / 2
GRID = 900        # samples across the unit triangle's width
PAD = 0.05        # sampled margin outside the triangle, clipped away; keeps contours off the edges
SIMPLIFY = 0.0006  # Douglas-Peucker tolerance, unit-triangle widths: 0.1 px on the tile
SMOOTH = 2         # rounds of Chaikin corner cutting
SEGMENT = 0.006    # longest segment before smoothing, so corner cutting stays local


def front_normalised():
    """The front's objectives at beta 4, min-max over the front, in minimisation form."""
    front = json.loads((DATA / "front.json").read_text())
    F = np.column_stack([
        np.array(front["O1_cost_dollars"]),
        np.array(front["road_load_ratio"]) ** float(BETA),
        -np.array(front["O3_bid_revenue_dollars_per_quarter"], dtype=float),
    ])
    low, high = F.min(axis=0), F.max(axis=0)
    return (F - low) / np.where(high > low, high - low, 1.0)


def band_of_winner(Z, W):
    """Shade band of the winning front point for each weight vector, in chunks."""
    out = np.empty(len(W), dtype=np.int8)
    zc = np.minimum((Z[:, 1] * BANDS).astype(int), BANDS - 1)
    for start in range(0, len(W), 20000):
        out[start:start + 20000] = zc[np.argmin(W[start:start + 20000] @ Z.T, axis=1)]
    return out


def load():
    recovery = json.loads((DATA / "recovery.json").read_text())
    today = next(b for b in recovery["by_beta"] if b["beta"] == float(BETA))["splits"]
    return contours(front_normalised()), today


# ----- tracing -----

def unit_to_weights(x, y):
    """Unit triangle, side 1: congestion (0.5, 0), cost (0, h), revenue (1, h)."""
    w_cong = 1 - y / SQRT3_2
    w_rev = x - 0.5 * w_cong
    W = np.column_stack([1 - w_cong - w_rev, w_cong, w_rev])
    # Outside the triangle, use the weights at the nearest edge, so every band carries straight
    # on past the edge and its traced outline sits in the clipped margin, not on the edge.
    W = np.maximum(W, 0.0)
    return W / W.sum(axis=1, keepdims=True)


def march(mask):
    """Closed contour loops of a boolean grid, as lists of (row, col) at edge midpoints.

    The grid's border must be False so every loop closes. Saddle cells are split so the corner
    that is inside on the top left stays separate.
    """
    tl, tr = mask[:-1, :-1], mask[:-1, 1:]
    bl, br = mask[1:, :-1], mask[1:, 1:]
    rows, cols = np.nonzero((tl != tr) | (tr != br) | (br != bl) | (bl != tl))
    neighbours = {}

    def link(a, b):
        neighbours.setdefault(a, []).append(b)
        neighbours.setdefault(b, []).append(a)

    for i, j in zip(rows.tolist(), cols.tolist()):
        a, b, c, d = mask[i, j], mask[i, j + 1], mask[i + 1, j + 1], mask[i + 1, j]
        top, right = (2 * i, 2 * j + 1), (2 * i + 1, 2 * j + 2)
        bottom, left = (2 * i + 2, 2 * j + 1), (2 * i + 1, 2 * j)
        crossed = [e for e, flip in ((top, a != b), (right, b != c), (bottom, c != d),
                                     (left, d != a)) if flip]
        if len(crossed) == 2:
            link(*crossed)
        elif len(crossed) == 4:
            if a:
                link(top, left)
                link(bottom, right)
            else:
                link(top, right)
                link(bottom, left)
    loops, seen = [], set()
    for start in neighbours:
        if start in seen:
            continue
        loop, prev, cur = [start], None, start
        seen.add(start)
        while True:
            nxt = next((n for n in neighbours[cur] if n != prev and n not in seen), None)
            if nxt is None:
                break
            loop.append(nxt)
            seen.add(nxt)
            prev, cur = cur, nxt
        if len(loop) > 3:
            loops.append(np.array(loop, dtype=float) / 2)
    return loops


def douglas_peucker(points, tol):
    if len(points) < 3:
        return points
    a, b = points[0], points[-1]
    ab = b - a
    norm = np.hypot(*ab)
    if norm == 0:
        d = np.hypot(*(points - a).T)
    else:
        d = np.abs(ab[0] * (points[:, 1] - a[1]) - ab[1] * (points[:, 0] - a[0])) / norm
    k = int(np.argmax(d))
    if d[k] <= tol:
        return np.array([a, b])
    return np.vstack([douglas_peucker(points[:k + 1], tol)[:-1], douglas_peucker(points[k:], tol)])


def simplify_loop(loop, tol):
    """Douglas-Peucker on a closed loop, split at its two farthest-apart points."""
    far = int(np.argmax(np.hypot(*(loop - loop[0]).T)))
    first = douglas_peucker(np.vstack([loop[:far + 1]]), tol)
    second = douglas_peucker(np.vstack([loop[far:], loop[:1]]), tol)
    return np.vstack([first[:-1], second[:-1]])


def densify(loop, longest):
    """Split every segment longer than `longest`. Chaikin cuts a quarter of each neighbouring
    segment, so without this a long straight run would have its corners cut far inwards."""
    out = []
    for a, b in zip(loop, np.roll(loop, -1, axis=0)):
        n = max(1, int(np.ceil(np.hypot(*(b - a)) / longest)))
        out.extend(a + (b - a) * t for t in np.arange(n) / n)
    return np.array(out)


def chaikin(loop, rounds):
    for _ in range(rounds):
        nxt = np.roll(loop, -1, axis=0)
        loop = np.empty((2 * len(loop), 2))
        loop[0::2] = 0.75 * np.roll(nxt, 1, axis=0) + 0.25 * nxt
        loop[1::2] = 0.25 * np.roll(nxt, 1, axis=0) + 0.75 * nxt
    return loop


def contours(Z, grid=GRID):
    """For each band k from 1 up, the loops bounding the region at band k or darker, in unit
    triangle coordinates. Band 0 is the whole triangle and needs none."""
    step = 1.0 / grid
    xs = np.arange(-PAD, 1 + PAD + step, step)
    ys = np.arange(-PAD, SQRT3_2 + PAD + step, step)
    X, Y = np.meshgrid(xs, ys)
    band = band_of_winner(Z, unit_to_weights(X.ravel(), Y.ravel())).reshape(X.shape)
    out = {}
    for k in range(1, BANDS):
        mask = band >= k
        mask[0, :] = mask[-1, :] = mask[:, 0] = mask[:, -1] = False
        loops = []
        for loop in march(mask):
            unit = np.column_stack([xs[0] + loop[:, 1] * step, ys[0] + loop[:, 0] * step])
            unit = simplify_loop(unit, SIMPLIFY)
            if len(unit) >= 3:
                smooth = chaikin(densify(unit, SEGMENT), SMOOTH)
                # Drop the collinear points densifying left on straight runs: 0.03 px on the tile.
                loops.append(simplify_loop(smooth, SIMPLIFY / 4))
        out[k] = loops
    return out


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

    def from_unit(self, pts):
        side = self.R[0] - self.L[0]
        return np.column_stack([self.L[0] + pts[:, 0] * side, self.T[1] + pts[:, 1] * side])

    def outline(self):
        return " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in (self.T, self.R, self.L))


def band_paths(tri, loops_by_band):
    """Band 0 is the whole triangle; band k is the region at band k or darker, as one path
    with even-odd fill so holes stay open. Drawn in order, each covers the one below."""
    paths = {0: "M" + "L".join(f"{p[0]:.2f} {p[1]:.2f}" for p in (tri.T, tri.R, tri.L)) + "Z"}
    for k, loops in loops_by_band.items():
        paths[k] = "".join(
            "M" + "L".join(f"{x:.2f} {y:.2f}" for x, y in tri.from_unit(loop)) + "Z"
            for loop in loops)
    return paths


def band_group(paths):
    return "".join(f'  <path class="b{k}" fill-rule="evenodd" d="{d}"/>\n'
                   for k, d in sorted(paths.items()) if d)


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
           stroke-linejoin: round; stroke-dasharray: 1; stroke-dashoffset: 0;
           animation: draw 1.6s .4s ease-out both; }}
  .dot {{ fill: {oxblood}; }}
  .lab {{ font-family: {mono}; font-size: {font}px; letter-spacing: .08em; fill: {ink2}; }}
  .lab.strong {{ fill: {ink}; }}
  .note {{ font-family: {mono}; font-size: {small}px; fill: {ink2}; }}
  .key {{ stroke: {ink2}; stroke-opacity: .35; stroke-width: 1; }}
  @keyframes draw {{ from {{ stroke-dashoffset: 1; }} to {{ stroke-dashoffset: 0; }} }}
  @media (prefers-reduced-motion: reduce) {{ .today {{ animation: none; }} }}
"""


def style(c, edge, line, font, small):
    bands = "\n  ".join(f".b{k} {{ fill: {c[f'b{k}']}; }}" for k in range(BANDS))
    return STYLE.format(bands=bands, edge=edge, line=line, font=font, small=small, mono=MONO, **c)


def tile(c, data, title_id="moo-t"):
    loops, today = data
    w, h = 210, 230
    tri = Triangle(105, 40, 172)
    paths = band_paths(tri, loops)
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
{band_group(paths)}</g>
<polygon class="edge" points="{tri.outline()}"/>
<polyline class="today" pathLength="1" points="{line}"/>
<circle class="dot" cx="{end[0]:.2f}" cy="{end[1]:.2f}" r="2.4"/>
<text class="lab" x="{tri.T[0]:.1f}" y="{tri.T[1] - 9:.1f}" text-anchor="middle">CONGESTION</text>
<text class="lab" x="{tri.L[0] - 2:.1f}" y="{by + 15:.1f}" text-anchor="start">COST</text>
<text class="lab" x="{tri.R[0] + 2:.1f}" y="{by + 15:.1f}" text-anchor="end">REVENUE</text>
<text class="lab strong" x="{end[0] + 6:.1f}" y="{end[1] + 3:.1f}">today</text>
</svg>
"""


def gallery(c, data, title_id="moo-g"):
    """Spec sheet version, 320 wide, for a display width of 280 to 320 pixels. At 280 the 11px
    notes render at 9.6px."""
    loops, today = data
    w, h = 320, 384
    tri = Triangle(132, 46, 232)
    paths = band_paths(tri, loops)
    line, pts = today_line(tri, today)
    end = pts[0]
    by = tri.L[1]
    lx, ly, total = 16, 312, 288
    sw = total / BANDS
    legend = "".join(
        f'<rect class="b{k} key" x="{lx + k * sw:.1f}" y="{ly}" width="{sw - 2:.1f}" height="14" rx="2"/>'
        for k in range(BANDS))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="{title_id}">
<title id="{title_id}">Ternary preference map. Each point inside the triangle is a weighting of cost of ownership, congestion and bid revenue that sums to one. Shading shows which policy on the front that weighting picks, from fewest added vehicles, lightest, to most, darkest. The shading runs in rough horizontal bands, so the weight on congestion decides the pick and the split between cost and revenue matters much less. The red line marks the weightings under which today's policy comes closest to optimal, at a congestion weight of about 0.62 to 0.65. A legend of the six shades sits below. BPR exponent 4, the conventional value. Objectives scaled min-max over the front.</title>
<defs>
  <linearGradient id="bench" x1="0" y1="0" x2="0.6" y2="1"><stop class="s1" offset="0"/><stop class="s2" offset="1"/></linearGradient>
  <clipPath id="tri-clip"><polygon points="{tri.outline()}"/></clipPath>
</defs>
<style>{style(c, 1.25, 3, 12, 11)}</style>
<rect class="bg" width="{w}" height="{h}"/>
<g clip-path="url(#tri-clip)">
{band_group(paths)}</g>
<polygon class="edge" points="{tri.outline()}"/>
<polyline class="today" pathLength="1" points="{line}"/>
<circle class="dot" cx="{end[0]:.2f}" cy="{end[1]:.2f}" r="4"/>
<text class="lab" x="{tri.T[0]:.1f}" y="{tri.T[1] - 12:.1f}" text-anchor="middle">CONGESTION</text>
<text class="lab" x="{tri.L[0]:.1f}" y="{by + 20:.1f}" text-anchor="start">COST</text>
<text class="lab" x="{tri.R[0]:.1f}" y="{by + 20:.1f}" text-anchor="end">REVENUE</text>
<text class="lab strong" x="{end[0] + 10:.1f}" y="{end[1] + 4:.1f}">today</text>
<text class="note" x="{end[0] + 30:.1f}" y="{end[1] + 22:.1f}">closest to</text>
<text class="note" x="{end[0] + 30:.1f}" y="{end[1] + 36:.1f}">optimal here,</text>
<text class="note" x="{end[0] + 30:.1f}" y="{end[1] + 50:.1f}">never exactly</text>
<text class="note" x="{lx}" y="{ly - 7}">Policy picked</text>
{legend}
<text class="note" x="{lx}" y="{ly + 29}">fewest added vehicles</text>
<text class="note" x="{lx + total - 2:.1f}" y="{ly + 29}" text-anchor="end">most</text>
<text class="note" x="{lx}" y="{ly + 52}">BPR exponent 4: convention, not estimate</text>
<text class="note" x="{lx}" y="{ly + 66}">min-max over the front, central estimates</text>
</svg>
"""


CLASSES = ("bg", "s1", "s2", "edge", "today", "dot", "lab", "strong", "note", "key",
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
