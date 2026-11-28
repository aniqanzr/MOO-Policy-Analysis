"""Stage 11. The NSGA-II front and the full sampled cloud, every point tagged.

Run it:

    python -m src.optimise.front

Brief 5.1: sample the feasible space densely and keep the whole cloud, because the cloud is the
product. Every sampled policy gets exactly one tag:

    front                 non-dominated among the policies that meet every constraint
    dominated             meets every constraint, and some feasible policy is at least as good on
                          all three objectives and better on one. A failed policy
    constraint-excluded   breaks a constraint. Ruled out by a value judgement, not failed

The two non-front tags are never merged (CLAUDE.md). A constraint-excluded point also records
whether it would be non-dominated with the constraints lifted, so the UI can show what the
judgement costs.

The front itself comes from NSGA-II with the constraint enforced, not from the sample: stage 5
found the non-dominated points of a random sample scatter off the front and read as an extra
dimension (decision log, 2026-09-24). A second run with the constraint lifted gives the front
the judgement removes.

Stage 8, the collinearity check on fitted values, is folded in here (user's decision,
2026-11-28): the front's local dimension is measured on this front with stage 5's method and
thresholds.
"""

from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass

import numpy as np
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.core.problem import Problem
from pymoo.optimize import minimize
from pymoo.util.nds.non_dominated_sorting import NonDominatedSorting

from src.model.coe import COEModel, build
from src.optimise.collinearity import local_dimension

POPULATION = 200
GENERATIONS = 300
CLOUD = 4096
SEED = 0
# Stage 5's thresholds on the median local s2/s1 ratio (tests/test_collinearity.py).
CURVE_BELOW = 0.10
SURFACE_ABOVE = 0.15

FRONT, DOMINATED, EXCLUDED = "front", "dominated", "constraint-excluded"


class COEProblem(Problem):
    def __init__(self, model: COEModel, constrained: bool = True):
        bounds = model.bounds()
        n_ieq = 1 if constrained else 0
        super().__init__(n_var=3, n_obj=3, n_ieq_constr=n_ieq,
                         xl=bounds[:, 0], xu=bounds[:, 1])
        self.model = model
        self.constrained = constrained

    def _evaluate(self, X, out, *args, **kwargs):
        out["F"] = self.model.evaluate(X)
        if self.constrained:
            out["G"] = self.model.constraints(X)


def nsga(model, constrained=True, pop=POPULATION, generations=GENERATIONS, seed=SEED):
    """Non-dominated decision vectors and objectives from one NSGA-II run."""
    result = minimize(COEProblem(model, constrained), NSGA2(pop_size=pop),
                      ("n_gen", generations), seed=seed, verbose=False)
    X, F = np.atleast_2d(result.X), np.atleast_2d(result.F)
    keep = NonDominatedSorting().do(F, only_non_dominated_front=True)
    X, F = X[keep], F[keep]
    order = np.argsort(F[:, 1])   # along the front by congestion, least first
    X, F = X[order], F[order]
    # Drop exact duplicates, which NSGA-II keeps at the bounds.
    _, unique = np.unique(np.round(F, 9), axis=0, return_index=True)
    unique = np.sort(unique)
    return X[unique], F[unique]


def sample(model, n=CLOUD, seed=SEED):
    rng = np.random.default_rng(seed)
    bounds = model.bounds()
    return bounds[:, 0] + rng.random((n, 3)) * (bounds[:, 1] - bounds[:, 0])


def dominated_by_any(F, reference, tol=1e-9):
    """For each row of F, whether some row of reference dominates it."""
    out = np.zeros(len(F), dtype=bool)
    for start in range(0, len(F), 512):
        block = F[start:start + 512, None, :]
        le = np.all(reference[None, :, :] <= block + tol, axis=2)
        lt = np.any(reference[None, :, :] < block - tol, axis=2)
        out[start:start + 512] = np.any(le & lt, axis=1)
    return out


@dataclass
class Cloud:
    X: np.ndarray
    F: np.ndarray
    tag: np.ndarray                 # FRONT, DOMINATED or EXCLUDED
    unconstrained_front: np.ndarray  # for excluded points: non-dominated with constraints lifted

    def count(self, tag):
        return int(np.sum(self.tag == tag))


def tag_cloud(model, X, front_F, unconstrained_F):
    F = model.evaluate(X)
    feasible = model.feasible(X)
    tag = np.full(len(X), DOMINATED, dtype=object)
    tag[~feasible] = EXCLUDED

    feasible_F = np.vstack([front_F, F[feasible]])
    beaten = dominated_by_any(F, feasible_F)
    tag[feasible & ~beaten] = FRONT

    everything = np.vstack([front_F, unconstrained_F, F])
    unconstrained = ~dominated_by_any(F, everything) & ~feasible
    return Cloud(X, F, tag, unconstrained)


