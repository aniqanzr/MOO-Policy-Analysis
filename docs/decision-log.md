# Decision log

Choices that could have gone another way, with the option not taken and why. Appended to as
the build goes. This log is a deliverable.

Format: date, what was decided, what else was on the table, why this one.

---

## 2026-08-23. Repo layout follows section 7 literally

Created `data/raw`, `data/processed`, `src/fit`, `src/model`, `src/optimise`, `src/export`,
`tests` and `web` exactly as the brief names them, with `src` and its subpackages as importable
Python packages. Each `__init__.py` carries a docstring saying what belongs in that directory,
so the layout does not drift from the brief silently.

Alternative considered: a flatter `src/` with modules rather than subpackages, which is less
ceremony for a project this size. Rejected because the brief already fixed these names and
matching them keeps the case study, the brief and the tree readable against each other.

`data/raw` and `data/processed` are committed with `.gitkeep` files and nothing under `data/`
is gitignored. Raw downloads are committed on purpose so the pipeline reproduces from a clean
clone.

## 2026-08-23. statsmodels rather than scikit-learn for the fits

The brief allows either. Picked statsmodels.

Section 6 requires perturbing fitted coefficients across their confidence intervals to render
the frontier as a band, and section 4.1 requires plotting the path of a rolling-window
elasticity. statsmodels returns standard errors, confidence intervals and the regression
diagnostics needed to say whether a fit is bad, which section 4 and the working rules both
demand. scikit-learn returns point estimates and would mean bootstrapping the intervals by
hand.

Cost of the choice: scikit-learn would have been the better tool if the premium relationship
turns out to need regularisation or a non-parametric form. If that happens, revisit.

## 2026-08-23. Two dependencies beyond the named stack

The working rules cap dependencies at pymoo, numpy, pandas, a fitting library and Plotly
without a logged reason. Two additions.

`requests`, for scripting the data.gov.sg datastore API pulls named in section 8. The
alternative is `urllib` from the standard library, which works but makes retry and error
handling on a flaky public API more code than it saves. `requests` is already an indirect
dependency of the resolved tree.

`pytest`, to run the section 5.4 validation suite. The alternative is `unittest` from the
standard library. Picked pytest for parametrised cases, which the ZDT1 and DTLZ2 checks and the
sensitivity sweep will both want.

Neither is a modelling dependency. Neither introduces a coefficient or a functional form.

## 2026-08-23. Direct dependencies pinned to resolved versions, no lockfile

`requirements.txt` pins the seven direct dependencies to the versions that resolved on
2026-08-23 under Python 3.11. Transitive dependencies, including scipy and matplotlib pulled in
by pymoo and statsmodels, float.

Alternative considered: a full `pip freeze` lockfile, which is stricter reproduction. Rejected
for now because the direct pins already fix every version a result depends on, and a lockfile
is one more file to keep honest across three weeks. If a numeric result turns out to move
between transitive versions, that is the reason to add one.

## 2026-08-23. Stage 1 measures three errors, not one

The build sequence asks for the error against the analytic fronts. A single number would have
hidden the thing that turned out to matter, so the suite reports three per benchmark per seed.

Analytic residual is the distance from each generated point to the closed form, exact for
DTLZ2 where radial distance is perpendicular distance, and a conservative overestimate for
ZDT1 where it is measured vertically. Generational distance measures convergence alone.
Inverted generational distance measures convergence and coverage together, so it is the one
that catches a run that landed on the front but only covered a slice of it. A fourth check
looks at the tail decision variables, which both problems attain their front at a known
setting of, and is the only check that does not pass through objective space.

Alternative considered: IGD alone against `problem.pareto_front()`, which is the usual way
these benchmarks get reported. Rejected on two counts. It conflates convergence with coverage
in one number, which is exactly the distinction that turned out to be the finding. And it
takes the reference set from the library under test. The reference fronts are generated here
from the published closed forms instead, so the check is on pymoo rather than internal to it.

## 2026-08-23. Stage 1 tolerances measured before they were set

Every tolerance was fixed by running five seeds first, recording the worst case, and rounding
up with roughly two to eight times headroom. The observed worst case sits in a comment beside
each tolerance in `tests/test_optimiser_validation.py`. No tolerance was adjusted to make a
test pass.

Checked in the other direction as well. Dropping both runs from 400 generations to 5 fails
every one of the ten checks, so the gate is not vacuous.

## 2026-08-23. DTLZ2 error under NSGA-II is coverage, not convergence

Stage 1 passed, but it surfaced something that affects stage 11 rather than stage 1.

On DTLZ2 the three-objective error is roughly four times the two-objective error on ZDT1, and
the split between the metrics says why. GD sits at 0.013 and does not move. IGD sits at 0.049.
Quadrupling generations from 400 to 1600 changes IGD by less than a percent, at 0.0487. Raising
population from 200 to 500 to 1000 at fixed generations takes IGD to 0.0312 then 0.0217 while
GD stays flat at 0.012 to 0.014. Averages of three seeds throughout.

So the points reach the front and do not spread evenly across it. This is the known behaviour
of crowding distance in three objectives, and the brief freezes NSGA-II, so it is not a defect
to fix. The consequence is that on the COE problem, which is also three-objective, front
coverage is bought with population size and not with runtime. Stage 11 sizes its population on
that basis, and the reported IGD is the reason.

Alternative not taken: NSGA-III or a reference-direction method, which is the standard remedy
and would spread the points evenly. Not taken because the algorithm is frozen in section 0.1 of
the brief. Recording it here so the case study can state what the freeze cost rather than
presenting NSGA-II as the only option.

## 2026-08-31. No credential in the repo or the environment, DataMall deferred

`data/raw/README.md` was going to tell future sessions to put an LTA DataMall account key in a
`.env` file. That is wrong for this setup and the instruction was removed before it could be
followed.

Three storage options were on the table and all three leak. A committed `.env` publishes the key
the moment the repo goes public, which it will. An uncommitted `.env` does not survive between
sessions, because the build runs in Claude Code on the web where there is no durable local
filesystem, so the only way to make one persist is to commit it. A cloud environment variable is
visible to anyone using the environment, so it is not private either.

Decided: no credential goes in the repo or the environment at all. A source that needs an account
key is deferred rather than authenticated. `src/ingest/fetch.py` reads no environment variable and
touches only open endpoints. `.env` stays in `.gitignore` as a safety net against an accidental
commit, which is not the same as permission to create one. The rule is written into `CLAUDE.md`
so it binds future sessions, and stage 0 in `docs/BUILD_SEQUENCE.md` no longer reads as though a
credential file is expected.

DataMall static data, MVP01 and MVP02, is the one section 8 source affected. It is marked
`deferred` in `src/ingest/sources.py`. Nothing currently depends on it: every other section 8
source is open, and the VQS population and new registration series cover the accumulator's
inputs. Revalidation counts only become load-bearing if stage 7 shows the accumulator cannot
reproduce the published population series without them, which is A-04's falsification test.

Alternative considered: keep the DataMall pull and have each session paste a key at runtime. Not
taken. It makes the pipeline non-reproducible from a clean clone, which is the thing raw data is
committed to preserve, and it puts a live key one careless commit away from a public repo. If the
files turn out to be needed they get downloaded by hand through a browser and committed as data,
which reproduces cleanly and involves no key.

## 2026-08-31. `src/ingest` added to the section 7 layout

Section 7 does not name an ingestion package. Added `src/ingest` with `sources.py`, the section 8
list in machine-readable form, and `fetch.py`, the pull script stage 2 asks for.

Alternative considered: a single script at the repo root, or putting the pull inside `src/fit`
where the data is first consumed. Rejected because the source list is referenced by the pull
script, by `data/raw/README.md` and by stage 4's manual downloads, and one file it can drift away
from is better than three. `sources.py` holds no coefficients and no functional forms, so it does
not blur the boundary section 7 draws between the packages.

## 2026-08-31. Stage 2 gate not passed: every source host is blocked at the egress proxy

The pull script is written and the source list is complete, but not one dataset id has been
verified to resolve and no file has been downloaded. Every host in section 8 is refused at the
network egress proxy with a 403 on CONNECT: `data.gov.sg`, `www.data.gov.sg`,
`api-production.data.gov.sg`, `api-open.data.gov.sg`, `tablebuilder.singstat.gov.sg`,
`www.lta.gov.sg`, `www.mof.gov.sg` and `datamall2.mytransport.sg`. Both the shell and the
fetch tool are refused, so this is the environment's policy rather than a client problem, and
the proxy documentation says not to route around a policy denial.

Recorded rather than worked around. `python -m src.ingest.fetch --check-only` reproduces it and
names each failure. Stage 2's gate is knowing exactly what you have, and right now the answer is
nothing, so stages 3 and 4 do not start. The failed run's `manifest.json` was deleted rather than
committed: a manifest is a record of what was retrieved, and committing one full of proxy errors
would put a false state in a clean clone.

Section 8 warns that ids and coverage change, so the ids are carried forward as unverified. If
one has moved, that surfaces on the first successful run and gets logged then.

## 2026-09-04. Stage 3 reconciles against SingStat M130571, with the MOF PDF as the check

Section 8 names the MOF Analysis of Revenue and Expenditure as the reconciliation target. It is
a PDF. A-17 found the same line published as SingStat table M130571 series 1.2.1, annual, in
millions of dollars, sourced to the Accountant-General's Department, and warned that A-10
should not be run against a target that had itself only been assumed to match.

Decided: pull M130571 as the target, and use the MOF document for the spot check rather than as
the source. `src/ingest/pull_revenue.py` writes `data/raw/vehicle-quota-premiums-annual.csv`
and a metadata sidecar. `www.singaporebudget.gov.sg` turned out to be reachable now, where
stage 2 found it blocked, so the check ran in this session instead of waiting on a human. Table
2.1 of the Review of FY2025 gives 6.38 billion for FY2024 against SingStat's 6379.2 million.
The PDF is committed and the comparison is a test.

Alternative considered: parse the MOF PDF as the target and skip SingStat. Rejected. The PDF is
one financial year per document, so a series means a document per year and a parser that breaks
whenever the layout changes. The machine-readable series reproduces from a clean clone and the
PDF still does the job that only it can do, which is being a second publication to check
against.

Cost of the choice: the check covers one year. If AGD and MOF ever diverge on an earlier year,
this will not notice. A-20 is a reason to think the early years deserve their own look.

## 2026-09-04. The actual-versus-estimate cutoff is read from the footnote, not hardcoded

M130571 publishes FY1997 to FY2026 in one row. FY2026 is budgeted, FY2025 is revised, and
everything up to FY2024 is actual. Reconciling against an estimate measures the estimate.

Decided: `src/model/revenue.py` reads the sentence "Data up to FY2024 are actual figures" out of
the committed table footnote and refuses any later year, with the reason in the error. The pull
script fails loudly if that sentence ever stops appearing, so the two cannot drift apart
silently.

