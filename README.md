# Modeling Wicked Problems: A Multi-Objective Optimization Approach
A Multi-Objective Optimization (MOO) model in Python that maps the trade-offs behind a real public policy and asks what a chosen setting implies about what was valued, using Singapore's Certificate of Entitlement (COE) system as the case study.

## Findings so far
Three, as of 28 November 2026, from the premium fits, the model built on them and its sensitivity sweep. Detail and caveats are in section 5.3 of the brief.

1. **The COE premium moves less than proportionally with quota.** In Categories A, B, C and E, in every window and specification tested between 2014 and 2026, a 1 percent rise in quota lowers the premium by less than 1 percent. In standard terms, demand is price-elastic. Motorcycles, Category D, are the exception since 2022. No change in the response over time can be distinguished.
2. **Affordability and revenue are not in tension through quota.** More quota lowers the premium and raises bid revenue at the same time. A framing that sets the two against each other does not hold under these estimates. This covers bid revenue only, not renewals.
3. **At the central estimates the front has no third dimension.** With the trend specification from May 2022, cost and revenue move together and the policies the available levers reach form a curve, road space against quota, not a surface. Across the range of elasticities the fits allow, that is not settled: in the sensitivity sweep 22 of 48 fronts are curves and 21 are surfaces. The lever that could have added a dimension on purpose cannot be modelled from published data.

The project was built to recover a revenue weight from the current policy. Because cost and revenue move together, that weight cannot be separated from the weight on affordability, so it is not recovered. What is recovered is one ratio, congestion against cost and revenue together. Across every setting swept it is above 1: within the range of growth rates the model considers, the current policy comes closest to optimal for a value system that weights congestion more than the other two combined. How much more is not pinned, 1.3 to 4.7 times at the conventional BPR exponent. It rests on the congestion objective, which the data do not identify, and on the assumed upper bound of 3 percent growth a year: with a 1 percent bound the ratio falls to about 1.2 (F-09).

## The Goal
The purpose of this project is not to solve 'Wicked Problems', but to build a tool that translates conflicting perspectives into a shared, mathematical language.

Public argument about policy usually treats disagreement as error. One side's preferred outcome looks to the other like proof that the system is broken. Often it is not. It is the same problem with a different weighting.

By visualizing the exact, *data-driven trade-offs* between competing priorities, this framework aims to move public discourse from a "who is right/wrong?" debate to a more productive "which trade-off do we choose?" negotiation. The model then runs the question in reverse: given a policy that someone actually chose, what would you have to value for that choice to be the "correct" one?

