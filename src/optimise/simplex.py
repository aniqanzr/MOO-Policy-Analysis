"""Stage 12. The weight simplex map: which front policy each value system picks.

Run it:

    python -m src.optimise.simplex

Brief 5.2. Normalise the three objectives on the front, sample the weight triangle on a grid,
and for each weight vector record which front point minimises the weighted sum. No solver.

Normalisation is min-max over the front, each objective scaled to 0 at its best front value and 1
at its worst (user's choice, 2026-11-28). This is where the tool's own value judgement enters.
Weighted sums are not invariant to rescaling one objective, so the map, and the ratio stage 13
reads off it, depend on this choice. The alternative, scaling by the range over the whole
sampled cloud, was not taken. It is stated with every output.

Supported and unsupported points. A weighted sum cannot reach into a concave stretch of the
front, so some non-dominated policies win under no weight vector at all. That is decided exactly,
per point, by a linear programme: is there a weight vector in the triangle under which this
point is at least as good as every other front point. A supported point that happens to win no
grid vector sits between grid lines and is not the same thing; the two are counted apart.

Bands. Under option 3 the brief expects the map to come out in bands, because cost and revenue
move together and only the weight on congestion should change the winner. That is measured here
rather than assumed: for each grid row of constant congestion weight, how many distinct winners
the cost and revenue split produces.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass

import numpy as np
from scipy.optimize import linprog

STEP = 0.01   # grid spacing on each weight, 5,151 weight vectors

NORMALISATION = "min-max over the front"


def normalise(F, reference=None):
    """Min-max scaling, each column to [0, 1] over the reference rows (the front)."""
    reference = F if reference is None else reference
    low, high = reference.min(axis=0), reference.max(axis=0)
    span = np.where(high > low, high - low, 1.0)
    return (F - low) / span


def weight_grid(step=STEP):
    """Every (w_cost, w_congestion, w_revenue) on the grid, each a multiple of step, summing to 1."""
    n = int(round(1 / step))
    rows = [(i, j, n - i - j) for i in range(n + 1) for j in range(n + 1 - i)]
    return np.array(rows, dtype=float) / n


def winners(Z, W):
    """Index of the front point minimising the weighted sum, for each weight vector."""
    return np.argmin(W @ Z.T, axis=1)


def weight_region(Z, i, objective=None, sense=1):
    """Solve over weight vectors under which point i is optimal on the front.

    Returns the optimal weight vector for the given linear objective on w (minimised, times
    sense), or None if no weight vector makes point i optimal. With objective None, a
    feasibility check.
    """
    A_ub = Z[i][None, :] - Z           # (Z_i - Z_j) . w <= 0 for every j
    b_ub = np.zeros(len(Z))
    c = np.zeros(3) if objective is None else sense * np.asarray(objective, dtype=float)
    result = linprog(c, A_ub=A_ub, b_ub=b_ub + 1e-12, A_eq=np.ones((1, 3)), b_eq=[1.0],
                     bounds=[(0, 1)] * 3, method="highs")
    return result.x if result.status == 0 else None


def supported(Z):
    return np.array([weight_region(Z, i) is not None for i in range(len(Z))])


@dataclass
class Map:
    Z: np.ndarray            # normalised front objectives
    W: np.ndarray            # weight grid
    winner: np.ndarray       # winning front index per weight vector
    supported: np.ndarray    # per front point
    band_rows: int           # grid rows of constant congestion weight
    band_rows_one_winner: int
    max_winners_in_row: int

    @property
    def winning(self):
        return np.unique(self.winner)

    def summary(self):
        n = len(self.Z)
        wins = np.zeros(n, dtype=bool)
        wins[self.winning] = True
        return {
            "front points": n,
            "win at least one grid vector": int(wins.sum()),
            "supported, between grid lines": int((self.supported & ~wins).sum()),
            "unsupported (concave, win under no weights)": int((~self.supported).sum()),
        }


def build_map(F, step=STEP):
    Z = normalise(F)
    W = weight_grid(step)
    win = winners(Z, W)
    rows = np.round(W[:, 1], 9)
    counts = [len(np.unique(win[rows == r])) for r in np.unique(rows)]
    return Map(Z, W, win, supported(Z), len(counts),
               int(sum(c == 1 for c in counts)), int(max(counts)))


def main(argv=None):
    from src.optimise.front import run

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.parse_args(argv)
    r = run()
    m = build_map(r.front_F)
    print(f"\nNormalisation: {NORMALISATION}. Grid step {STEP}, {len(m.W)} weight vectors. "
          f"beta {r.model.settings.beta:g} (convention, not estimate).")
    for key, value in m.summary().items():
        print(f"  {key:<46}{value:>6}")
    print(f"\nBands: of {m.band_rows} rows of constant congestion weight, "
          f"{m.band_rows_one_winner} have one winner whatever the cost and revenue split. "
          f"The most winners in one row is {m.max_winners_in_row}.")
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