Alternative considered: a `LATEST_ACTUAL_FY = 2024` constant with a comment. Rejected because it
goes stale in March every year, silently, and the failure is a reconciliation against a budget
estimate that looks like a result.

## 2026-09-04. Revenue is computed from the wide table, and both bases are reported

Two choices inside the stage 3 arithmetic, both with a defensible alternative.

Source. Quota, successful bids and premium come from `quota-premium-monthly.csv` rather than
`coe-bidding-results.csv`. A-12 found two conflicting values and settled the wide table as the
reference, and the wide table also reaches back to 2002Feb where the long table starts at
2010-01. The alternative, the long table, is the more convenient shape and is what section 8
calls the spine of the reconciliation. Taking it would have imported a 23-fold error in the
January 2010 Category D premium.

Basis. Section 4.4 specifies quota times premium. What was actually paid is successful bids
times premium, since an undersubscribed exercise issues fewer COEs than it releases. Both are
computed and both are reported. The gap is 1.4 percent in FY2024, so the choice does not matter
for the gate, and reporting both costs nothing and makes the definition explicit.

## 2026-09-04. Stage 3 fails its gate, and the residual is recorded rather than closed

Computed revenue is 79.3 percent of the published line for FY2024. The build sequence says a
failure here is a pipeline bug. Four candidate bugs were checked and ruled out: a missing
category, fiscal versus calendar misalignment, the suspended 2020 exercises, and the source
defects in A-12 and A-13. The shortfall survives all four, is one-signed from FY2011 onward,
and is not sensitive to the choice of basis.

Decided: record the residual and what it most likely is, rather than adding a term to close it.
A renewal or taxi volume that makes the numbers agree would be a fitted plug, and this project
does not put an invented number in a config file and call it calibration. A-19 holds the
explanation and its falsification test, A-10 says what the shortfall costs the model, and O3 is
labelled bid revenue rather than government revenue everywhere it appears.

Alternative considered: proceeding as though the gate passed on the grounds that 79 percent is
close enough for a demonstration. Rejected. The gate exists to catch exactly this before
anything is built on top of it, and the honest version is more interesting than the clean one.

Second alternative considered: stopping the build here until renewal counts are obtained. Not
taken. The counts sit behind LTA DataMall, which needs an account key and is deferred under the
no-credential rule, and A-04 already needs the same files for the accumulator at stage 7. If
they get downloaded by hand for that, this row is answerable at the same time. Blocking week
one on a manual download that stage 7 will force anyway costs more than it buys.

## 2026-09-04. Stage 3 code sits in src/model, the gate sits in tests

Section 7 puts the revenue reconciliation under `/tests`. The arithmetic it runs on is O3,
total premium collected, which section 7 puts under `/src/model`.

Decided: split them. `src/model/revenue.py` computes revenue from the bidding record and
compares it against the published line, and is runnable so the numbers can be read without
running pytest. `tests/test_revenue_reconciliation.py` is the gate, and pins both the result
and the four pipeline checks that make the result mean anything.

Alternative considered: putting the whole thing in `tests/`, which is what section 7 says.
Rejected because O3 needs this arithmetic at stage 10 and importing it from the test package
would be worse. A new `src/validate` package was also considered and rejected: section 7 fixes
the layout and one more package for one file is not worth the drift.

## 2026-09-04. A-20 was tested on the source rather than on MOF

A-20 recorded that computed revenue runs above the published line before FY2010 and below it
after, with no cause. The obvious next move was an MOF document from that era. Not taken, and
not only because it is a manual download.

A break in a ratio can sit in either term. The term that matters for the rest of the build is
`quota-premium-monthly`, because it is the only source for 2002 to 2009 and that span is where
stage 6 would see elasticity drift if there is any. If the columns changed meaning at 2010, the
revenue divergence would be the least of it: the premium fit would read a data artefact as a
change in the world. If they did not, the pre-2010 span is usable and the revenue break is
somebody else's accounting.

Decided: audit the file. `src/ingest/verify_quota_premium.py` runs six checks and
`tests/test_quota_premium_table.py` holds them as assertions. None of them separates the two
eras.

The strongest of the six was not planned. The prevailing quota premium is published as the
moving average of the quota premium over the latest three months in which bidding was held,
which makes it a third column that has to agree with the premium column arithmetically.
Computed from the premium column it reproduces every published PQP to within 83 cents, in
100 percent of category-months, in both eras. That is a much sharper instrument than the
plausibility checks that were the plan, because three published columns would have had to be
rewritten together to fake it.

Alternative considered: fitting the premium series and looking for a structural break at 2010.
Rejected. It answers a different question. A break in a fitted relationship is consistent with
either a data artefact or a real change in the market, which is the confusion the audit exists
to remove, and stage 6 would then be reading its own input.

Cost of the choice: this establishes that the columns did not change meaning, not that the
pre-2010 values are individually right. There is no second table back there to check them
against value by value, which is what A-12 could do for the overlap. That limit is written into
A-21 rather than left implied.

## 2026-09-04. The registration check subtracts registrations that need no bid

COEs awarded against new registrations under the VQS looked at first like evidence against the
later era: the raw ratio sits near 1.00 before 2010 and falls to 0.81 by 2022. Reading that as
a data problem would have been wrong in an interesting way.

The gap is Category C. In 2022, 7,477 of 9,578 goods vehicle registrations were under the Early
Turnover Scheme, which issues a replacement COE with no bidding, against 2,017 successful
Category C bids. Taxis are the same shape since August 2012, when they moved to paying the
Category A prevailing quota premium. Both schemes post-date the 2010 break, so they make the
later era look worse for a reason that has nothing to do with the table.

Decided: report both the raw and the adjusted ratio, and subtract only the two registration
rows that are published as needing no bid. Adjusted, the ratio is 0.99 to 1.05 before the break
and 0.96 to 1.08 after.

Alternative considered: dropping the check, since it is a magnitude comparison rather than an
identity and a COE won in one month can be registered in the next. Kept, because it is the only
external series that covers both eras, and a check that would have caught a factor-of-two error
is worth having even if it would not catch a five percent one.

## 2026-09-24. A-20 re-tested on the source, and the absent second table was looked for

The semantic-mismatch hypothesis was worth a second pass: stage 2 found a wrong coverage claim,
two copy-down defects and a silent string coercion across these files, so a definitional
mismatch in the pre-2010 span was the cheaper explanation of A-20 than anything about how MOF
reported revenue in 2006.

It does not survive. The audit of 2026-09-04 reran unchanged, and two things were added that
were missing from it.

First, the premise that the computation switches sources at 2010 is not true of this code.
`src/model/revenue.py` reads `quota-premium-monthly` for every year of the series. The long
table is only ever a cross-check, and over FY2010 to FY2024 the two agree to the cent. One file
produces both sides of the break, so the level shift cannot come from a file switch, and any
data explanation would have to be a change inside that one file. That is what the six checks
test, and the sharpest of them, the prevailing quota premium identity, holds to within 83 cents
in 100 percent of category-months in both eras.

Second, A-21's stated limit was that no second table exists for the pre-2010 span. That was an
assumption. It was checked: the SingStat keyword index returns one table carrying bidding or
quota premium, and a sweep of all 4,629 data.gov.sg datasets returns no bidding-results dataset
other than the two already in section 8. The limit holds and is now a searched-for absence.

So A-20 stays a finding about the published revenue line. The practical effect is unchanged,
the target is used from FY2010 onward, and the 2002 to 2009 span is usable at stage 6.

Cost of the choice, stated plainly: the pre-2010 values still cannot be checked one by one
against an independent source, because no such source is published. The evidence that the span
is sound is internal consistency plus two external magnitude checks, not value-level agreement.
If stage 6 finds an elasticity break at some date in that span that is not in the A-11 break
table, this row is the first thing to revisit.

## 2026-09-24. Open: is total revenue the right target for O3, or is bid revenue

Not decided. Recorded now so the option is on the table when O3 is assembled at stage 10,
rather than being settled by default by whatever the code happens to compute.

The position. Computed O3 is bid revenue, quota times clearing premium summed across the five
categories, and it comes to roughly four fifths of the published Vehicle Quota Premiums line.
A-19 says the residual is payment at the prevailing quota premium with no bid attached, which
is renewals and, since August 2012, taxis. Stage 3 established that the gap is one-signed and
not a pipeline artefact.

The case for bid revenue being the right objective, not a shortfall to be patched. Renewal
revenue in a given year is a consequence of quota decisions taken about a decade earlier. The
vehicles renewing now got their COEs under settings that are not the settings this model
varies, so that component barely responds to `g_ab`, `g_c` or `theta` within the horizon the
frontier describes. An objective that is largely insensitive to the levers adds a constant to
O3 and changes the recovered weights without carrying information about the choice being made.
On this reading the fix is relabelling O3 as bid revenue and stating the scope, not hunting a
missing term.

The case against. The two components are not independent. Raising quota lowers the clearing
premium, the prevailing quota premium is a moving average of that same clearing premium, so
renewal revenue falls too and it falls because of the lever. The insensitivity above is about
the quantity renewed, which is set a decade back, not about the price paid, which is set now.
A lever that moves premiums moves both halves of the published line in the same direction, and
an objective covering only one half understates the revenue consequence of a quota change.

What would settle it. The size of the price channel relative to the quantity channel. That is
an empirical question and it needs renewal counts, which A-19 now has a route to. If renewal
volumes are small relative to bid volumes, or if the price elasticity of the renewal decision
is material, the two readings give different answers and the difference is measurable rather
than a matter of taste.

What is not in question either way. O3 as currently computed is bid revenue and must be
labelled as such wherever it appears, and the published line is not a calibration target for
it while the residual is unexplained. That part is A-10 and is not open.

## 2026-09-24. The validation rule is rewritten to what can actually be met

`CLAUDE.md` required three tests to pass before a frontier is trusted, one of them the revenue
reconciliation, which failed at stage 3 and cannot pass against FY2024. A rule that cannot be
met teaches later sessions to treat every rule as approximate, which is a worse outcome than
losing the test.

Decided: the gate is ZDT1 and DTLZ2 plus the accumulator backtest. The reconciliation stays
recorded as failed in A-10 and is not a gate. The rule now says so, and says not to cite it as
support or rescue it with a fitted term.

Alongside it, validation status in section 5.4 moves to the provisional list in section 0.1.
Recording that a test passed or failed is a factual update. Without that line, marking a
failure in the brief read as a design change needing the frozen-section protocol.

Alternative considered: keep three tests and redefine the third as bid revenue against a
target with renewals added back. Rejected for now. That target needs renewal counts that only
exist to 2017, and A-19's test of the mechanism is queued behind stage 4. If that test works,
a narrower reconciliation over FY2011 to FY2016 might come back as a check. It would not be the
test the brief specified, and it would be named differently.

## 2026-09-24. Section 4.1 names the wide table as the fit source, full span

Section 4.1 said to fit from "LTA bidding results ... from April 2002". The LTA long table as
published starts at 2010-01, so a literal reading of 4.1 produces a fit from 2010 and loses
the first eight years without anyone deciding to. Those are the years an elasticity drift would
show in.

