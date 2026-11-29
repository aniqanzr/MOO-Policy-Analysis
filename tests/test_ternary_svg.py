"""The portfolio SVGs are generated from web/data, agree with the committed weight map, and
carry only namespaced names."""

import json
import re

import numpy as np

from src.export import figures_svg as fs
from src.export import ternary_svg as ts


def test_recomputed_winners_match_the_committed_map():
    """The fine grid is recomputed from front.json. On the 0.01 grid it must equal simplex.json."""
    Z = ts.front_normalised()
    simplex = json.loads((ts.DATA / "simplex.json").read_text())
    W = np.array(simplex["weights"])
    winner = np.array(simplex["winner_by_beta"][ts.BETA])
    committed = np.minimum((Z[winner, 1] * ts.BANDS).astype(int), ts.BANDS - 1)
    assert np.array_equal(ts.band_of_winner(Z, W), committed)


def test_every_darker_band_is_traced_as_closed_smooth_loops():
    loops, today = ts.load()
    assert sorted(loops) == list(range(1, ts.BANDS))
    for band in loops.values():
        assert band and all(len(loop) >= 8 for loop in band)
    assert len(today) == 21 and all(0.6 < s["w_congestion"] < 0.67 for s in today)


def test_tile_keeps_its_contract():
    svg = ts.namespace(ts.tile(ts.var_colours(), ts.load()), "t")
    assert 'viewBox="0 0 210 230"' in svg and "<title" in svg
    classes = {c for group in re.findall(r'class="([^"]+)"', svg) for c in group.split()}
    assert classes and all(c.startswith("moo-") for c in classes)
    assert all(f"moo-b{k}" in classes for k in range(ts.BANDS))
    assert "var(--steel1, #CDD2D5)" in svg and "url(#bench)" not in svg
    assert "animation: moo-draw 1.6s" in svg and "prefers-reduced-motion" in svg


def test_gallery_figures_are_sized_for_the_spec_sheet():
    """320 wide, so at a 280 px display the smallest 11 unit text renders at 9.6 px."""
    svgs = [ts.namespace(ts.gallery(ts.colours("light"), ts.load()), "g")]
    svgs += [build(ts.PALETTE["dark"]).svg(name[-3:]) for name, build in fs.FIGURES.items()]
    for svg in svgs:
        assert re.search(r'viewBox="0 0 320 \d+"', svg)
        sizes = [float(v) for v in re.findall(r"font-size: ([\d.]+)px", svg)]
        assert sizes and min(sizes) * 280 / 320 >= 9.5
