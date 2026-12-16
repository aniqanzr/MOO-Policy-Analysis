"""Stages 10 to 13 of docs/BUILD_SEQUENCE.md. The model on fitted values, the front, the weight
map and the recovered congestion weight.

These pin what the stages found on 2026-11-28, so a change to the model, the fits or the data that
moves a result shows up here. Measured values are in the decision log.
"""

import numpy as np
import pytest

from src.model.coe import build
from src.optimise import front as fr
from src.optimise import recovery as rc
from src.optimise import simplex as sx


@pytest.fixture(scope="module")
def model():
    return build()


@pytest.fixture(scope="module")
def result(model):
    return fr.run(model)


@pytest.fixture(scope="module")
def recoveries(result):
    return {r.beta: r for r in rc.recover_all(result, betas=(1.0, 4.0, 10.0))[1]}


# ----- stage 10 -----

def test_elasticities_are_the_fitted_cell(model):
    """W1 S2, re-estimated from committed data, the user's choice of 2026-11-28."""
    b = model.settings.elasticity
    assert b["A"] == pytest.approx(-0.412, abs=5e-4)
    assert b["B"] == pytest.approx(-0.472, abs=5e-4)
    assert all(-1 < v < 0 for v in b.values())


def test_current_policy_reproduces_the_reference_quarter(model):
    x = model.current_policy()
    quota = model.quota(x)
    premium = model.premium(quota)
    for c in model.reference.quota:
        assert quota[c][0] == model.reference.quota[c]
        assert premium[c][0] == pytest.approx(model.reference.premium[c])
    assert model.evaluate(x)[0, 1] == pytest.approx(1.0)


def test_cost_times_quota_is_revenue(model):
    X = fr.sample(model, 64)
    F = model.evaluate(X)
    quota = model.quota(X)
    volume = sum(quota[c] for c in model.settings.categories)
    np.testing.assert_allclose(F[:, 0] * volume, -F[:, 2], rtol=1e-9)


def test_floor_on_category_c_is_a_constraint_not_a_bound(model):
    assert model.bounds()[1, 0] == 0.0
    below = np.array([[0.0, 0.001, 0.0]])
    at = np.array([[0.0, 0.0025, 0.0]])
    assert not model.feasible(below)[0]
    assert model.feasible(at)[0]


# ----- stage 11 -----

def test_tags_are_exclusive_and_excluded_points_are_never_called_dominated(result):
    c = result.cloud
    assert set(np.unique(c.tag)) <= {fr.FRONT, fr.DOMINATED, fr.EXCLUDED}
    excluded = c.tag == fr.EXCLUDED
    assert np.array_equal(excluded, ~result.model.feasible(c.X))
    assert c.count(fr.EXCLUDED) > 0 and c.count(fr.DOMINATED) > 0
    assert not np.any(c.unconstrained_front & ~excluded)


def test_front_is_a_curve_on_fitted_values(result):
    """Stage 8 folded into stage 11. Stage 5's measure and thresholds."""
    assert result.dimension[0] < fr.CURVE_BELOW
    assert result.dimension_union[0] < fr.CURVE_BELOW


def test_counting_all_five_categories_gives_a_surface_by_composition():
    variant = fr.run(build(categories=("A", "B", "C", "D", "E")))
    assert variant.dimension[0] > fr.SURFACE_ABOVE
    assert not variant.current_dominated


def test_current_policy_is_dominated_narrowly(result, recoveries):
    """Off the front, by about 1 percent on cost and revenue at the same congestion."""
    assert result.current_dominated
    gap = recoveries[4.0].equal_congestion_gap
    assert 0.5 < gap["O1 lower by, %"] < 1.5
    assert 0.5 < gap["O3 higher by, %"] < 1.5


def test_beta_does_not_change_the_front(result):
    """O2 is monotone in road load for any beta, so the same policies stay non-dominated."""
    model = result.model
    for beta in (1.0, 10.0):
        other = model.__class__(model.reference, model.settings.with_(beta=beta),
                                model.allocation)
        F = other.evaluate(result.front_X)
        assert not np.any(fr.dominated_by_any(F, F))


# ----- stage 12 -----

def test_unsupported_points_are_shallow(result):
    """Most of the front wins under no weights, and none sits far inside the hull."""
    Z = sx.normalise(result.front_F)
    depth = [rc.smallest_shortfall(Z, Z[i])[1] for i in range(len(Z))]
    assert max(depth) < 0.01
    m = sx.build_map(result.front_F)
    assert (~m.supported).sum() > len(Z) / 2


def test_map_is_not_cleanly_banded(result):
    """Option 3 expected one winner per congestion weight. Under min-max it is not so."""
    m = sx.build_map(result.front_F)
    assert m.max_winners_in_row > 1
    assert m.band_rows_one_winner < m.band_rows


# ----- stage 13 -----

def test_recovered_ratio_rises_with_beta(recoveries):
    lows = [recoveries[b].ratio_across_splits[0] for b in (1.0, 4.0, 10.0)]
    assert lows == sorted(lows)


def test_recovered_ratio_at_the_conventional_beta(recoveries):
    lo, hi = recoveries[4.0].ratio_across_splits
    assert lo == pytest.approx(1.60, abs=0.05)
    assert hi == pytest.approx(1.89, abs=0.05)
    assert recoveries[4.0].shortfall == pytest.approx(0.0092, abs=0.002)


# ----- F-09 -----

def test_ratio_depends_on_the_growth_bound_but_stays_above_one():
    """F-09: the bound on g_ab and g_c moves the ratio's size, not its side of 1, from 1 to 5%."""
    from src.model.placeholder_objectives import injection_range

    ratios = {}
    for upper in (0.01, 0.05):
        model = build(bounds=((0.0, upper), (0.0, upper), injection_range()))
        ratios[upper] = rc.recover(fr.run(model), 4.0).ratio_across_splits
    assert ratios[0.01][0] == pytest.approx(1.14, abs=0.05)
    assert ratios[0.05][1] == pytest.approx(2.67, abs=0.1)
    assert min(ratios[0.01]) > 1