@dataclass
class Result:
    model: COEModel
    front_X: np.ndarray
    front_F: np.ndarray
    unconstrained_X: np.ndarray
    unconstrained_F: np.ndarray
    cloud: Cloud
    current_X: np.ndarray
    current_F: np.ndarray
    current_dominated: bool
    dimension: tuple        # local s2/s1, s3/s1, n on the NSGA-II front, stage 5's measure
    dimension_union: tuple  # the same on the union front used downstream
    seconds: float


def run(model=None, generations=GENERATIONS, seed=SEED, cloud=CLOUD):
    model = model or build()
    start = time.perf_counter()
    nsga_X, nsga_F = nsga(model, True, generations=generations, seed=seed)
    free_X, free_F = nsga(model, False, generations=generations, seed=seed)
    sampled = tag_cloud(model, sample(model, cloud, seed), nsga_F, free_F)
    # The front used downstream is everything non-dominated that was found: the NSGA-II front
    # plus sampled feasible points it does not dominate. The growth allowance is floored and the
    # injection allocation rounded, so near-ties between neighbouring policies are common and a
    # population of 200 misses some of them.
    on_front = sampled.tag == FRONT
    front_X, front_F = union_front(np.vstack([nsga_X, sampled.X[on_front]]),
                                   np.vstack([nsga_F, sampled.F[on_front]]))
    current_X = model.current_policy()
    current_F = model.evaluate(current_X)[0]
    feasible_F = np.vstack([front_F, sampled.F[sampled.tag != EXCLUDED]])
    current_dominated = bool(dominated_by_any(current_F[None, :], feasible_F)[0])
    seconds = time.perf_counter() - start
    return Result(model, front_X, front_F, free_X, free_F, sampled, current_X, current_F,
                  current_dominated, local_dimension(nsga_F), local_dimension(front_F), seconds)


def union_front(X, F):
    keep = NonDominatedSorting().do(F, only_non_dominated_front=True)
    X, F = X[keep], F[keep]
    order = np.argsort(F[:, 1])
    return X[order], F[order]


def reading(ratio):
    if ratio < CURVE_BELOW:
        return "curve"
    if ratio > SURFACE_ABOVE:
        return "surface"
    return "between the thresholds"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--variant", action="store_true",
                        help="O1 and O3 over all five categories instead of A, B and C")
    args = parser.parse_args(argv)
    model = build()
    if args.variant:
        from src.model.coe import load_config
        model = build(categories=tuple(load_config()["objectives"]["categories_variant"]))
    r = run(model)
    s2, s3, n = r.dimension
    u2, u3, un = r.dimension_union
    c = r.cloud
    print(f"\nO1 and O3 over {', '.join(model.settings.categories)}; "
          f"elasticities {model.settings.source}; beta {model.settings.beta:g}")
    print(f"NSGA-II {POPULATION} x {GENERATIONS}, seed {SEED}: {n} front points "
          f"with the constraint, {len(r.unconstrained_F)} without. {r.seconds:.1f} s in all.")
    print(f"Front dimension on the NSGA-II front, stage 5's measure: median local s2/s1 "
          f"{s2:.3f}, s3/s1 {s3:.3f}: {reading(s2)}")
    print(f"On the union front of {un} points used downstream: s2/s1 {u2:.3f}, "
          f"s3/s1 {u3:.3f}: {reading(u2)}")
    print(f"Cloud of {len(c.tag)}: {c.count(FRONT)} front, {c.count(DOMINATED)} dominated, "
          f"{c.count(EXCLUDED)} constraint-excluded, of which "
          f"{int(c.unconstrained_front.sum())} non-dominated with the constraint lifted.")
    print("\nAlong the front, least congestion first (every 25th point):")
    print(f"{'g_ab':>8}{'g_c':>8}{'inject':>8}{'O1 $':>10}{'O2':>8}{'O3 $m/q':>10}")
    for x, f in list(zip(r.front_X, r.front_F))[::25]:
        print(f"{x[0]:>8.4f}{x[1]:>8.4f}{x[2]:>8.0f}{f[0]:>10,.0f}{f[1]:>8.4f}{-f[2] / 1e6:>10,.1f}")
    x, f = r.current_X, r.current_F
    print(f"\nCurrent policy {x[0]:.4f} {x[1]:.4f} {x[2]:.0f}: O1 {f[0]:,.0f}  O2 {f[1]:.4f}  "
          f"O3 {-f[2] / 1e6:,.1f}. Dominated: {r.current_dominated}")
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