Decided: 4.1 now says the fit runs from April 2002 on `quota-premium-monthly`, which A-21 audited
across the 2010 boundary. It also says what the audit does not cover, and that an unexplained
elasticity break inside 2002 to 2009 goes back to A-21 before it becomes a finding.

Alternative considered: fitting from 2010 on the long table, where there is a second source to
cross-check every value. Rejected. It trades eight years of the period the project most needs
for a value-level check on years that already agree to the cent across both tables.

## 2026-09-24. Stage 4 takes every Annex A the index lists, not eight to twelve

The build sequence asked for eight to twelve Annex A PDFs straddling the regime changes. That
number was set for extraction by hand, where each table costs time. The LTA newsroom index lists
every quota release from February 2020, the PDFs download without authentication, and the text
layer is clean enough to parse.

Decided: take all of them, 29 tables and three supplementary releases that are primary sources
for break dates. A continuous run of quarters is what showed the August 2022 regime, because the
window length changes from three months to six and then twelve in consecutive tables. A
straddling sample could have skipped the six-month quarters.

Alternative considered: hold to the stated number. Rejected, because picking which twelve would
have been a judgement with no upside once the rest were free.

Cost of the choice: 4.0 MB of committed PDFs, and a parser that has to cope with six years of
layout drift. Nothing before February 2020 is in the index, so May 2017 rests on later LTA
footnotes rather than its own announcement.

## 2026-09-24. pypdf added to read the Annex A tables

Section 7 fixes the stack and asks for a reason for anything else. The Annex A tables are PDFs,
and nothing already in the stack reads PDF text. pypdf is pure Python, has no system
dependencies, and is only imported by `src/ingest/extract_annex_a.py`.

Alternative considered: extract once by hand and commit a CSV. Rejected, because the extraction
could not then be re-run or audited, and the parser turned up faults a hand copy would have
carried silently, a number split across a space, a label wrapped onto a line that looks like
the next code.

## 2026-09-24. The Annex A parser keeps only the one reading the row's own total allows

The PDF text layer splits some numbers (`1 2,022` for 12,022, `7 1` for 71), leaves the
Category E cell blank on some lines and prints `-` for zero on others. A parser that picks a
plausible repair would be inventing numbers.

Decided: each line is read in tiers of increasing repair, the raw tokens first, and a reading
is accepted only if exactly one distinct set of values in that tier makes the categories sum to
the published total. Two that both satisfy it make the line ambiguous, and an ambiguous line is
left unread and reported. None ended up unread. 13 lines needed a repair, all of the split
number kind, and every repaired table still passes the table-level identity that total quota
equals its own subtotal lines.

Alternative considered: fixed column positions from the PDF layout. Rejected because the layout
drifts across six years and position extraction fails silently where the identity check fails
loudly.

## 2026-09-24. M650291 adopted as the deregistration series

A-16 asked two things before M650291 could replace the Annex A extraction. Both are answered.
It equals Annex A line B1 exactly, in every category of all 27 formula tables and across all
three regimes. It does not separate guaranteed deregistrations, and Annex A does from the August
2023 quarter.

Decided: M650291 is the deregistration series, added to section 8, with the Annex A guaranteed
deregistration line netted off from August 2023. Before May 2023 there was nothing to net.

Alternative considered: use Annex A's B1 directly as the series. Rejected. It is quarterly and
rolling, so it is a sum over overlapping windows rather than a series, and it starts in 2020.
M650291 is monthly from 1990, which the accumulator at stage 7 needs.

## 2026-09-24. The break table is a separate file and the brief's version is left visible

Stage 4 found the scan's break table missing a regime, one date a month out, and one row that
was three changes. The change protocol says new facts go to the register rather than into the
brief.

Decided: the verified table is `docs/break-table.md`, section 7's break table deliverable, with a
quoted primary source on every row. The brief's table is left as the scan recorded it, with a
note above the next section saying it is superseded and why, so the correction stays visible.

It deliberately does not decide which breaks become dummies in the premium fit. That is a stage
6 choice with defensible alternatives, dummies against regime splits against leaving
supply-side changes out because they should move quota and not the price response. It gets
made and logged there.

## 2026-09-24. Four Annex A cells recorded as published deviations, not tolerated

Checking the replacement line against its own printed formula found four category cells that
no rounding of the product reproduces, each off by at most 1.25 COEs. The tempting fix was a
tolerance of two, which would have made the check pass and the fact disappear.

Decided: the check stays exact up to rounding, the four cells are named in A-22 and pinned in
the tests, and a fifth appearing fails the suite. One explanation was tested, rounding the row
total and apportioning it, and it does not fit because some published totals are not a rounding
of the total product either. The mechanism is not recoverable from the table. What stage 10
needs from this is the tolerance to use when comparing its own formula against Annex A.

## 2026-09-24. May 2017 accepted as sourced from LTA's own later footnotes

The May 2017 break is dated by the Annex A footnotes, which are LTA documents from 2020 onward
stating when LTA changed its own formula. Stage 4 recorded that as a weak point because the 2017
announcement itself was not opened.

Decided: a footnote in which the agency describes a change it made is a primary source
regardless of when it was written. The row is verified and the weak point is closed.

Alternative considered: finding and opening the 2017 release. Not taken. It would confirm a date
that LTA already states in 27 tables and could only disagree if LTA's own later account of its
own formula were wrong, which is not a risk worth the time before the freeze.

## 2026-09-24. Stage 6 logs every break it includes and every one it leaves out

Recorded now so a later session cannot miss it. When the premium fit is specified, the decision
log gets one entry covering all ten rows of `docs/break-table.md`: selected as a dummy, handled
as a regime split, or left out, with the reason for each. The specification alone would show
what went in and hide what did not.

## 2026-09-24. The freeze applied retroactively to 29 August

The brief froze at the end of week one, 29 August. It was never applied, and findings kept
entering the build for four weeks. Applied now, retroactive to that date, on the user's
instruction.

What stays: everything already in the build, stages 2 to 4 and the brief edits made through
today. What goes post-freeze and is not adopted: the A-19 renewal test and the two revalidation
datasets (F-01), the O3 framing question (F-02), and the cause of the A-20 break (F-03).

One reading had to be chosen, and it could have gone the other way. Stages 5 to 9 have not run,
so they all run after the freeze. Read literally, "findings do not enter the build at all"
would stop a stage 5 failure from triggering the lever redesign the build sequence prescribes
for it, which makes the rule unmeetable. Decided: each stage runs as specified, including the
on-failure branch it names, because that branch is part of the frozen plan. Anything beyond
it is post-freeze. The alternative, treating any stage 5 to 9 outcome that changes the build as
post-freeze, would mean a failed gate could only be written up and never acted on. Raised with
the user for confirmation.

F-02 closes the open O3 option from earlier today by default rather than on its merits. That is
a consequence of the freeze and is stated as such in the row.

## 2026-09-24. The brief records the calendar as it happened

Planned: three weeks from 23 August. Actual, at 24 September: four working days across 33
calendar days. Recorded in section 10 of the brief and in the case study, which carries the
real timeline rather than the intended one.

## 2026-09-24. Stage 5 runs on the injection fallback because theta cannot be modelled

Section 3.1 and A-08 both say: if `theta` proves unmodellable because car demand by power output
is not published, fall back to a discretionary injection lever. It is not published. The SingStat
keyword index has no table of cars by power output or engine capacity, and a sweep of all 4,629
data.gov.sg datasets finds none either; the nearest is new car registrations by make, with no
power field. With nothing to map a kW threshold onto a demand share, `theta` has no policy
setting to vary.

Decided: the gate is run on `g_ab`, `g_c` and injection, as the plan specifies. The injection
lever is the Annex A redistribution and injection line, bounded by the largest quarterly total
printed, 5,155, and allocated across categories in the shares Annex A has used.

Alternative considered: keep `theta` as an abstract Category A share of car demand, anchored at
the observed share of bids received. Kept as a comparison run only. It shows what the lever set
would have looked like, and it cannot carry the gate, because a share with no threshold behind
it is not a policy anyone can set, and section 5.3 needs the current policy located in the same
space.

This is the plan's own branch, run after the freeze, so under the freeze reading of 24 September
it is not a post-freeze change.

## 2026-09-24. Placeholders live in config/placeholders.toml

CLAUDE.md says a value with no fit and no source goes in config, marked as an assumption, with a
register row and a sensitivity sweep. There was no config directory. Section 3.3 already speaks
of "config" for constraints.

Decided: `config/placeholders.toml`, read with the standard library's `tomllib`. Each value has
a comment saying it is an assumption, the register row is A-23, and stage 5 sweeps it. The file
says that nothing past stage 5 may read it.

Alternative considered: constants at the top of the stage 5 module. Rejected, because a value in
code reads as settled and a value in a file called placeholders does not.

## 2026-09-24. Stage 5 measures the front on the NSGA-II front, not on a random sample

Three measurements were planned: the rank of the Jacobian, how much of each objective total
quota explains, and the dimension of the front by local principal component analysis. The first
sweep took the front as the non-dominated points of a random sample of 4,096 policies.

That measure turned out to be biased. The non-dominated points of a random sample sit near the
front rather than on it, and the scatter reads as a second dimension. Combinations whose NSGA-II
front ratio was 0.02 to 0.05, plainly curves, gave 0.09 to 0.14 from the sample, and one gave
0.63 against 0.20. The sweep was re-run on NSGA-II fronts, 200 generations each, and the sample
measure dropped.

Alternative considered: keep the sample and use more points. Not taken. The bias comes from the
sample being random, not from it being small, and the optimiser the project already validated at
stage 1 finds the front directly.

## 2026-09-24. Stage 5 reads its gate on O1 and O3 over the decision categories

O1 over all five categories falls when quota moves to a cheap category, whether or not any buyer
pays less (F-04). Under the injection lever, whose allocation includes motorcycles, that turns a
curve into a surface on one side of unit elasticity.

Decided: stage 5 reports both category sets and reads the gate on A, B and C, so a composition
effect cannot pass it.

Alternative considered: read it on all five, as the published revenue line counts. Rejected for
the gate, because the question is whether the levers trade the objectives off against each
other, and a trade-off that exists only because motorcycles are cheap is not one a policy maker
faces.

## 2026-09-24. Stage 5 gate not met; next step open

Under the injection fallback, with O1 and O3 over the decision categories, the front is a curve
when the premium elasticities are weaker than -1 and a surface when enough of them are
stronger. A-08 has the numbers. The build sequence says not to proceed to the fits with a lever
set that already collapses, and to redesign the levers. The injection fallback it names has
already been used, and this set does not already collapse: it collapses on one side of a number
nobody has estimated yet.

Not decided. The options, for the user:

1. Estimate the current-regime premium elasticities for A, B and C first, which is the core of
   stage 6, and let the result decide. Stronger than -1 and the plan continues. Weaker and the
   lever set collapses and needs redesign anyway. Costs part of stage 6 now instead of later,
   and runs a fit on a lever set the build sequence would not yet trust.