### 1. The Thesis (Philosophical Paper)
* **Title:** "The Problem with your Solution"
* **Concept:** A philosophical analysis of why "wicked problems" cannot be solved by a single "correct" solution. It argues that competing ideologies are "incommensurable" (like Kuhn's paradigms) and that the first step to a solution is not "winning," but "translation".

### 2. The Proof (The Model)
* **Method:** A **Multi-Objective Optimization (MOO)** model built in Python using Pymoo.
* **Function:** The model acts as the "translator". It ingests conflicting objectives as mathematical functions and outputs a **Pareto front**, a visual graph showing all the "optimal" possible compromises. It then maps every possible set of value weights to the compromise that each one would choose.

## The Case Study: Singapore's COE
Singapore allocates the right to own a vehicle through a quota and a bidding system, and the public argument about it is exactly the confusion described above. A tradesman who needs a van, a family that wants a car, and a commuter who wants clear roads all read the others' preferred settings as evidence that the system has failed. They are describing three different points on the same Pareto front.

I picked it over the alternatives (public health, urban housing) for three reasons:
* **It is tractable.** The quota formula is published, bidding results go back to 2002, vehicle population and road speed data are open, and the revenue appears as a named line in the national Budget. Almost nothing in the model has to be invented.
* **It has not already been done.** The public health version would have reproduced a Pareto front that already exists in published economics literature. That is replication, not analysis.
* **It is live.** The zero vehicle growth rate is legislated only until 31 January 2028, so the parameter this model varies is one that comes up for a real decision inside two years.

## What the Model Produces
Three objectives (cost of ownership, road congestion and bid revenue) against three policy levers: the growth rate for cars, the growth rate for goods vehicles and buses, and the quarterly COE injection. The third lever was meant to be the power output threshold separating the two car categories. It cannot be modelled from published data, so the plan's fallback, the injection, is used instead.

The quota itself is never a lever. It is computed by LTA's published formula from the levers, and the premium follows from fitted elasticities.

* **The feasible space.** 4,096 sampled policies plus the optimiser's front, each tagged on the front, dominated or ruled out by a constraint. Dominated means the policy failed: another one is at least as good on everything. Ruled out means a value judgement excluded it: here, cutting goods vehicle growth below the 0.25 percent LTA has committed to. The two are kept separate throughout.
* **The preference map.** With three objectives the weight vector is a triangle. Every weight vector on a grid is mapped to the policy it would pick. Because cost and revenue move together, the map comes out in rough bands.
* **The recovered weight.** The current policy is located against the front and the weighting that makes it closest to optimal is read off. That is one ratio, congestion against cost and revenue together, reported as a function of the congestion curve's exponent because the data do not pin it.
* **The sensitivity sweep.** 64 fronts across the fitted elasticities, goods vehicle road load and the projection horizon, read against rules fixed before it ran.

All of this is written as static JSON to `web/data/`. There is no frontend yet.

## What I Am Not Claiming

* This does not predict COE prices and was not built to.
* The recovered weight is what the policy implies under this specific model. It is not anybody's internal reasoning.
* No Singapore minister has ever framed the COE as a revenue instrument (verified). The stated purpose from 1990 onward is vehicle population control under land scarcity, and the "revenue motive" reading is commentary. Revenue stays in the model as an objective. It was meant to be tested by its recovered weight, and on the current evidence that weight cannot be separated from affordability.
* The congestion objective is the weakest of the three, and at the central estimates it is the only one that trades against anything. Fitted against 22 years of peak-hour speeds, the congestion curve is not identified at all: speeds held steady or rose while vehicles per lane-km rose, alongside road building, road pricing and the growth of rail. Its shape comes from the conventional engineering value, shown across a range rather than estimated.
* The current policy sits off the front in 49 of the 64 swept settings, by about 1 percent on cost and revenue at the same congestion. That is a finding about what the model leaves out, mainly that it treats the injection line as extra vehicles when most of it is redistribution. It is not a finding about LTA.
* The vehicle stock model misses the published 5-year change in stock by about 3 percent, because some vehicles enter outside the bidding. Accepted as a limitation.
* The premium fits are reduced form. Part of the quota within a quarter depends on demand, because unused quota carries forward.
* Computed bid revenue is 79 percent of the published revenue line for FY2024. The reconciliation failed and is reported as failed.
* Most importantly, MOO assumes a fixed mapping from decisions to outcomes, and wicked problems do not have one, partly because intervening changes the problem. There is good reason to think the COE altered the very demand behavior it was measuring. So this does not model a wicked problem. It forces one into a tame formulation, and tries to make every choice involved in that forcing visible and contestable.

## Project Status
* [x] **Philosophy:** The philosophical paper is in the drafting stage.
* [x] **Scenario:** Locked to Singapore's COE, with the alternatives documented and rejected.
* [x] **Research:** Policy mechanism verified against primary sources, data sources confirmed live.
* [x] **Specification:** Brief, assumptions register and build sequence complete.
* [x] **Data:** Pipeline, deregistration series and break table.
* [x] **Fits:** Premium response, accumulator backtest (failed, accepted as a limitation), congestion calibration (not identified, accepted as a limitation).
* [x] **Model:** Front generation, preference map, recovered weight and sensitivity sweep. The elasticity path over time and the by-era comparison were not done.
* [ ] **Frontend:** Visualization and deployment.
* [ ] **Writeup:** Case study.

## Running It
Python 3.11 or later. The test suite also passes on 3.13 with the pinned requirements.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
```

The suite takes about a minute and a half. It includes the optimiser benchmarks, the quota formula against every Annex A table, the fits, and the results of each stage.

Raw data downloads are committed, so nothing is fetched. Each stage runs on its own and prints its result:

```bash
python -m src.fit.premium                  # premium elasticities, Categories A and B
python -m src.fit.congestion               # BPR calibration against peak-hour speeds
python -m src.model.accumulator            # vehicle stock backtest
python -m src.optimise.collinearity        # stage 5, front shape under placeholder values
python -m src.model.coe                    # the model on fitted values
python -m src.optimise.front               # the front and the tagged cloud, about 7 seconds
python -m src.optimise.recovery            # the recovered congestion weight by beta
python -m src.optimise.sensitivity         # the full sweep, about 40 minutes
python -m src.export.artifacts             # JSON for the frontend, into web/data
```

`python -m src.optimise.sensitivity --report` reads the committed sweep instead of re-running it.

Layout follows section 7 of the brief: `src/fit` holds the fitted relationships, `src/model` the quota formula, objectives and constraints, `src/optimise` the pymoo runs, the weight map and the sweep, `src/export` the JSON writers, and `web` the static frontend that will read that JSON.

## Documentation
The reasoning behind this project is a deliverable instead of a scaffolding.

* [`docs/PROJECT_BRIEF.md`](docs/PROJECT_BRIEF.md) - Full specification, model design, data sources, and what may not be claimed.
* [`docs/ASSUMPTIONS.md`](docs/ASSUMPTIONS.md) - Every belief the model rests on, with a status and a falsification condition.
* [`docs/BUILD_SEQUENCE.md`](docs/BUILD_SEQUENCE.md) - Ordered build stages with gates, cheapest fatal checks first.
* [`docs/decision-log.md`](docs/decision-log.md) - Choices made, alternatives rejected, and why.
* [`docs/case-study.md`](docs/case-study.md) - The writeup, including what the research overturned.

The assumptions register is the one that does the work. An early version of this specification treated the COE quota as a policy lever. It is not one. It is computed by a published formula, and finding that out on day one rebuilt the core of the model. I documented that rebuild instead of correcting it.

## Tech & Concepts
* **Core Tech:** Python, pymoo (NSGA-II), numpy, pandas, statsmodels for the fitted relationships, and scipy's linear programming for the weight map. Plotly is planned for the frontend and not yet used.
* **Architecture:** The front and the preference map are computed offline and shipped as static JSON, so the deployed site needs no backend and no database.
* **Data:** Singapore government open data. LTA bidding results and vehicle statistics via data.gov.sg, LTA quarterly quota press releases for the formula and deregistration counts, Ministry of Finance revenue tables. Raw downloads are committed so the pipeline reproduces from a clean clone.
* **Core Concepts:** Multi-Objective Optimization (MOO), Pareto efficiency, Decision Science, Public Policy Analysis, Perspectivism, Wicked Problems.

## License
The code and documentation are under the MIT licence, see [`LICENSE`](LICENSE). The data under `data/raw/` belongs to its publishers and is not covered by it. Data from data.gov.sg is used under the Singapore Open Data Licence version 1.0. [`NOTICE.md`](NOTICE.md) gives the attribution and terms for every source.

