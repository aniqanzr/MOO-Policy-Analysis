"""Stage 14. The sensitivity sweep, as declared in the decision log on 2026-11-28 before it ran.

Run it:

    python -m src.optimise.sensitivity          # about 8 minutes, writes the sweep CSV

Swept by re-running stage 11 on a new front: eight elasticity settings, four goods vehicle road
loads, two horizons. 64 fronts. Swept by re-scoring each front, because neither can change which
policies are on it: the F-06 accumulator offset and beta. BPR's level and lane-km capacity are not
swept: they cancel in O2.

Reading rules, fixed before the run:

1. Shape. A curve only if every configuration other than the 1.0 PCU control is under 0.10 on
   stage 5's measure; a surface only if every one is over 0.15; otherwise not settled.
2. The current policy is called dominated only if it is dominated in every configuration.
3. The ratio. At each beta, its full range across configurations, offsets and splits. A
   direction is stated only if the whole range is on one side of 1.
"""

from __future__ import annotations

import argparse
import csv
import itertools
import sys
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from src.fit import premium as fit_premium
from src.model.coe import CATEGORIES, build, load_pcu
from src.optimise import front as fr
from src.optimise import recovery as rc

SWEEP_FILE = Path(__file__).resolve().parents[2] / "data" / "processed" / "stage14-sweep.csv"

CELLS = [(w, s) for w in ("W1", "W2", "W3") for s in ("S2", "S3")]
CENTRAL = ("W1", "S2", "point")
ELASTICITY_SETTINGS = [(w, s, "point") for w, s in CELLS] + [
    ("W1", "S2", "low"), ("W1", "S2", "high")]
GOODS_PCU = (1.0, 1.5, 2.0, 3.0)
CONTROL_PCU = 1.0
HORIZONS = (5.0, 10.0)
OFFSETS = (-0.0465, -0.0287, 0.0, 0.0287, 0.0465)

COLUMNS = ("window", "specification", "end", "pcu_C", "years", "s2_nsga", "s2_union",
           "front_n", "current_dominated", "offset", "beta", "r_low", "r_high",
           "shortfall_low", "shortfall_high")


@lru_cache(maxsize=None)
def elasticities(window, specification, end):
    out = {}
    for c in CATEGORIES:
        e = fit_premium.fit(c, window, specification)
        out[c] = {"point": e.b, "low": e.low, "high": e.high}[end]
    return out


def configurations():
    for setting, pcu, years in itertools.product(ELASTICITY_SETTINGS, GOODS_PCU, HORIZONS):
        yield setting, pcu, years


def model_for(setting, pcu, years):
    pcu_map = dict(load_pcu())
    pcu_map["C"] = pcu
    return build(elasticity=elasticities(*setting), pcu=pcu_map, years=years,
                 source=" ".join(setting))


def run_configuration(setting, pcu, years, betas=rc.BETAS, offsets=OFFSETS):
    result = fr.run(model_for(setting, pcu, years))
    rows = []
    for offset, beta in itertools.product(offsets, betas):
        r = rc.recover(result, beta, road_load_offset=offset)
        rlo, rhi = r.ratio_across_splits
        slo, shi = r.shortfall_across_splits
        rows.append({
            "window": setting[0], "specification": setting[1], "end": setting[2],
            "pcu_C": pcu, "years": years,
            "s2_nsga": round(result.dimension[0], 6), "s2_union": round(result.dimension_union[0], 6),
            "front_n": len(result.front_F), "current_dominated": result.current_dominated,
            "offset": offset, "beta": beta,
            "r_low": round(rlo, 6), "r_high": round(rhi, 6),
            "shortfall_low": round(slo, 6), "shortfall_high": round(shi, 6),
        })
    return result, rows


def write(rows, path=SWEEP_FILE):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def read(path=SWEEP_FILE):
    with path.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        for key in ("pcu_C", "years", "s2_nsga", "s2_union", "offset", "beta", "r_low", "r_high",
                    "shortfall_low", "shortfall_high"):
            row[key] = float(row[key])
        row["front_n"] = int(row["front_n"])
        row["current_dominated"] = row["current_dominated"] == "True"
    return rows


