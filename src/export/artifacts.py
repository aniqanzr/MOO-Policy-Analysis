"""Stage 14. Write the JSON artifacts the static frontend reads.

Run it, after `python -m src.optimise.sensitivity` has written the sweep:

    python -m src.export.artifacts

Brief section 7: everything is computed offline and shipped as static JSON, so the site needs no
backend. Files go to `web/data/`:

    meta.json         settings, units, normalisation, caveats, the current policy
    front.json        front policies at the central setting, supported flags by beta
    cloud.json        every sampled policy with its tag: front, dominated or constraint-excluded
    simplex.json      the winning front point for every grid weight vector, by beta
    recovery.json     the recovered congestion ratio by beta, across splits
    sensitivity.json  the stage 14 verdicts and bands, read from data/processed/stage14-sweep.csv
    variant.json      the all-five-categories variant at the central setting

O2 is exported as the road load ratio x_h / x_0, so any beta can be applied in the browser:
O2 = ratio ^ beta. Objectives are in their natural units: dollars for O1, dollars a quarter for O3.
Dominated and constraint-excluded stay separate tags all the way to the file.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from src.model.coe import CONSTRAINTS, LEVERS, build, load_config
from src.optimise import front as fr
from src.optimise import recovery as rc
from src.optimise import sensitivity as sens
from src.optimise import simplex as sx

OUT = Path(__file__).resolve().parents[2] / "web" / "data"

CAVEATS = {
    "fitted": "The premium response is a reduced-form fit on bidding data from May 2022. It is "
              "not a structural demand estimate.",
    "congestion": "The congestion axis rests on assumed values. Published speeds do not identify "
                  "the BPR curve, so its exponent beta is a choice shown across a range, not an "
                  "estimate. 4 is the conventional value.",
    "revenue": "Revenue is bid revenue for Categories A, B and C. Renewals are not included.",
    "normalisation": "Weights act on objectives scaled from 0 at their best front value to 1 at "
                     "their worst. The recovered ratio depends on that choice.",
    "current_policy": "The current policy is dominated in the model, narrowly. That is a finding "
                      "about what the model leaves out, mainly how the injection line is "
                      "treated, not about LTA.",
    "bands": "Cost and revenue move together but not in proportion, so the cost and revenue "
             "split changes the winner in some rows of the map.",
}


def _round(a, digits=6):
    return np.round(np.asarray(a, dtype=float), digits).tolist()


def write(name, payload, out=OUT):
    out.mkdir(parents=True, exist_ok=True)
    path = out / name
    path.write_text(json.dumps(payload, separators=(",", ":")) + "\n")
    return path


def road_load_ratio(model, X):
    return model.road_load(X) / model.today_load()


def build_payloads(result=None):
    result = result or fr.run()
    model = result.model
    s = model.settings
    config = load_config()

    def objectives(X, F):
        return {
            "O1_cost_dollars": _round(F[:, 0], 1),
            "road_load_ratio": _round(road_load_ratio(model, X), 8),
            "O3_bid_revenue_dollars_per_quarter": _round(-F[:, 2], 0),
        }

    meta = {
        "reference_quarter": model.reference.period,
        "levers": list(LEVERS),
        "lever_units": {"g_ab": "annual growth rate, A and B", "g_c": "annual growth rate, C",
                        "injection": "COEs a quarter, redistribution and injection line"},
        "bounds": {k: list(v) for k, v in zip(LEVERS, s.bounds)},
        "constraints": list(CONSTRAINTS),
        "elasticities": {"cell": s.source, "values": {k: round(v, 4) for k, v in s.elasticity.items()}},
        "objective_categories": list(s.categories),
        "horizon_years": s.years,
        "pcu": s.pcu,
        "betas": list(rc.BETAS),
        "conventional_beta": rc.CONVENTIONAL_BETA,
        "normalisation": sx.NORMALISATION,
        "o2_definition": "BPR delay at the horizon relative to today's: road_load_ratio ^ beta",
        "current_policy": {
            "x": _round(result.current_X),
            **{k: v[0] for k, v in objectives(result.current_X[None, :],
                                               result.current_F[None, :]).items()},
            "dominated": result.current_dominated,
        },
        "caveats": CAVEATS,
        "config": {"premium": config["premium"], "constraints": config["constraints"]},
    }

    fX, fF = result.front_X, result.front_F
    supported, winners = {}, {}
    W = sx.weight_grid()
    for beta in rc.BETAS:
        rescored = model.__class__(model.reference, s.with_(beta=beta), model.allocation)
        F = rescored.evaluate(fX)
        m = sx.build_map(F)
        supported[str(beta)] = m.supported.tolist()
        winners[str(beta)] = m.winner.tolist()
    front = {"n": len(fX), "x": _round(fX), **objectives(fX, fF), "supported_by_beta": supported}

    c = result.cloud
    cloud = {"n": len(c.X), "x": _round(c.X), **objectives(c.X, c.F), "tag": c.tag.tolist(),
             "unconstrained_front": c.unconstrained_front.tolist(),
             "tags": [fr.FRONT, fr.DOMINATED, fr.EXCLUDED]}

    simplex = {"step": sx.STEP, "order": ["w_cost", "w_congestion", "w_revenue"],
               "weights": _round(W, 4), "winner_by_beta": winners}

    recovery = {"ratio": "w_congestion / (w_cost + w_revenue)", "by_beta": []}
    for r in rc.recover_all(result)[1]:
        recovery["by_beta"].append({
            "beta": r.beta,
            "dominated": r.dominated,
            "ratio_across_splits": _round(r.ratio_across_splits, 4),
            "smallest_shortfall": round(r.shortfall, 6),
            "splits": [{"cost_share": round(a, 3), "w_congestion": round(b, 6),
                        "shortfall": round(v, 6)} for a, b, v in r.splits],
            "equal_congestion_gap_percent": {k: round(v, 3)
                                             for k, v in r.equal_congestion_gap.items()},
        })

    payloads = {"meta.json": meta, "front.json": front, "cloud.json": cloud,
                "simplex.json": simplex, "recovery.json": recovery}

    if sens.SWEEP_FILE.exists():
        rows = sens.read()
        verdict, counted, curve, surface = sens.shape_verdict(rows)
        dominance, k = sens.dominance_verdict(rows)
        payloads["sensitivity.json"] = {
            "declared": "docs/decision-log.md, 2026-11-28, before the run",
            "shape": {"verdict": verdict, "counted": len(counted), "curve": len(curve),
                      "surface": len(surface), "curve_below": fr.CURVE_BELOW,
                      "surface_above": fr.SURFACE_ABOVE},
            "current_policy": {"verdict": dominance, "dominated_fronts": k,
                               "fronts": len(sens.fronts(rows))},
            "ratio_by_beta": [dict(zip(("beta", "low", "high", "direction"),
                                       (b, *sens.ratio_band(rows, b))))
                              for b in sorted({r["beta"] for r in rows})],
            "fronts": [{k2: f[k2] for k2 in ("window", "specification", "end", "pcu_C", "years",
                                              "s2_nsga", "current_dominated")}
                       for f in sens.fronts(rows)],
        }

    variant_model = build(categories=tuple(load_config()["objectives"]["categories_variant"]))
    v = fr.run(variant_model)
    vr = rc.recover(v, rc.CONVENTIONAL_BETA)
    payloads["variant.json"] = {
        "objective_categories": list(variant_model.settings.categories),
        "s2_nsga": round(v.dimension[0], 4),
        "current_dominated": v.current_dominated,
        "ratio_across_splits_at_conventional_beta": _round(vr.ratio_across_splits, 4),
        "note": "Counting motorcycles lets O1 fall by composition, which makes the front a "
                "surface for that reason alone (F-04).",
    }
    return payloads


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.parse_args(argv)
    payloads = build_payloads()
    for name, payload in payloads.items():
        path = write(name, payload)
        print(f"  {path.relative_to(OUT.parents[1])}  {path.stat().st_size / 1024:,.0f} KB")
    if "sensitivity.json" not in payloads:
        print("  sensitivity.json not written: run python -m src.optimise.sensitivity first")
    return 0


if __name__ == "__main__":
    sys.exit(main())