2. Reconsider the variable set now, the plan's remaining branch. What `theta` had and injection
   lacks is a way to move revenue at a given total quota. Two levers in published data would do
   that: the split of the injection line between Categories A and B, which LTA already varies
   from quarter to quarter, and the 10 percent Category E contribution rate in the quota
   formula. Neither has been tested. Each is a change to the decision variables, which the
   brief lists as provisional, and each is roughly half a day to put through stage 5 again.
   Estimates, not measured.

3. Accept a curve if stage 6 lands on the weak side, and change what the project claims. A
   curve front makes the ternary weight map degenerate, which touches the inverse weight query
   and its rendering. Both are frozen, so this one is raised rather than acted on.

Option 1 does not rule out option 2. It only orders them.

## 2026-09-24. Option 1 run first, as sequencing only

The user chose to fit the Category A and B premium elasticities before deciding anything about
the lever set. Recorded as an ordering, not a decision on option 2, which stays open. The lever
set and the stage 5 specification are not changed until the numbers exist.

What the fit can and cannot settle, stated before it runs. It cannot make `theta` a real lever:
`theta` failed at stage 5 because no published data maps a power threshold onto a demand share,
and no elasticity supplies that mapping. It can settle two other things. First, whether `theta`
would move the objectives at all if it could be set: at the reference quarter, Category A and B
revenue per unit of demand share are nearly equal, 1,589 and 1,615 million dollars, so theta's
first-order effect on revenue nearly cancels unless the two elasticities differ. Second, whether
the injection fallback's front is a curve or a surface, which stage 5 found turns on which side
of -1 the elasticities fall.

## 2026-09-24. The elasticity fit's specification, declared before it runs

Declared here and committed before any estimate is looked at, so the reported number cannot be
the one that happened to look best.

Form, section 4.1: ln P = a + b ln Q, per category, one row per bidding exercise, clearing
premium and exercise quota from `quota-premium-monthly`.

Windows, all ending at the last exercise on file, July 2026:
- W1, from May 2022. The primary window. The Category A definition has not changed since the
  110 kW threshold for electric cars took effect in the first May 2022 exercise, and section 4.1
  says to build the frontier on the current regime.
- W2, from February 2023, the four-quarter formula.
- W3, from February 2014, the 97 kW criterion. Longer, and crosses more breaks.

Specifications:
- S1, the form above with no controls. Primary.
- S2, adding a linear time trend.
- S3, first differences between consecutive exercises.

Standard errors: Newey-West, 6 lags, one quarter of exercises, because quota is set per quarter
and errors within a quarter are not independent.

Primary estimate: S1 on W1. All nine are reported. If they disagree about which side of -1 the
elasticity sits, that disagreement is the result.

Breaks, every row of `docs/break-table.md`, as the stage 6 instruction requires. None enters as a
dummy.
- Rows 1 to 5, April 2002 to the 2020 suspension: before W1 and W2 starts. Inside W3, rows 4 and 5
  are supply-side and are left out as dummies for the reason below. Row 3, February 2014, is W3's
  start.
- Row 6, May 2022, the electric car threshold, a change to Category A's definition: handled as a
  regime split, by starting W1 there.
- Rows 7 to 10, August 2022, February 2023, May 2023 and February 2025: supply-side changes to
  how quota is computed or topped up. Left out. They move quota, which is the regressor, and a
  dummy for any of them would absorb the quota variation that identifies b. February 2023 is
  also W2's start.

Known weakness, stated before the numbers: quota is set once a quarter, so W1 has about 17
distinct quota levels per category however many exercises it covers. The estimate is identified
from those, not from roughly 100 exercises.

## 2026-09-24. Option 1 result: the declared primary is wrong-signed, and no estimate is stronger than -1

`python -m src.fit.premium`, the grid declared in the previous entry, unchanged. Pinned in
`tests/test_premium_fit.py`.

Categories A and B side by side, window from May 2022:

                                   Category A                Category B
    S1, no controls, primary       +0.223 [+0.098, +0.348]   +0.062 [-0.082, +0.207]
    S2, linear trend               -0.412 [-0.569, -0.255]   -0.472 [-0.754, -0.190]
    S3, first differences          -0.264 [-0.391, -0.137]   -0.435 [-0.863, -0.007]

The declared primary is a bad fit and is reported as one. Category A's elasticity is positive,
premium rising with quota, and B's is indistinguishable from zero. Quota and premiums both rose
from 2024 to 2026, and a specification with nothing to absorb a demand shift reads that as a
positive elasticity. It is not replaced by the specification that looks right. S2 is not
promoted to primary here; choosing the stage 6 specification is stage 6's job.

What the fit was run for does not depend on which specification is right. Across all 27 cells,
A, B and C in three windows and three specifications, no estimate is stronger than -1. One
interval reaches past it, B on the window from February 2014 with no controls, point -0.836.
Every other interval sits wholly on the weaker side. Category C, run on the same grid because
stage 5 showed the injection verdict turns on it once A and B are weak, runs -0.32 to -0.01.

A correction to the previous entry. It said the window from May 2022 has about 17 distinct quota
levels per category. It has 84 for A, 78 for B and 70 for C. Quota is set once a quarter, but
exercise quota also moves within a quarter, because quota not taken up in one exercise is added
to later ones. That carry-over depends on demand, so part of the quota variation the fit uses
is not exogenous. Recorded, not chased.

## 2026-09-24. What option 1 settles

`theta`. Dead on both counts. It cannot be set, because nothing published maps a power threshold
onto a demand share, and the fit does not change that. And if it could be set, it would barely
move anything. At the reference quarter, theta's effect on A and B revenue per 0.05 of demand
share is between -0.3 and -0.9 percent in the primary window under every specification, with a
95 percent interval that includes zero every time. For scale, `g_ab` at 1 percent moves the same
revenue by 8.3 percent. Categories A and B are priced too alike and respond too alike for moving
demand between them to trade cost against revenue.

The injection fallback, with the fitted elasticities in place of the placeholders, same stage 5
model and lever set, NSGA-II front ratio with O1 and O3 over A, B and C:

                              goods vehicle PCU   1.0     1.5     2.0     3.0
    S2 elasticities                               0.113   0.028   0.032   0.035
    S3 elasticities                               0.133   0.092   0.134   0.076
    S1 elasticities, wrong-signed                 0.431   0.530   0.564   0.414

Under the two specifications with a negative sign the front is a curve, or within reach of one,
at any road load for goods vehicles above a car's. Under the primary it is a surface, and that
surface exists because Category A's premium rises with quota in a fit already reported as bad.
It is not counted. Stage 8 is the formal version of this check and would repeat it on whatever
stage 6 settles.

Option 2 read off the same numbers, not tested. A lever that reallocates quota at a fixed total
only trades cost against revenue if categories differ in what one more COE adds to revenue,
premium times one plus b. Between A and B it is 73.9 against 67.5 thousand dollars under S2, and
92.5 against 72.2 under S3: the same weakness as `theta`, so splitting the injection line between
A and B would be thin. Category E is 114.4 and 128.1, well above A, B and C, so the Category E
contribution rate would move revenue at a fixed total. But E's elasticity near zero is most
likely the demand spillover from B that A-07 leaves unmodelled, and that lever's second dimension
would rest on exactly that channel.

## 2026-09-24. Option 3, costed for the gate

Option 3: accept that the front is a curve and write up why, rather than build new levers. What
it changes in the frozen items, and roughly what it costs. Estimates, not measured.

Three objectives. Kept, and computed as specified. On the front, though, cost and revenue move
together: with every elasticity between -1 and 0, more quota lowers the premium and raises
revenue at once. The trade-off that survives is congestion against quota. Nothing in code
changes. What the output says about the three changes.

The inverse weight query. The code is unchanged and still runs. Its answer shrinks. With cost and
revenue aligned along the front, any split of weight between them picks the same policy, so the
query recovers one number, the weight on congestion against the combined weight on cost and
revenue, and not three. Section 5.3's "report the revenue weight as a finding" cannot be done,
by era or at all. That is the project's headline claim, and it goes.

The ternary rendering. The code is unchanged. The map comes out banded, the winning policy set by
one ratio, and needs an annotation saying why. About a quarter of a day.

Not frozen, but following from the above: the headline claim in section 0, section 5.3, the
README's "recovered weights" and a case study section on why the frontier collapsed. About half
a day to a day of writing.

Total: about 1 to 1.5 days, all writing and annotation, no engine or architecture change. It does
not save stages 6 to 9. Stage 7 is one of the two remaining validation gates, stage 9 puts O2 on a
calibrated axis, stage 6's elasticity path is a result in its own right, and stage 8 would
confirm the curve on fitted values. The larger cost is not in days: the question the project was
built to answer, what weight the policy implies for revenue, stops being answerable by this
model. What can still be said is that under current elasticities, affordability and revenue are
not in tension through quota, and the only live trade-off is road space against both.

## 2026-09-24. Drift test declared before it runs

The three windows in the declared grid are nested, so comparing them cannot show drift: the
window from May 2022 is inside the window from February 2014. To answer whether the premium's
response to quota has changed, the fit is split into two periods that do not overlap. Declared
here and committed before it runs.

- P1, February 2014 to April 2022, from the 97 kW criterion to the month before the electric car
  threshold changed.
- P2, May 2022 to the last exercise on file, identical to W1.

All five categories, specifications S1, S2 and S3 as declared before, Newey-West errors with 6
lags. The change is b in P2 minus b in P1, with standard error the root of the sum of the two
squared standard errors, the periods being separate samples.

Reading rule, fixed now. The brief's hypothesis in section 4.1 is that buyers came to absorb the
premium as a cost of ownership, so demand became less responsive to price. In terms of b that is
the premium moving more per unit of quota, b more negative in P2 than in P1. A drift is reported
where the 95 percent interval on the change excludes zero, in either direction, and a result
that depends on the specification is reported as depending on it.

Every break row placed as in the earlier declaration. Row 6, May 2022, is the split itself. The
2020 suspension, row 5, falls inside P1 and is left out as a dummy, being a supply shock that
moved quota.


## 2026-09-24. Drift test result, and the three windows side by side

Run as declared above. `python -m src.fit.premium --drift --categories ABCDE`.

The drift test. Change is b from May 2022 onward minus b from February 2014 to April 2022.

| Cat | S2 change, 95% interval | S3 change, 95% interval |
|---|---|---|
| A | -0.107 [-0.321, 0.108] | -0.112 [-0.325, 0.100] |
| B | +0.060 [-0.293, 0.414] | -0.351 [-0.812, 0.110] |
| C | -0.010 [-0.183, 0.164] | -0.055 [-0.137, 0.028] |
| D | +0.025 [-0.371, 0.421] | -0.821 [-2.112, 0.470] |
| E | +0.487 [0.203, 0.772] | +0.042 [-0.112, 0.197] |

Under S1, every category shows a significant change: A, B, C and E toward the premium moving
less per unit of quota, D toward more. S1 is the specification already reported as wrong-signed
in the recent window, and its drift is the same trend confound read a second time. Not used.

