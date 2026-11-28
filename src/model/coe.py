"""Stage 10. The COE model on fitted values: quota formula, objectives and constraints.

Run it:

    python -m src.model.coe

Same structure as the stage 5 model in `src/model/placeholder_objectives.py`, which A-08 was
tested on, with every placeholder replaced:

    quota_i     reference quota + the change the levers make through the quota formula
    premium_i   reference premium x (quota_i / reference quota_i) ^ b_i, b_i re-estimated
                from committed data by `src/fit/premium.py` at the cell config/model.toml names
    O1          quota-weighted mean premium over the decision categories, minimised
    O2          BPR delay at the horizon relative to today's, (x_h / x_0) ^ beta, minimised
    O3          bid revenue per quarter over the decision categories, maximised, so -O3

Levers: `g_ab`, `g_c` and the Annex A redistribution and injection line. `theta` is not here:
nothing published maps a power threshold to a demand share (A-08).

What changed from stage 5, and why each is not a new assumption:

- Elasticities. Fitted, not placeholders. Read at build time from the fit, never typed in.
- O2. Stage 5 used 1 + alpha (base_vc x / x_0)^beta with assumed alpha and base_vc. Stage 9
  found those two enter only as one product, a, which the data cannot identify. O2 is now the
  ratio of BPR delay at the horizon to BPR delay today, in which a cancels. Its ordering of
  policies is the same as any 1 + a x^beta with a > 0.
- PCU weights. Read from `config/congestion.toml`, the values stage 9 used.

Constraints stay out of the objectives. `constraints(X)` returns pymoo's G <= 0 form, and a
point that breaks one is tagged constraint-excluded downstream, never dominated.
"""

from __future__ import annotations

import argparse
import sys
import tomllib
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

import numpy as np

from src.fit import premium as fit_premium
from src.model.placeholder_objectives import injection_allocation, injection_range
from src.model.quota import CATEGORIES, growth_rates
from src.model.reference import CURRENT_G_AB, CURRENT_G_C, ReferenceQuarter, reference_quarter

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config" / "model.toml"
CONGESTION_CONFIG = ROOT / "config" / "congestion.toml"

ROAD_CATEGORIES = ("A", "B", "C", "D")   # E has no vehicles of its own; its allocation is zero
LEVERS = ("g_ab", "g_c", "injection")
OBJECTIVES = ("O1 ownership cost", "O2 congestion", "O3 bid revenue (negated)")


def load_config(path=CONFIG):
    with open(path, "rb") as handle:
        return tomllib.load(handle)


def load_pcu(path=CONGESTION_CONFIG):
    with open(path, "rb") as handle:
        pcu = tomllib.load(handle)["pcu"]
    return {c: float(pcu[c]) for c in ROAD_CATEGORIES}


@lru_cache(maxsize=None)
def fitted_elasticities(window: str, specification: str) -> dict[str, float]:
    """b_i for every category from the declared grid's cell. Re-estimated, never stored."""
    return {c: fit_premium.fit(c, window, specification).b for c in CATEGORIES}


@dataclass(frozen=True)
class Settings:
    """Everything the model reads that a stage 14 sweep might vary."""

    elasticity: dict[str, float]
    pcu: dict[str, float]
    beta: float
    years: float
    categories: tuple[str, ...]
    bounds: tuple[tuple[float, float], ...]
    g_c_floor: float
    road_load_offset: float = 0.0   # share of today's road load, added to every policy (F-06)
    source: str = ""

    @classmethod
    def from_config(cls, config=None, pcu=None):
        config = config or load_config()
        window = config["premium"]["window"]
        spec = config["premium"]["specification"]
        return cls(
            elasticity=fitted_elasticities(window, spec),
            pcu=pcu or load_pcu(),
            beta=float(config["bpr"]["beta"]),
            years=float(config["horizon"]["years"]),
            categories=tuple(config["objectives"]["categories"]),
            bounds=(
                tuple(config["bounds"]["g_ab"]),
                tuple(config["bounds"]["g_c"]),
                injection_range(),
            ),
            g_c_floor=float(config["constraints"]["g_c_floor"]),
            source=f"{window} {spec}",
        )

    def with_(self, **changes):
        return replace(self, **changes)


