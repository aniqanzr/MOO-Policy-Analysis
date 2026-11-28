"""Stage 14. The committed sweep reproduces, and its verdicts follow the declared rules.

The full sweep takes minutes, so the tests re-run two configurations against the committed CSV and
check the reading rules on the CSV itself.
"""

import pytest

from src.optimise import sensitivity as sens


@pytest.fixture(scope="module")
def rows():
    return sens.read()


def test_sweep_is_complete(rows):
    assert len(sens.fronts(rows)) == 64
    assert len(rows) == 64 * len(sens.OFFSETS) * 8


@pytest.mark.parametrize("setting,pcu,years", [
    (sens.CENTRAL, 2.0, 5.0),
    (("W3", "S3", "point"), 3.0, 10.0),
])
def test_committed_rows_reproduce(rows, setting, pcu, years):
    _, fresh = sens.run_configuration(setting, pcu, years, betas=(4.0,), offsets=(0.0,))
    new = fresh[0]
    old = next(r for r in rows if (r["window"], r["specification"], r["end"]) == setting
               and r["pcu_C"] == pcu and r["years"] == years and r["beta"] == 4.0
               and r["offset"] == 0.0)
    for key in ("s2_nsga", "r_low", "r_high", "shortfall_low"):
        assert new[key] == pytest.approx(old[key], abs=1e-5)
    assert new["current_dominated"] == old["current_dominated"]


def test_offset_and_beta_do_not_change_dominance(rows):
    """Both are monotone in road load, so every row of one front agrees."""
    for f in sens.fronts(rows):
        same = [r for r in rows if all(r[k] == f[k] for k in
                                       ("window", "specification", "end", "pcu_C", "years"))]
        assert len({r["current_dominated"] for r in same}) == 1


def test_control_is_not_counted_in_the_shape_verdict(rows):
    _, counted, _, _ = sens.shape_verdict(rows)
    assert all(f["pcu_C"] != sens.CONTROL_PCU for f in counted)
    assert len(counted) == 48
