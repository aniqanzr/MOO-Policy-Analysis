"""The portfolio SVGs are generated from web/data and carry only namespaced names."""

import re

from src.export import ternary_svg as ts


def test_svgs_are_namespaced_and_draw_every_band():
    data = ts.load()
    svg = ts.namespace(ts.tile(ts.var_colours(), data), "t")
    classes = {c for group in re.findall(r'class="([^"]+)"', svg) for c in group.split()}
    assert classes and all(c.startswith("moo-") for c in classes)
    assert 'id="moo-t-bench"' in svg and "url(#bench)" not in svg
    assert all(f"moo-b{k}" in classes for k in range(ts.BANDS))


def test_today_line_is_the_stage_13_recovery():
    W, band, today, step = ts.load()
    assert len(today) == 21
    assert all(0.6 < s["w_congestion"] < 0.67 for s in today)