Under the two specifications that fit, no change in A, B or C that the intervals can distinguish.
The S3 point estimates for A, B and C all lean the way brief 4.1 hypothesised, and B's is the
largest, but each interval includes zero. E under S2 moves the other way, and E's recent
estimates are near zero in every specification, which is more likely the spillover from B that
A-07 leaves unmodelled than a change in E's own demand.

The three windows, trend and first-difference specifications, for comparison. They are nested,
which is why they cannot show drift on their own: W1 sits inside W2's span and both inside W3.

| Cat | W3 from Feb 2014, S2 / S3 | W2 from Feb 2023, S2 / S3 | W1 from May 2022, S2 / S3 |
|---|---|---|---|
| A | -0.285 / -0.163 | -0.483 / -0.272 | -0.412 / -0.264 |
| B | -0.680 / -0.165 | -0.655 / -0.475 | -0.472 / -0.435 |
| C | -0.254 / -0.061 | -0.234 / -0.069 | -0.307 / -0.109 |
| D | -0.746 / -0.249 | -1.111 / -1.540 | -0.829 / -1.005 |
| E | -0.678 / -0.046 | +0.062 / +0.029 | -0.115 / -0.009 |

What this settles. The user's instruction was that if the windows showed flattening, that
becomes a headline finding and goes into section 5.3 in place of the weight recovery. They do
not show it. There is no change either way that the declared test can distinguish for A, B or C.
Section 5.3 therefore reports the hypothesis as neither supported nor ruled out, and carries the
level finding, not a drift finding. The option not taken: reading the S3 point estimates, which
lean the hypothesised way, as weak evidence of drift. Rejected because the reading rule was fixed
before the run, and it says an interval that includes zero is no change.

What holds across all of it. In A, B, C and E no estimate, in any window, period or specification,
has the premium falling faster than quota rises. D does. In the two recent windows every D
interval reaches -1, and the point estimates run -0.83 to -1.54.

## 2026-09-24. The headline says "price-elastic", not "inelastic"

The user's statement of the first finding was "COE demand is inelastic across every category,
window and specification tested". Two corrections before it went into the brief.