@dataclass
class COEModel:
    reference: ReferenceQuarter
    settings: Settings
    allocation: dict[str, float] = field(default_factory=injection_allocation)

    def __post_init__(self):
        self.population = {c: self.reference.inputs.population.get(c, 0) for c in CATEGORIES}
        self.reference_growth = growth_rates(CURRENT_G_AB, CURRENT_G_C)
        self.reference_injection = float(sum(self.reference.injection[c] for c in CATEGORIES))

    # ----- decision space -----

    def bounds(self):
        return np.array(self.settings.bounds, dtype=float)

    def current_policy(self):
        """The policy in force: g_ab 0, g_c 0.25 percent, the reference quarter's injection line."""
        return np.array([CURRENT_G_AB, CURRENT_G_C, self.reference_injection])

    # ----- quota and premium -----

    def growth_allowance(self, g_ab, g_c):
        """Quarterly growth allowance by category, floored, as the formula computes it."""
        g_ab = np.asarray(g_ab, dtype=float)
        rates = {"A": g_ab, "B": g_ab, "C": np.asarray(g_c, dtype=float)}
        return {
            c: np.floor(rates.get(c, np.zeros_like(g_ab)) * self.population[c] / 4)
            for c in CATEGORIES
        }

    def injection_change(self, injection):
        """Change in each category's quota from moving the injection line off the reference."""
        injection = np.asarray(injection, dtype=float)
        return {
            c: np.round(injection * self.allocation[c])
            - round(self.reference_injection * self.allocation[c])
            for c in CATEGORIES
        }

    def quota(self, X):
        X = np.atleast_2d(X)
        g_ab, g_c, injection = X[:, 0], X[:, 1], X[:, 2]
        growth = self.growth_allowance(g_ab, g_c)
        ref_growth = self.growth_allowance(np.full_like(g_ab, CURRENT_G_AB),
                                           np.full_like(g_c, CURRENT_G_C))
        change = self.injection_change(injection)
        return {
            c: self.reference.quota[c] + growth[c] - ref_growth[c] + change[c]
            for c in CATEGORIES
        }

    def premium(self, quota):
        b = self.settings.elasticity
        return {
            c: self.reference.premium[c]
            * (np.maximum(quota[c], 1.0) / self.reference.quota[c]) ** b[c]
            for c in CATEGORIES
        }

    # ----- road load -----

    def road_load(self, X):
        """PCU-weighted vehicle stock at the horizon, today's stock plus what the levers add.

        Measured from the current policy, as at stage 5: the current policy holds today's stock,
        growth compounds the difference in rate, and each injected COE beyond the reference line
        is an additional vehicle, four quarters a year. Plus the F-06 offset, a share of today's
        load added to every policy alike.
        """
        X = np.atleast_2d(X)
        years = self.settings.years
        rates = {"A": X[:, 0], "B": X[:, 0], "C": X[:, 1]}
        extra = self.injection_change(X[:, 2])
        load = np.zeros(len(X))
        for c in ROAD_CATEGORIES:
            rate = rates.get(c, np.zeros(len(X)))
            change = self.population[c] * ((1 + rate) ** years
                                           - (1 + self.reference_growth[c]) ** years)
            change = change + 4 * years * extra[c]
            load = load + self.settings.pcu[c] * (self.population[c] + change)
        return load + self.settings.road_load_offset * self.today_load()

    def today_load(self):
        return sum(self.settings.pcu[c] * self.population[c] for c in ROAD_CATEGORIES)

    # ----- objectives and constraints -----

    def evaluate(self, X):
        """Objectives in minimisation form, one row per policy: O1, O2, -O3."""
        X = np.atleast_2d(X)
        quota = self.quota(X)
        premium = self.premium(quota)
        included = self.settings.categories
        revenue = sum(premium[c] * quota[c] for c in included)
        volume = sum(quota[c] for c in included)
        o1 = revenue / volume
        o2 = (self.road_load(X) / self.today_load()) ** self.settings.beta
        return np.column_stack([o1, o2, -revenue])

    def constraints(self, X):
        """pymoo form, G <= 0 is satisfied. One column per constraint in CONSTRAINTS."""
        X = np.atleast_2d(X)
        return np.column_stack([self.settings.g_c_floor - X[:, 1]])

    def feasible(self, X):
        return np.all(self.constraints(X) <= 1e-12, axis=1)

    def total_quota(self, X):
        quota = self.quota(X)
        return sum(quota[c] for c in CATEGORIES)


CONSTRAINTS = ("g_c at or above LTA's stated 0.25 percent",)


def build(config=None, **overrides) -> COEModel:
    settings = Settings.from_config(config)
    if overrides:
        settings = settings.with_(**overrides)
    return COEModel(reference_quarter(), settings)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.parse_args(argv)
    model = build()
    s = model.settings
    print(f"\nReference quarter: {model.reference.period}")
    print(f"Elasticities ({s.source}): "
          + ", ".join(f"{c} {b:+.3f}" for c, b in s.elasticity.items()))
    print(f"O1 and O3 over {', '.join(s.categories)}. Horizon {s.years:g} years. "
          f"beta {s.beta:g} (convention, not estimate).")
    print(f"Bounds: g_ab {s.bounds[0]}, g_c {s.bounds[1]}, injection {s.bounds[2]}")
    x = model.current_policy()
    f = model.evaluate(x)[0]
    print(f"\nCurrent policy {x.tolist()}")
    print(f"  O1 {f[0]:,.0f} dollars   O2 {f[1]:.4f}   O3 {-f[2] / 1e6:,.1f} million a quarter")
    print(f"  feasible: {bool(model.feasible(x)[0])}")
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
