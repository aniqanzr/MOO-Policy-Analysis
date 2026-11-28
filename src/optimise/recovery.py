"""Stage 13. Locate the current policy and read off the congestion weight it implies.

Run it:

    python -m src.optimise.recovery

Brief 5.3 as amended: on a curve, cost and revenue weights cannot be separated, so the query
recovers one number, the weight on congestion against cost and revenue together,

    r = w_congestion / (w_cost + w_revenue)

and reports it as a function of the BPR exponent beta, not as a band over an assumed range. The
conventional 4 is marked as convention.

How a policy that may be off the front is read. For each weight vector w, the policy's shortfall
is how much worse its weighted score is than the best front point's, in normalised units:

    shortfall(w) = w . z_policy - min_j w . z_j

The recovered region is the set of weight vectors where that shortfall is smallest. If the policy
is on the front and supported, its smallest shortfall is zero and the region is exactly the
weights under which it is optimal, which is the brief's query. If it is dominated, no weight makes
it optimal, its smallest shortfall is positive and is reported as how far off the front it is, and
the region is the value systems under which it comes closest. One method for both cases, and no
front point has to be picked to stand in for the policy.

The alternative was to replace a dominated policy by a front point, the nearest one that dominates
it, and read that point's region. Not taken: the choice of stand-in sets the answer, and on this
front most points are unsupported and have no region at all.

Normalisation: min-max over the front, from `src/optimise/simplex.py`. The ratio depends on it.

Beta and the front. O2 = (x_h / x_0)^beta is monotone in road load for any beta > 0, so changing
beta cannot change which policies are non-dominated. The front is found once and re-scored at
each beta. Its normalised shape, and so the ratio, does change.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass

import numpy as np
from scipy.optimize import linprog

from src.optimise import simplex as sx
from src.optimise.front import Result, run
from src.optimise.front import dominated_by_any

# Values of beta the output is shown at. A display range, not an assumed range for beta: nothing
# is averaged over it, and every value is reported. 4 is the conventional value.
BETAS = (1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0)
CONVENTIONAL_BETA = 4.0
TOLERANCE = 1e-9   # slack on the smallest shortfall when tracing the region


def smallest_shortfall(Z, z):
    """Weight vector minimising z's shortfall against the front Z, and that shortfall."""
    n = len(Z)
    A = np.hstack([z[None, :] - Z, -np.ones((n, 1))])
    result = linprog([0, 0, 0, 1], A_ub=A, b_ub=np.zeros(n), A_eq=[[1, 1, 1, 0]], b_eq=[1.0],
                     bounds=[(0, 1)] * 3 + [(None, None)], method="highs")
    return result.x[:3], float(result.fun)


def congestion_weight_range(Z, z, shortfall, tol=TOLERANCE):
    """Smallest and largest w_congestion with shortfall at most the minimum plus tol."""
    n = len(Z)
    A = z[None, :] - Z
    b = np.full(n, shortfall + tol)
    out = []
    for sense in (1, -1):
        result = linprog([0, sense, 0], A_ub=A, b_ub=b, A_eq=[[1, 1, 1]], b_eq=[1.0],
                         bounds=[(0, 1)] * 3, method="highs")
        out.append(float(result.x[1]))
    return min(out), max(out)


SPLITS = np.linspace(0.0, 1.0, 21)   # w_cost / (w_cost + w_revenue)


def by_split(Z, z, splits=SPLITS):
    """For each fixed split of the non-congestion weight between cost and revenue, the
    congestion weight with the smallest shortfall, and that shortfall.

    Option 3 says the split cannot be recovered. This holds it fixed at every value and reports
    what the congestion weight does, so the ratio is shown across splits, not at one.
    """
    n = len(Z)
    A = np.hstack([z[None, :] - Z, -np.ones((n, 1))])
    out = []
    for share in splits:
        # w_cost (1 - share) - share w_revenue = 0
        result = linprog([0, 0, 0, 1], A_ub=A, b_ub=np.zeros(n),
                         A_eq=[[1, 1, 1, 0], [1 - share, 0, -share, 0]], b_eq=[1.0, 0.0],
                         bounds=[(0, 1)] * 3 + [(None, None)], method="highs")
        out.append((float(share), float(result.x[1]), float(result.fun)))
    return out