The term. What the fit measures is b, the percentage change in premium per 1 percent change in
quota, from the inverse demand curve. Every usable estimate for A, B, C and E has b between -1
and 0. Demand elasticity, the percentage change in quantity demanded per 1 percent change in
price, is 1/b, which is then more negative than -1. In the standard term that is price-elastic
demand. Calling it inelastic reverses the term, and a reader who knows the term would read the
claim backwards. Brief section 4.1 had the same reversal ("Inelastic demand means added quota
barely moves price") and is corrected, with a note saying so. The alternative was to keep the
user's wording as "the premium is inelastic with respect to quota", which is correct usage for
b. Not taken because "inelastic" next to "demand" invites the reversed reading, and the headline
is stated in plain terms first, the premium moving less than proportionally with quota, with the
standard term second.

The scope. "Every category" is not true. Category D is the exception in the recent windows.
Section 0 says A, B, C and E, and names D.

The substance of the finding is unchanged by either correction. It is what drives findings 2 and
3: with b between -1 and 0, revenue rises with quota.

## 2026-09-24. The framing finding is worded to what the sources support

The user's second finding was that affordability and revenue are not in tension, "so the public
framing that opposes them is wrong". Written into section 0 as "a framing that sets the two
against each other, in which tight quota serves revenue at the buyer's expense, does not hold
under these estimates".

Two reasons for the narrower wording. First, CLAUDE.md requires a primary source for every
claim, and the project has not collected one showing who holds the opposing framing or in what
words. Asserting that "the public framing" is wrong needs that source; describing the framing and
saying it does not hold does not. Section 5.3 says the case study needs the source before it
names anyone. Second, the finding is on bid revenue from a reduced-form fit. Renewal revenue is
outside the model (F-02). The wording keeps that scope visible.

The option not taken: stating it as the user phrased it and sourcing it later. Rejected because
the sourcing rule is non-negotiable in CLAUDE.md and the brief is the document most likely to be
quoted.

## 2026-09-24. Post-freeze amendment to frozen items, under option 3

**This is a change to frozen items after the freeze.** Recorded explicitly as one, as the change
protocol requires for anything frozen.

What changed:

- **The inverse weight query** (frozen). Code unchanged. Its stated output changes from a region
  on the three-weight simplex, with a revenue weight read off as the finding, to one ratio: the
  weight on congestion against cost and revenue combined, reported as a band.
- **Three objectives** (frozen). Kept and computed. Reported as two that move together on the
  front, plus congestion.
- **The ternary rendering**, section 9 View 2. Code unchanged. Rendered banded with a fixed
  annotation, and no longer the headline.
- **The headline claim**, section 0. Replaced with three findings. The original wording is kept
  in the brief as a quoted record.
- **Section 5.3**, rewritten. Section 5.2 gains a note that normalisation now matters more.
- **Section 6** gains a sweep plan built around the congestion parameters. **Section 4.3** and
  A-09 record that O2 is load-bearing.
- **README** and the case study updated to match.

Not changed: the argument in section 1, the COE scenario, NSGA-II, static architecture. The
argument survives the collapse. On a curve, a policy off the front has still failed, and
differently weighted policies still sit at different points on it.

The reason. Stage 5 found the front is a surface under the injection fallback only if premium
elasticities are stronger than -1. Option 1 fitted them: none is, for A, B or C. `theta`, the lever
that could have added a dimension, cannot be modelled and would move car revenue by under 1
percent per 0.05 of demand share if it could. The alternatives were option 2, new levers such as
the Category E contribution rate, and holding the headline claim while the weight query returned
a degenerate answer. Option 2 was costed, stays open, and was not run, on the user's instruction.
Holding the claim was not considered acceptable: the brief says a degenerate frontier is a
finding and gets reported as one. The user chose option 3.

Cost, estimated at the gate as 1 to 1.5 days of writing and annotation. The writing in this
commit series is most of it. The ternary annotation is written into the brief and is built at
stage 12 or 15.

## 2026-09-24. O2 is load-bearing, and stage 9 moves up

With cost and revenue aligned, O2 is the only objective that trades against anything, and the
one number the weight query still recovers depends directly on how O2 is scaled. A-09 expected O2
to be the weakest objective. It now carries the whole trade-off. A-09's status is unchanged;
its Notes say so.

Sequencing, within the frozen plan. `docs/BUILD_SEQUENCE.md` gains a critical path: stage 7, then
stage 9, then the rest of stage 6 (break dummies, with the breaks selected and left out reported,
and the elasticity path), then stage 8 as a confirmation and the first cut if time runs short. No
stage is added or dropped, and no on-failure branch changes.

Alternatives. Stage 6's remainder before stage 9, the original order. Not taken: the option 1
grid and the drift test already answer the part of A-01 that decided option 3, and the weight
query now depends on O2 more than on anything stage 6 has left to settle. Stage 9 before stage 7.
Not taken: stage 7 is a validation gate and O2 is built on its output, and the user named stage 7
next.

The sweep in section 6 is planned around BPR `alpha` and `beta`, the base volume to capacity
ratio, capacity with and without the 2023 to 2024 lane-km jump, goods vehicle road load from 1.5
to 3 PCU with 1.0 as a control, the horizon, and the fitted elasticity grid. The output is the
curve as a band and the recovered ratio as a range. A wide band is an acceptable result and gets
shown as one.

## 2026-09-24. Stage 7 backtest, declared before it runs

Brief 4.2: "prior population, minus deregistrations, plus released quota", run forward over the
record and compared with the published population. A-04 is the gate. Declared here and committed
before any of it runs, so the reading cannot be fitted to the result.

Data, all committed: `vqs-population-monthly` (SingStat, stock by VQS category, from May 1990),
`vqs-new-registrations-monthly` (to January 2026), `vqs-deregistrations-monthly` (M650291, to
August 2026) and `quota-premium-monthly` (quota and successful bids per exercise, from February
2002).

Three levels.

- **L1, the flows against the stock.** P(t) = P(t-1) + R(t) - D(t), published registrations and
  deregistrations only, per category (A, B, C, D, taxis, exempted) and for the VQS total. A data
  check, not the model. Residuals here mean the published stock is not the accumulation of the
  published flows: conversions, reclassification, or a definition gap. L2 is read in light of it.
- **L2, the brief's accumulator.** P(t) = P(t-1) + Q(t) - D(t), Q the quota released, first and
  second bidding summed, February 2002 onward. Category E has no stock of its own: an E COE
  registers a car or a goods vehicle. So L2 runs on A, B and C together with E's quota, and on D
  alone, which E cannot register. The total A to D is reported too. Taxis draw on the car quota
  through an Annex A adjustment and are left out of both sides; that is a known mismatch and is
  named in the result. A variant with successful bids in place of quota released is reported
  alongside, because unallocated quota rolls forward and never becomes a vehicle in the month it
  is released. Quota released is primary because it is what the model's levers set.
- **L3, A-04 as worded.** Stock against the sum of the previous 120 months of registrations.
  Renewals push stock above it, early deregistration below. A diagnostic. The model does not use
  a rolling decade: over the horizon it assumes replacement quota matches deregistrations, which
  L2 tests directly.

Metric. The model evaluates policy over a 5-year horizon (`config/placeholders.toml`), so the error
that matters is over 5 years, not cumulated over 24. For every 60-month window, the accumulator's
change in stock minus the published change, as a share of the published stock at the window's
start. Reported: median and maximum absolute error, and the worst window.

Reading rule, for L2 on quota released. It passes if the maximum absolute 60-month error is at
most 1.25 percent of stock. Where that comes from: the smallest nonzero growth rate LTA has set is
0.25 percent a year (Category C, which the Annex A footnote from February 2018 says "will
remain" at that rate; `docs/break-table.md`), which adds
(1.0025^5 - 1), 1.25 percent, over 5 years. An accumulator that errs by more than that cannot
distinguish the smallest growth setting actually used from zero. The alternative considered was
a tolerance tied to the lever bounds, 3 percent a year and so about 16 percent over 5 years. Not
taken: it would pass an accumulator that cannot resolve the policy that is actually in force.
The median is reported so a single bad window, the 2020 bidding suspension most likely, is
visible as such rather than hidden or decisive. If the maximum fails and the median passes, the
result is reported as that, with the windows named, and the gate is not called passed.

On failure, as stage 7 says: the population model is wrong and O2 is built on it. Stop at the
gate either way. Renewal counts from DataMall stay deferred and the post-freeze renewal datasets
(F-01) are not used.

## 2026-09-24. Stage 7 result: the accumulator on quota released fails the gate

Run as declared. `python -m src.model.accumulator`, tests in `tests/test_accumulator.py`.

**L1, published flows against published stock.** Since 2002, registrations minus deregistrations
reproduce the published change in stock to within 0.21 percent of stock over every 60-month
window, in each of A, B, C and D. The VQS total reconciles to within 0.08 percent across the whole
record from 1990. Before 2002, A and B separately miss by up to 4.6 percent in windows from 1994,
in opposite directions, which looks like vehicles moved between the two categories; exempted
vehicles miss by up to 21 percent. Neither is in L2's span. The data is sound. What follows is
not a data problem.

**L2, the brief's accumulator, quota released in.** Fails.

| Group | Windows | Median abs error | Max abs error | Worst window |
|---|---|---|---|---|
| A+B+C with E's quota | 233 | 2.87% | 4.65% | from Sep 2015, -4.65% |
| D | 225 | 1.95% | 6.36% | from Nov 2014, +6.36% |
| A to D with E | 225 | 2.18% | 4.07% | from Jan 2003, +4.07% |

Tolerance 1.2563 percent. Even the median fails in every group. With successful bids in place of
quota released, medians are 2.91, 0.86 and 2.38 percent and maxima 5.34, 4.86 and 3.83. Unused
quota is not the explanation.

Because L1 holds, L2's error is the gap between quota and registrations over the window. What the
decomposition shows, as a description and not a tested mechanism:

- A, B and C with E. Quota runs ahead of registrations in the 2000s, every window starting before
  2008 positive, up to +3.96 percent. From windows starting in 2013 it runs behind, every one
  negative, down to -4.65 percent. Registrations of Category C vehicles under the Early Turnover
  Scheme begin in May 2013, are published as their own row, and amount to 3.7 to 5.2 percent of
  stock over the windows where the gap is largest. Annex A names "replacement of commercial
  vehicles under the Early Turnover Scheme" as an adjustment to quota. That is consistent with
  those vehicles entering the stock outside the bidding. Taxi registrations, 4.2 to 4.5 percent of
  stock in the early windows, are of similar size to the positive gap then, and Annex A adjusts
  quota for taxi population change. Neither was tested.
- D. Motorcycle quota exceeds motorcycle registrations in every era, and successful bids exceed
  them by 3.5 to 4.9 percent of stock in the windows since 2014. No explanation found.

**L3, A-04 as worded.** The stock is not a rolling decade of registrations. Stock over the previous
120 months of registrations runs from 0.77 in March 2009 to 1.36 in April 2000. The model does not
use a rolling decade, so this falsifies the wording of A-04 without touching the model.

**Two handling corrections, reported with the result.** First, the quota table leaves April to June
2020 blank. The first run read them as missing and dropped every window touching them, 63 of 233
for A, B and C. No exercise was held, so no quota was released: they are now zero, with LTA's
resumption release cited in the code. With them dropped, the result was the same, a median of 2.16
percent and a maximum of 4.41 for A, B and C. Second, the declaration and first config wrote the
tolerance as 1.25 percent; (1.0025^5 - 1) is 1.2563 percent. It is now set exactly. Neither
changes the reading.

**Reading.** By the declared rule, the gate is not passed. Stage 7's on-failure branch says the
population model is wrong and O2 is built on it. The stage names no remedy, so any fix would be
a change to the build after the freeze. It is raised, not made. The mechanism above is F-06.

What is and is not affected, as reasoning, not a test. The inflows outside the bidding do not
depend on `g_ab`, `g_c` or the injection lever as the model defines them. If that holds, the error
shifts every policy's road load by about the same amount, which is a monotone change to O2 and
cannot change which policies are on the front. It does move where the curve sits and how the
weight query reads it, which is the one number option 3 still recovers.

## 2026-09-25. Stage 7 gate: option 1, accept the accumulator error as a limitation

The user's decision at the stage 7 gate. The accumulator is not rebuilt. Its error goes into the
congestion sweep as a road load offset, plus and minus 2.87 percent (median) and 4.65 percent
(worst window), the A, B and C figures from the backtest. Brief section 6 records it.

The reasoning accepted is the one given at the gate: inflows outside the bidding do not respond to
the levers, so the error offsets every policy by about the same amount and shifts the recovered
ratio, not the ordering. F-06 records that this is assumed and untested.

The user also stated that the 2 to 3 percent median error sits inside the uncertainty A-09 assigns
to the BPR exponent. Recorded in F-06 as assumed. At the time A-09 carried no number, so the
comparison is made in the stage 9 result, where the effect on O2 of a 2.87 percent change in road
load is set against the effect of the fitted exponent's interval. Comparing a percentage error in
volume with an interval on an exponent directly would not mean anything; the common currency is
O2.

Alternatives, from the gate: rebuild the accumulator with ETS and taxi inflows (about half a day,
a post-freeze change to the build, and no help for the motorcycle gap), or treat the failure as
blocking. Not taken.

A-04's status now states the finding in numbers: the stock is not a rolling decade of
registrations, and the ratio of stock to the previous ten years of registrations runs 0.77 to 1.36
since 2000.

A reporting rule for the sweep, set by the user: if the band is too wide for the frontier's shape
to be told apart from noise, say so and do not present the central estimate as the result. The
test for that is declared before stage 14 runs, not after.

Next: stage 9.

## 2026-09-25. Stage 9 congestion calibration, declared before it runs

Brief 4.3 and stage 9: calibrate BPR against the annual peak-hour speeds and lane-km, and report
the interval on the exponent honestly. Declared here and committed before any fit is looked at.

**What can be identified.** BPR in travel-time form: pace = p0 (1 + alpha (V/C)^beta), pace the
inverse of speed, p0 the free-flow pace. No traffic volume is published, so V is proxied by
vehicle stock and V/C = k x, with x = PCU-weighted stock per lane-km and k an unknown scale. Then
alpha and k enter only as a = alpha k^beta, and the fit can identify p0, a and beta, not alpha and
the base volume to capacity ratio separately. O2 = pace / p0 = 1 + a x^beta, so it needs exactly
a and beta. Nothing O2 uses is lost; the base V/C placeholder of stage 5 stops being a separate
parameter.

**Estimation.** For fixed beta the model is linear: pace = c0 + c1 x^beta, with p0 = c0 and a =
c1 / c0. Profile over beta on a log-spaced grid from 0.1 to 20, OLS at each point. The 95 percent
profile interval for beta is every grid value with (SSR(beta) - SSR_min) / (SSR_min / (n - 3))
at most the F(1, n - 3) 0.95 quantile. Errors are treated as independent. An annual series is
likely autocorrelated, so the interval is if anything too narrow, and that is stated with it.

**Data.** `peak-hour-speed-annual` (LTA, 2004 to 2025, expressway and arterial), `public-roads-annual`
(lane-km by road class), `vqs-population-monthly`. Stock is the annual mean of the monthly stock,
because speeds are annual averages. From 2020 the speed series is published to whole km/h,
earlier to 0.1; noted, not corrected.

x per road class: stock of A, B, C, D and taxis, weighted car 1.0, taxi 1.0, motorcycle 0.5, goods
vehicle and bus 2.0, divided by that class's lane-km. The weights are the stage 5 placeholders,
copied into `config/congestion.toml` with their assumption flag, since the placeholder file is
not read after stage 5. Exempted vehicles are left out, as the model leaves them out.

**Fits.** Expressways and arterial roads separately. For each, all years as primary, and 2020 and
2021 excluded as a variant: in those years traffic fell with the pandemic while stock did not, so
stock stops being a proxy for volume. For expressways, capacity as published, and capacity held
at the 2023 figure for 2024 and 2025, since the 40 percent jump looks like reclassification. Both
run, neither picked. Six fits in all.

**Reading rule.** In each fit beta counts as identified if both hold: the best fit has c1 > 0, pace
rising with load; and the profile interval is bounded inside the grid, not reaching 0.1 or 20.
Reported with every fit: beta and its interval, whether the conventional 4 lies inside it, a and
p0 at the best fit, implied free-flow speed, O2 at the latest year, and RMSE in km/h (A-05's test).

If beta is not identified in the primary fits, A-09 resolves to accepted-as-limitation, as stage 9
anticipates. The range the sweep then uses for beta is set at the gate as an assumption with a
register row, not chosen here and not chosen from the fit.

**The F-06 comparison.** The recovered ratio scales with how steeply O2 rises with road load. At the
latest year's x, compare the slope dO2/dx across the beta interval, with a and p0 refitted at each
beta, against the slope at the best beta when x is offset by plus and minus 2.87 percent. The
user's reasoning holds if the offset's range sits inside the beta interval's range. If beta is not
identified, the comparison is made against whatever range the gate sets, and reported as that.

## 2026-09-25. Stage 9 result: the published data do not identify the BPR curve

Run as declared. `python -m src.fit.congestion`, tests in `tests/test_congestion_fit.py`.

| Road | Variant | n | Best beta | 95% profile | Pace rises with load | Bounded | Free-flow km/h |
|---|---|---|---|---|---|---|---|
| Expressway | all years, published capacity (primary) | 22 | 0.10 | [0.10, 6.05] | no | no | 18.3 |
| Expressway | no 2020-21, published capacity | 20 | 0.10 | [0.10, 7.01] | no | no | 18.8 |
| Expressway | all years, capacity held at 2023 | 22 | 0.10 | [0.10, 20] | yes | no | -84.2 |
| Expressway | no 2020-21, capacity held at 2023 | 20 | 0.10 | [0.10, 20] | yes | no | -69.8 |
| Arterial | all years (primary) | 22 | 0.10 | [0.10, 20] | no | no | 6.5 |
| Arterial | no 2020-21 | 20 | 0.10 | [0.10, 20] | no | no | 5.9 |

By the declared rule, beta is identified in none of the six. Where pace falls with load, the curve
runs the wrong way for a volume-delay function and its intervals include 4 only because they
include almost everything. The held-capacity fits get pace rising with load only by putting
free-flow speed below zero. That condition was not in the declared rule; it is reported because
it makes those two fits meaningless physically, and it does not change the reading. RMSE of 1.4
to 2.0 km/h is about the spread of the speeds themselves, so A-05's test, fitted speeds against
published ones, says nothing here.

What the data look like, from the inputs printed by the module. Expressway speed stays between
59.8 and 64.1 km/h from 2004 to 2023 while PCU-weighted stock per expressway lane-km rises from
794 to 929, then falls to 58 and 55 in 2024 and 2025 as published capacity jumps 40 percent.
Arterial speed rises from 24.8 to about 30 km/h over a period when stock per arterial lane-km rose
and then fell. Vehicle stock is not traffic volume, and network speeds move with road building,
signal timing, road pricing and mode shift, none of which the model has. Twenty-two annual points
cannot separate those from load.

Why not look further. A constrained fit forcing pace to rise with load, a different load measure,
or other speed years would each be a specification chosen after seeing that the declared one
failed. Not run. Traffic counts that would identify volume are DataMall material, deferred.

The F-06 comparison. The plan was to set the accumulator offset's effect on O2's slope against
the fitted exponent's interval. There is no fitted interval. At beta 4, the plus and minus 2.87
percent offset moves the slope by a factor of 0.92 to 1.09. That goes in F-06 as conditional,
to be checked against the range the gate sets.

The conventional values, alpha 0.15 and beta 4, trace to the US Bureau of Public Roads Traffic
Assignment Manual of 1964. The manual itself was not found online; the values are confirmed
through secondary sources only. Medium confidence, per CLAUDE.md.

Reading. A-09 falsified, accepted as a limitation, as stage 9 anticipated. Its on-failure branch
applies: record the limitation, extra weight on the congestion parameters in the sweep, the
congestion axis flagged in the UI. O2's shape is now assumed, not calibrated. Because O2 is the
only live axis and the recovered ratio scales with its slope, the one number option 3 still
recovers will be set by the assumed range for beta and a. That makes the user's reporting rule
for the sweep likely to apply: the band may well be too wide to support a conclusion.

Stop at the gate. The declaration left the assumed range for beta and a to be set here, with a
register row, and not chosen from the fit.

## 2026-09-25. Stage 9 gate: the recovered ratio as a function of beta

The user's decision. The congestion weight the inverse query recovers is reported as a function of
the BPR exponent beta, not as a band over an assumed range and not averaged over one. The
conventional 4 is marked on it and labelled as convention. Brief 5.3, section 6 and stage 13
amended. The other O2 inputs, the level a, capacity, goods vehicle load and the accumulator
offset, are still swept at each beta.

Alternatives offered at the gate: assume a range, beta 2 to 8, and report a band (rejected by
the user: the band's width would reflect the range chosen, not the data); or drop the recovered
ratio and keep the findings (not taken).

## 2026-09-25. The speed observation becomes finding 4

Also the user's decision. What stage 9 found about the speed series is written into brief 5.3 as
a fourth finding, with the confounders in the same paragraph: road building, road pricing, mode
shift and vehicle use. It is stated as the congestion cost being inseparable from those in the
published aggregate series, not as vehicle growth not causing congestion.

Correction to the stage 9 result entry above: "Expressway speed stays between 59.8 and 64.1 km/h
from 2004 to 2023" is wrong. 2023 was 59.0; 59.8 is the minimum to 2019. The range is 59.0 to
64.1. Corrected in A-09 and used correctly in 5.3. It does not change the reading.

On the consequence. The user's wording was that the frontier's collapse is partly because the
objective meant to oppose affordability and revenue has no measurable signal. As written into
5.3 it is narrower. The collapse from a surface to a curve comes from cost and revenue moving
together, which follows from the fitted premium response and does not involve O2. What O2's
missing signal does is leave the curve that remains, road space against quota, resting on
assumed values. So: the frontier is reduced to one dimension by what was measured, and that one
dimension rests on what was not. The alternative, the user's wording, was not used because
stage 5 shows the collapse happens with any positive BPR values, so O2's calibration cannot be
among its causes.

Section 0 still lists three findings. Adding the fourth there would be a further amendment to the
headline, and was not asked for.

## 2026-11-28. Stages 10 to 14 next; stage 8 folded in, the rest of stage 6 deferred

The user's decisions, before stage 10. Stages 10 to 14 run next, ahead of anything for the
portfolio, because the hero visual, the curve claim on the real model and the case study facts all
depend on them.

Stage 8 is not run as its own step. It re-runs the stage 5 check on fitted values, and stage 11's
front on the stage 10 model is that check, measured with stage 5's method and thresholds. The rest
of stage 6, the break-dummy specification and the elasticity path, is deferred and listed as not
done. Every estimate in the grid is already on one side of -1, so it cannot change the curve
verdict. The critical path of 24 September named stage 8 as the first cut; this cuts the stage 6
remainder too.

Alternative: run the stages in build-sequence order, 6, 8, then 10. Not taken, for the reason
above.

## 2026-11-28. Stage 10: the model on fitted values

`src/model/coe.py`, `config/model.toml`. The stage 5 model's structure, with these choices.

**Central elasticities.** The user's choice: the trend specification from May 2022, W1 S2, A -0.412
and B -0.472. C, D and E use the same cell, so every category is on one specification: C -0.307,
D -0.829, E -0.115. They are re-estimated from committed data each time the model is built, not
typed into config. First differences and the interval ends go to stage 14. Alternative offered:
first differences as central, which puts the front nearer the curve and surface boundary. Not
taken by the user.

**O1 and O3 over A, B and C, with all five as a reported variant.** As stage 5 read its gate.
Counting motorcycles lets O1 fall by composition (F-04), and with all five the front is a surface
for that reason alone. Alternative: all five as primary, since the published revenue line counts
all five. Not taken, for the reason stage 5 gave; the variant is run every time and reported.

**O2 is the BPR delay at the horizon relative to today's, (x_h / x_0)^beta.** Stage 9 found BPR's
level a not identified. In this ratio a cancels, and so does lane-km capacity, so neither needs a
value. It orders policies exactly as 1 + a x^beta does for any a > 0. Alternative: 1 + a x^beta
with an assumed a. Not taken: it would add a number nobody can source, and under min-max
normalisation the map would not depend on it anyway.

**Constraint: g_c at or above 0.25 percent.** Brief 3.3 asks for a floor on Category C. The value
is the rate every Annex A footnote from February 2018 says Category C growth "will remain" at.
It is a constraint, not a bound, so policies under it are still sampled and tagged
constraint-excluded. Alternatives: a floor of zero, which the bound already gives and would
exclude nothing; or a floor on C quota in COEs, which would need a number with no source.

**Bounds** stay at 0 to 3 percent for both growth rates, an assumption (A-24): no committed primary
source gives the historical envelope brief 3.1 asks for.

The current policy, g_ab 0, g_c 0.25 percent and the reference quarter's injection line of 2,258,
reproduces the reference quarter's quota and premium exactly. O1 122,425 dollars, O3 1,760.6
million a quarter over A, B and C.

## 2026-11-28. Stage 11 result: a curve on fitted values, and the current policy is dominated

`python -m src.optimise.front`. NSGA-II, population 200, 300 generations, seed 0, with the
constraint and again without it, and 4,096 sampled policies. 7 seconds.

**The front is a curve.** Median local s2/s1 on the NSGA-II front, stage 5's measure, 0.037. Under
0.10. The union of that front and the sampled feasible points it does not dominate, 256 points,
measures 0.082. This is stage 8's check, and A-08's falsification stands on the fitted model.
Counted over all five categories: 0.294, a surface, by composition.

Why a union. The growth allowance is floored and the injection allocation rounded, so neighbouring
policies nearly tie, and 58 sampled points were not dominated by the NSGA-II front. They are kept.
Alternative: a larger population. Not taken; keeping everything non-dominated that was found does
not depend on guessing a population size.

**The cloud.** 58 front, 3,692 dominated, 346 constraint-excluded. Of the excluded, 49 would be
non-dominated if the floor were lifted. Those are what the judgement costs.

**The front's shape in policy terms.** Along it, Category C growth sits at its floor, A and B growth
rises from 0 to 3 percent, and only then does injection rise. Growth goes entirely to cars.
Injection gives 27 percent of its COEs to motorcycles, which add road load and, with O1 and O3 over
A, B and C, no counted cost or revenue.

**The current policy is dominated.** Five front points beat it on all three objectives. At the
same congestion, the nearest front point has O1 0.98 percent lower and bid revenue 0.91 percent
higher. So it is off the front, narrowly. The mechanism is the one above: the current policy
holds A and B growth at zero and adds quota through the injection line, part of which goes to
motorcycles. Brief 5.3 says a policy off the front is a finding about the model's omissions, not
about LTA. The omissions that matter here: motorcycle buyers are outside O1 and O3 in the primary
run; the injection line is mostly redistribution of guaranteed deregistrations, a timing shift,
which the model treats as additional vehicles; and the growth rate is legislated while injection
is temporary by design, a difference the model does not see. In the all-five variant the current
policy is not dominated.

Checked against rounding: with the floors and rounding removed from the quota formula, the
current policy is still dominated and the front ratio is 0.025.

## 2026-11-28. Stage 12 result: most of the front is unsupported, and the map is not cleanly banded

`python -m src.optimise.simplex`. Min-max over the front, the user's choice. Grid step 0.01, 5,151
weight vectors. Supported points decided exactly by linear programme, per point.

Of 256 front points, 57 win at least one grid vector, 3 are supported but fall between grid lines,
and 196 are unsupported: non-dominated, and optimal under no linear weighting. Their depth, the
smallest shortfall against the front over all weight vectors, is at most 0.005 of the objective
range, median 0.0004. They interleave with the supported points along the whole front. The
supported points are the spine described in stage 11; the unsupported ones add a little Category C
growth or injection on top of it. That is the front's thin second dimension, the 0.04 to 0.08 in
the ratio. With rounding removed, 188 of 250 are unsupported, so rounding is not the cause.

**Bands.** Option 3 expected one winner per congestion weight. Of 101 grid rows of constant
congestion weight, 56 have one winner whatever the cost and revenue split, and the most in one row
is 11. Winners in one row differ by up to 0.23 of the front's congestion range, median 0. So the
map is banded approximately, not exactly. Cost and revenue move together on the front but are not
proportional, and min-max scales them separately. The annotation in brief section 9, "moving along
a band changes nothing", overstates it. F-07.

## 2026-11-28. Stage 13: how a dominated policy is read

The brief's query asks under which weights the current policy is optimal. It is dominated, so the
answer is none. The method chosen covers that case without replacing the policy by a stand-in:
for each weight vector, the policy's shortfall is its weighted score minus the best front point's,
in normalised units, and the recovered region is where the shortfall is smallest. For a supported
front point this is exactly the brief's region, at shortfall zero. For a dominated policy it is
the value systems under which it comes closest, and the smallest shortfall says how close.

Alternative: replace the policy by the nearest front point that dominates it and read that point's
region. Not taken. The stand-in sets the answer, and most front points are unsupported and have no
region at all.

Option 3 says the cost and revenue split cannot be recovered. So the congestion weight is solved
with the split held fixed at each of 21 values from all cost to all revenue, and the ratio is
reported across all of them.

## 2026-11-28. Stage 13 result: the recovered ratio as a function of beta

`python -m src.optimise.recovery`. r = w_congestion / (w_cost + w_revenue), min-max over the front.
Beta does not change which policies are on the front, so the front is found once and re-scored.

| beta | r across every split | smallest shortfall |
|---|---|---|
| 1 | 1.25 to 1.48 | 0.0106 |
| 2 | 1.35 to 1.60 | 0.0101 |
| 3 | 1.47 to 1.74 | 0.0096 |
| 4, convention | 1.60 to 1.89 | 0.0092 |
| 5 | 1.75 to 2.07 | 0.0087 |
| 6 | 1.92 to 2.27 | 0.0082 |
| 8 | 2.33 to 2.76 | 0.0071 |
| 10 | 2.88 to 3.40 | 0.0061 |

Read as: under this model and this normalisation, if beta is 4, the current policy comes closest to
optimal for a value system that weights congestion 1.6 to 1.9 times as heavily as cost and revenue
together. It is never exactly optimal: about 1 percent of the objective range short at best. The
beta values shown are a display range, not an assumed range; nothing is averaged over them.

The split that minimises the shortfall is all revenue and no cost at every beta. That is not
reported as a revenue weight. F-07 has why, and the alternative normalisation was checked and gives
the same numbers.

**By era: not run.** Each era needs its growth rate from a primary source. The committed sources
give only the regime from February 2018, which is the current policy. Not filled from secondary
sources. A-24.

Stage 14 is next. Its test for a band too wide to support a conclusion is declared before it runs,
and goes to the user first.

## 2026-11-28. Stage 14 sensitivity sweep, declared before it runs

Approved by the user and committed before any of it runs. The test for "cannot be told apart from
noise", which the reporting rule of 25 September required to be declared first, is reading rule 1
and reading rule 3 below.

**Swept, each re-running stage 11 on a new front:**

- Premium elasticities. Six cells of the declared grid, W1, W2 and W3 by S2 and S3, every category
  on the same cell; and the central cell, W1 S2, with every category at the low end of its 95
  percent interval together, then at the high end together. Eight settings. S1 is out, as at stage
  10. Taking interval ends jointly rather than per category is a choice: per category gives 3^5
  combinations and no clearer reading. The interval ends can cross zero, B's upper end under S3
  and E's under S2; they are run as they are.
- Road load of a goods vehicle or bus: 1.5, 2.0 and 3.0 PCU, and 1.0 as the control at which road
  load is proportional to quota.
- Horizon: 5 years, and 10, the COE term.

64 fronts.

**Swept by re-scoring, because they cannot change which policies are on the front:**

- Accumulator offset, F-06: 0, plus and minus 2.87 percent and plus and minus 4.65 percent of
  today's road load, added to every policy alike. O2 stays monotone in road load.
- Beta, at the eight display values of stage 13. An axis of the output, not a range.

**Dropped, with the reason.** BPR's level a and lane-km capacity, with and without the 2023 to 2024
jump. O2 is (x_h / x_0)^beta and both cancel in the ratio, so no setting of either can move any
output. Brief section 6 listed them when O2 had another form. Not run, rather than run and shown
to do nothing.

**Reading rules.**

1. Shape. The front is called a curve only if every configuration other than the 1.0 PCU control
   has a median local s2/s1 under 0.10 on its NSGA-II front, stage 5's measure. A surface only if
   every one is over 0.15. Otherwise the shape is reported as not settled by the sweep, naming
   the configurations on each side. The control is reported and not counted.
2. The current policy. Called dominated only if it is dominated in every configuration. Otherwise
   reported as dominated in k of N.
3. The ratio. At each beta, the full range of r = w_congestion / (w_cost + w_revenue) across every
   configuration, offset and cost and revenue split. A direction, congestion weighted more or less
   than cost and revenue together in min-max units, is stated only if the whole range is on one
   side of 1. If it straddles 1, no direction is claimed and the central value is not presented as
   the result. The width is reported either way.

The all-five-categories variant is run at the central setting and reported beside the band, not
inside it, because it changes what O1 and O3 mean rather than an uncertain input.

The JSON artifacts for the frontend are written after the sweep, from the central setting, with
the sweep's bands alongside.

## 2026-11-28. Stage 14 result: the shape is not settled, the direction of the ratio is

`python -m src.optimise.sensitivity`, as declared above, 64 fronts, 2,560 rows in
`data/processed/stage14-sweep.csv`, 40 minutes. `python -m src.optimise.sensitivity --report`
re-reads it. Tests in `tests/test_sensitivity.py` re-run two configurations against the file.

**Rule 1, shape: not settled by the sweep.** Of the 48 fronts counted, 22 are under 0.10, 21 over
0.15, and 5 between. The range is 0.028 to 0.562. By elasticity setting, median local s2/s1 at
goods vehicle loads 1.5, 2 and 3 PCU, 5 and 10 years:

| Setting | A | B | C | Counted fronts | Reading |
|---|---|---|---|---|---|
| W1 S2, central | -0.41 | -0.47 | -0.31 | 0.028 to 0.037 | curve in all 6 |
| W1 S3 | -0.26 | -0.43 | -0.11 | 0.072 to 0.113 | curve in 4, between in 2 |
| W2 S2 | -0.48 | -0.66 | -0.23 | 0.080 to 0.339 | curve in 3, surface in 2, between in 1 |
| W2 S3 | -0.27 | -0.47 | -0.07 | 0.086 to 0.194 | curve in 3, surface in 1, between in 2 |
| W3 S2 | -0.28 | -0.68 | -0.25 | 0.321 to 0.448 | surface in all 6 |
| W3 S3 | -0.16 | -0.16 | -0.06 | 0.043 to 0.537 | curve in 2, surface in 4 |
| W1 S2, interval low ends | -0.57 | -0.75 | -0.42 | 0.099 to 0.264 | curve in 1, surface in 4, between in 1 |
| W1 S2, interval high ends | -0.25 | -0.19 | -0.20 | 0.064 to 0.562 | curve in 2, surface in 4 |

The control, 1.0 PCU, not counted: 0.148 to 0.510.

Read as a pattern, not as a tested mechanism. Lower goods vehicle loads give surfaces more often,
and so do settings where A and B respond differently or Category C's elasticity is near zero.
Under any of those, the levers add quota in different category mixes that move revenue at a given
total quota, which is the one thing stage 5 showed the front needs to gain a dimension. At the
central cell, A and B respond alike and the front is a curve at every load and horizon.

By the declared rule the curve finding does not stand as a result of the model. It stands at the
central setting, and the sweep cannot tell it from a surface across the fitted grid. F-08.

**Rule 2, current policy: dominated in 49 of 64.** Not dominated in all six W3 S2 fronts, in five
with the interval low ends, and in one each for W2 S3 and the interval high ends. So it is not
called dominated.

**Rule 3, the ratio.** Range of r across all 64 fronts, five offsets and 21 splits:

| beta | band | central setting |
|---|---|---|
| 1 | 1.04 to 2.39 | 1.25 to 1.48 |
| 2 | 1.12 to 2.98 | 1.35 to 1.60 |
| 3 | 1.22 to 3.75 | 1.47 to 1.74 |
| 4, convention | 1.32 to 4.74 | 1.60 to 1.89 |
| 5 | 1.45 to 6.09 | 1.75 to 2.07 |
| 6 | 1.60 to 7.93 | 1.92 to 2.27 |
| 8 | 1.93 to 13.95 | 2.33 to 2.76 |
| 10 | 2.31 to 25.80 | 2.88 to 3.40 |

At every beta the whole band is above 1, so the direction is stated: under this model and min-max
normalisation, the current policy is closest to optimal for value systems that weight congestion
more than cost and revenue together. How much more is not pinned: at the conventional beta the
band runs from 1.3 to 4.7, and it widens with beta. The central value is not the result.

**The stage 14 gate.** "By the end of week two the headline claim is either supported or it is
not." The headline as amended under option 3 has three parts. Findings 1 and 2 come from the fits
and are unaffected. Finding 3, the front has no third dimension, is not supported across the
sweep: it holds at the central elasticities and not at others the fit cannot rule out. The
recovered ratio has a direction and no stable size. Raised to the user, not acted on: finding 3's
wording is in brief section 0 and option 3's amendment rests on it.

**JSON artifacts.** `python -m src.export.artifacts` writes seven files to `web/data/`, 630 KB in
all, from the central setting, with the sweep's verdicts in `sensitivity.json`.

## 2026-11-28. Finding 3 reworded after the sweep; option 3 kept

The user's decisions on F-08. Finding 3 now reads: at the central estimates the frontier has no
third dimension, and across the fitted range that is not settled. Changed in brief section 0 and
section 5.3, the README and the case study, with the sweep's counts.

Option 3 is kept. The alternative was to reopen it, since its premise was the curve. Not taken:
the recovered ratio is already reported across every cost and revenue split, so it reads the same
on a curve or a surface, and reopening a frozen item now costs more than it would change. The
weight query still does not report a revenue weight.

## 2026-11-28. The ternary map is exported as hand-written SVG for the portfolio

`python -m src.export.ternary_svg` reads `web/data/` and writes five files to `exports/portfolio/`:
a 210 by 230 tile in three forms (theme-following for inlining, light, dark) and a labelled 640 by
600 version in light and dark for the spec sheet.

No charting library. The portfolio site has none, and the triangle is plain geometry. The
alternative, Plotly with kaleido for static export, would add a dependency, needs a decision log
entry under CLAUDE.md, and gives markup that is hard to restyle into the site's palette.

Encoding, a frontend detail and so provisional. Each grid weight vector at beta 4 is shaded by its
winning policy's congestion on the front, in six equal steps, one hue (the site's ink mixed into
its bench steel). Congestion is the top corner, so the map's rough bands run across the triangle.
The current policy is drawn as a line, the stage 13 congestion weight at each of the 21 cost and
revenue splits, not as a point: the split cannot be recovered, and a point at the best split would
show the all-revenue corner F-07 says not to report. Every class and id is prefixed `moo-`,
because an inlined SVG's style rules apply to the whole page.

What the tile does not show: the sweep. It is the central setting only, and the gallery version
says so.

## 2026-11-28. Four gallery figures for the portfolio

`python -m src.export.figures_svg`, light and dark, to `exports/portfolio/`: the front's dimension
across the sweep, the premium elasticities with intervals, speeds against vehicles per lane-km,
and the recovered ratio against beta. Chosen because each carries one finding or one limitation
and is drawn from committed data. Not chosen: the Pareto cloud, which in three dimensions reads
poorly as a static image, and the revenue reconciliation, which is one number and goes in the
text. Same hand-written SVG as the ternary map, no charting dependency.

The speeds figure leaves out 2024 and 2025, where published expressway lane-km jumps 40 percent,
as stage 9's finding 4 does, and says so on the figure. `exports/portfolio/README.md` carries
captions, alt text and a draft spec sheet for the site's schema.

## 2026-11-29. Portfolio SVGs redrawn for how the site shows them

Two problems found on the site. The tile's shading was drawn as about 118 thin strips from the
0.01 grid, whose stepped edges showed when the bench zooms the tile about 3x. The gallery figures
were 640 wide with 10 to 11 unit text, shown about 280 pixels wide, so text rendered at 4 to 5
pixels.

The ternary map now recomputes the winning policy from `front.json` on a grid about 900 points
across, which matches `simplex.json` exactly on the 0.01 grid. Each band boundary is traced with
marching squares (numpy, no new dependency), simplified with Douglas-Peucker, densified and
smoothed with two rounds of Chaikin, then simplified again. Bands are drawn as nested layers, the
region at band k or darker over the band below, so no two bands share an edge and no seam can
show. Weights outside the triangle are clamped to the nearest edge so outlines fall in the
clipped margin. The alternative, overlapping strips with a matching stroke, keeps the steps.

The gallery figures and the gallery ternary map are redrawn at 320 wide with 11 and 12 unit
text, thicker lines and markers, fewer tick labels, row labels above rows in figure 1 and the two
panels of figure 3 stacked. Same filenames, so the site only needs the files copied again.