# ----- the declared reading rules -----

def fronts(rows):
    """One row per front: the configuration columns and the front-level results."""
    seen = {}
    for row in rows:
        key = (row["window"], row["specification"], row["end"], row["pcu_C"], row["years"])
        seen.setdefault(key, row)
    return list(seen.values())


def shape_verdict(rows):
    counted = [f for f in fronts(rows) if f["pcu_C"] != CONTROL_PCU]
    curve = [f for f in counted if f["s2_nsga"] < fr.CURVE_BELOW]
    surface = [f for f in counted if f["s2_nsga"] > fr.SURFACE_ABOVE]
    if len(curve) == len(counted):
        verdict = "curve"
    elif len(surface) == len(counted):
        verdict = "surface"
    else:
        verdict = "not settled by the sweep"
    return verdict, counted, curve, surface


def dominance_verdict(rows):
    all_fronts = fronts(rows)
    k = sum(f["current_dominated"] for f in all_fronts)
    return ("dominated" if k == len(all_fronts) else f"dominated in {k} of {len(all_fronts)}"), k


def ratio_band(rows, beta):
    at = [r for r in rows if r["beta"] == beta]
    low, high = min(r["r_low"] for r in at), max(r["r_high"] for r in at)
    if low > 1:
        direction = "congestion weighted more than cost and revenue together"
    elif high < 1:
        direction = "congestion weighted less than cost and revenue together"
    else:
        direction = "no direction: the range straddles 1"
    return low, high, direction


def report(rows):
    verdict, counted, curve, surface = shape_verdict(rows)
    print(f"\nRule 1, shape: {verdict}. Of {len(counted)} counted fronts, {len(curve)} under "
          f"{fr.CURVE_BELOW}, {len(surface)} over {fr.SURFACE_ABOVE}.")
    s2 = [f["s2_nsga"] for f in counted]
    print(f"  s2/s1 ranges {min(s2):.3f} to {max(s2):.3f}.")
    for f in sorted(counted, key=lambda f: -f["s2_nsga"])[:6]:
        print(f"  {f['window']} {f['specification']} {f['end']:<6} PCU {f['pcu_C']:g} "
              f"{f['years']:g}y: {f['s2_nsga']:.3f}")
    control = [f["s2_nsga"] for f in fronts(rows) if f["pcu_C"] == CONTROL_PCU]
    print(f"  Control, PCU 1.0, not counted: {min(control):.3f} to {max(control):.3f}.")
    d, k = dominance_verdict(rows)
    print(f"\nRule 2, current policy: {d}.")
    print("\nRule 3, r = w_congestion / (w_cost + w_revenue), min-max over each front:")
    for beta in sorted({r["beta"] for r in rows}):
        low, high, direction = ratio_band(rows, beta)
        central = [r for r in rows if r["beta"] == beta and r["offset"] == 0.0
                   and (r["window"], r["specification"], r["end"]) == CENTRAL
                   and r["pcu_C"] == 2.0 and r["years"] == 5.0][0]
        mark = " convention" if beta == rc.CONVENTIONAL_BETA else ""
        print(f"  beta {beta:>4g}{mark:<11} band {low:.2f} to {high:.2f}   central "
              f"{central['r_low']:.2f} to {central['r_high']:.2f}   {direction}")
    print()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--report", action="store_true", help="read the CSV, do not re-run")
    args = parser.parse_args(argv)
    if args.report:
        report(read())
        return 0
    start = time.perf_counter()
    rows = []
    for n, (setting, pcu, years) in enumerate(configurations(), 1):
        _, new = run_configuration(setting, pcu, years)
        rows.extend(new)
        print(f"  {n:>2}/64 {' '.join(setting):<12} PCU {pcu:g} {years:g}y  "
              f"s2 {new[0]['s2_nsga']:.3f}  dominated {new[0]['current_dominated']}", flush=True)
    write(rows)
    print(f"\n{len(rows)} rows to {SWEEP_FILE.name}, {time.perf_counter() - start:.0f} s.")
    report(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