def ratio(w2):
    return np.inf if w2 >= 1 else w2 / (1 - w2)


@dataclass
class Recovery:
    beta: float
    dominated: bool
    shortfall: float          # in normalised units, share of the front's range
    w_best: np.ndarray
    w2_range: tuple
    ratio_range: tuple
    equal_congestion_gap: dict  # front point nearest the policy's O2: % better on O1 and O3
    splits: list               # (cost share of non-congestion weight, w_congestion, shortfall)

    @property
    def ratio_across_splits(self):
        r = [ratio(w2) for _, w2, _ in self.splits]
        return min(r), max(r)

    @property
    def shortfall_across_splits(self):
        s = [v for _, _, v in self.splits]
        return min(s), max(s)


def recover(result: Result, beta: float, **overrides) -> Recovery:
    """Re-score the front at this beta, and any setting that cannot change the front."""
    model = result.model
    rescored = model.__class__(model.reference, model.settings.with_(beta=beta, **overrides),
                               model.allocation)
    F = rescored.evaluate(result.front_X)
    f = rescored.evaluate(result.current_X)[0]
    Z = sx.normalise(F)
    z = sx.normalise(f[None, :], F)[0]
    w, s = smallest_shortfall(Z, z)
    lo, hi = congestion_weight_range(Z, z, s)
    nearest = int(np.argmin(np.abs(F[:, 1] - f[1])))
    gap = {
        "O2 of that front point vs policy, %": 100 * (F[nearest, 1] / f[1] - 1),
        "O1 lower by, %": 100 * (1 - F[nearest, 0] / f[0]),
        "O3 higher by, %": 100 * (F[nearest, 2] / f[2] - 1),
    }
    return Recovery(beta, bool(dominated_by_any(f[None, :], F)[0]), s, w, (lo, hi),
                    (ratio(lo), ratio(hi)), gap, by_split(Z, z))


def recover_all(result=None, betas=BETAS):
    result = result or run()
    return result, [recover(result, b) for b in betas]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.parse_args(argv)
    result, rows = recover_all()
    x = result.current_X
    print(f"\nCurrent policy: g_ab {x[0]:.4f}, g_c {x[1]:.4f}, injection {x[2]:.0f} a quarter. "
          f"Normalisation: {sx.NORMALISATION}.")
    print("\nr = w_congestion / (w_cost + w_revenue). Shortfall in shares of the front's range.")
    print(f"{'beta':>6}{'dominated':>11}{'r at every split':>20}{'shortfall':>18}"
          f"{'best split: cost share':>24}{'r':>7}{'shortfall':>11}")
    for r in rows:
        mark = "  convention" if r.beta == CONVENTIONAL_BETA else ""
        lo, hi = r.ratio_across_splits
        slo, shi = r.shortfall_across_splits
        cost_share = r.w_best[0] / max(r.w_best[0] + r.w_best[2], 1e-12)
        print(f"{r.beta:>6g}{str(r.dominated):>11}{f'{lo:.2f} to {hi:.2f}':>20}"
              f"{f'{slo:.4f} to {shi:.4f}':>18}{cost_share:>24.2f}"
              f"{r.ratio_range[0]:>7.2f}{r.shortfall:>11.4f}{mark}")
    g = next(r for r in rows if r.beta == CONVENTIONAL_BETA).equal_congestion_gap
    print("\nAt beta 4, the front point nearest the policy in congestion: "
          + "; ".join(f"{k} {v:.2f}" for k, v in g.items()))
    print("\nBy era: not run. Committed primary sources give only the regime in force from"
          " February 2018 (A-24), which is the current policy.")
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
