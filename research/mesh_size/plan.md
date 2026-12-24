# Plan of the held-out run

This plan was written and committed before any method was run on a held-out state. The run records its hash.
`run.py` refuses the held-out states without that hash, and refuses to run when the code or `methods.json` is not
committed. A change after the review needs a new review, and it is listed at the end of this file.

## The two questions

1. Which inputs should set the mesh size function for districting?
2. Do districts get better when they are made with such a mesh?

"None" and "no" are allowed answers. The sections "Decisions" and "When a claim is dropped" say in advance which
result leads to which answer.

## States

- **Tuning states:** CO, LA, MA, PA, WI. Every choice in this plan was made on them.
- **Held-out states:** the 32 other states with three or more districts, touched once: AL, AR, AZ, CA, CT, FL, GA, IA,
  IL, IN, KS, KY, MD, MI, MN, MO, MS, NC, NE, NJ, NM, NV, NY, OH, OK, OR, SC, TN, TX, UT, VA, WA.
- States with one or two districts take no part.

Units are the 2020 Census block groups with their real shared borders. Race, party, votes, incumbents and the present
districts are never used; `common.load` drops them.

## What every method shares

A method only makes a start, one district number per block group. All starts then go through the same steps, and each
start is measured four times:

| Stage | What was done |
|---|---|
| `raw` | nothing: the start as the method made it. It may be in pieces and far from equal people. |
| `fin` | `common.finish`: districts in one piece, people equal to 0.1%, with the functions of `redistricting.solver`. This step stops when the people are equal. It does not look for shorter borders. |
| `des` | `fin`, then a short local search for shorter borders and fewer split counties that never accepts a worse map (10 rounds). |
| `pol` | `fin`, then the full local search of the state page with the page's own settings (30 rounds, accepts a worse map now and then). |

`des` and `pol` both begin from `fin`. The local search is the last stage of the solver in `site/fair-lines/index.html`.

**Equal budget.** Every method gets the same seeds, the same number of starts and the same last steps. Seeds 0 to 7; the
four states with more than 12,000 block groups (CA, FL, NY, TX) run seeds 0 to 3. The CPU seconds of every stage are
recorded. If a method needs more than 1.25 times the CPU seconds of the baseline per finished start, summed over the
states, it is also compared at equal seconds: the baseline then gets more starts, as in "best of N" below.

## Methods

Baselines (`baselines.py`):

| Name | What it is |
|---|---|
| `rough` | The control: every unit joins the nearest of k random units. People are far from equal. |
| `rcb` | Balanced cells of `redistricting.solver` from a bisection that is turned for every seed. Seed 0 is the present Python solver. |
| `random` | The same from random centres. |
| `metis` | METIS, recursive, on the block-group graph with km of real border as edge weight. The best method of the earlier study. |
| `metis-county` | The same with a price of 5 km for every pair of neighbours in one county that is separated. |
| `page` | Whole runs of the solver of the state page, start by start, as `scripts/solve_plans.js` does. It has only the stage `pol`. |

Methods with a size function are listed with all settings in `methods.json`. `elements` glues whole block groups to
mesh elements of a wanted size and cuts the graph of elements into districts. `cells` makes one mesh cell per district.

| Name | Size of an element | Lines that no element crosses |
|---|---|---|
| `elements-30/people+county` | equal people, 30 elements per district | county lines |
| `elements-30/people` | equal people; the control for county lines | none |
| `elements-30/even` | equal area, at most 10% of a district's people | none |
| `elements-30/even+county` | equal area with the same limit | county lines |
| `elements-100/people`, `/people+county`, `/even` | as above with 100 elements per district | |
| `elements-30/people+county+gradation` | as `people+county`, and the size changes by at most 0.3 km per km | county lines |
| `cells/none` | the control: cells balanced by people, no size function | |
| `cells/people` | cells of the size that gives equal people | |
| `cells/people+direction` | the same, and stretched along nearby county lines | |

The held-out run takes exactly the methods of these two tables (`HELDOUT` in `run.py`).

## Measures

The state is the unit of evidence. Seeds are averaged inside a state before anything is compared.

- **Primary: `cost` at stage `pol`**, as 100 * log(cost of the method / cost of the baseline), about percent. Cost is
  km of district border plus a fixed price in km per split county (`common.polish`). The project ranks its own maps by
  it, and it holds both goals that the constitution allows, compactness and respect for counties. One number is needed
  because a method can buy one of the two with the other.
- **Secondary:** mean Polsby-Popper score on Census outlines, split counties, km of border, lowest Polsby-Popper score,
  and all of them at `raw`, `fin` and `des`.
- **Rules, not measures:** every district in one piece and within 0.1% of equal people. A map that breaks a rule at
  `pol` counts as a failure. A method with failures in more than one state is dropped.

**What is large enough to matter.** 2% of cost, 0.010 of mean Polsby-Popper, or 1 split county per state.
DRAFT: the reasons for these sizes follow from the tuning run.

## Comparisons

`analyse.py` holds the statistics and is part of this commit. For each comparison: the mean over states of the paired
difference, a 95% bootstrap interval over states (10,000 draws), and a two-sided sign-flip test. p values are corrected
with Holm's method inside each family. The verdicts are:

- **better / worse:** the interval excludes 0, corrected p < 0.05, and the mean is at least the size that matters;
- **too small to matter:** the whole interval lies within plus or minus that size;
- **unclear:** neither. This is reported as "not shown", never as a trend.

**Family A, question 2 (cost at `pol`).** Each route has one candidate, named now:
`elements-30/people+county` and `cells/people`. Each is compared with `metis` and with `page`: four tests. An earlier
draft named `elements-30/even+county`. It was replaced before any held-out run, because the claim behind it (that equal
people is the worst size rule) did not survive the better measure on the tuning states, see family C. Equal people is
the simpler rule, and its elements leave districts closer to equal people. `even+county` stays in as a comparison.

**Family B, question 1 (cost at `fin` and at `pol`).** Each input is switched on or off with everything else equal:

| Test | Compared | Input |
|---|---|---|
| B1 | `elements-30/people` against `elements-30/even` | population density as size |
| B2 | the same with 100 elements per district | |
| B3 | `elements-30/people+county` against `elements-30/even+county` | population density as size, with county lines |
| B4 | `elements-30/people+county` against `elements-30/people` | county lines as hard edges |
| B5 | the same with 100 elements per district | |
| B6 | `elements-30/people+county+gradation` against `elements-30/people+county` | gradation limit |
| B7 | `cells/people` against `cells/none` | population density as size, one cell per district |
| B8 | `cells/people+direction` against `cells/people` | direction of county lines |

Eight tests at each of two stages: one family of 16. We expect that B4 and B5 are "better" at `fin` and that nothing is
"better" at `pol`.

**Family C, question 1 without a solver.** `theory_checks.py price --held-out` runs once. It measures how much longer
the shortest border between two sides of a strip gets when it must follow whole elements. It draws no districts, so no
solver can hide an effect. There are two measures. `price_per_district` is the main one: every window of district size
counts the same, as every district does in a mean compactness score. `price` adds up km over whole strips, so long
borders in the country decide it. `price_per_district` was added on the tuning states, after `price` alone had led to
the claim that equal people is the worst size rule; the new measure did not confirm that claim. The tests are about the
mean over states of 100 * log(price ratio), with the same bootstrap:

- **C1, main.** With 30 elements per district of even size, elements that do not cross county lines have a lower
  `price_per_district` than elements that may cross them. (Tuning: -12.2% [-19.5, -4.9].) Refuted when the interval
  reaches 0.
- **C2, main.** The size rule makes no difference: for even size against equal people, the interval of
  `price_per_district` lies inside plus or minus 5% in all four cases, 30 or 100 elements, with county lines or without.
  (Tuning means: +0.6%, -1.1%, +0.9%, +1.7%.) Refuted when one of the four intervals leaves that range. The margin is 5% and
  not 2% because this measure varies too much between the tuning states for 2%; "no difference" means "less than 5%"
  in this claim.
- **C3, side claims on `price`.** The county effect of C1 (tuning: -11.2% [-17.7, -4.7]), and an advantage of even
  size only with 100 elements per district that may cross county lines (tuning: -5.1% [-9.0, -1.3]). Both are reported
  and neither changes a verdict on an input.

All other variants in the output of that script (towns, places, commuting zones, roads, rivers, lakes, the state
outline, narrow parts, density changes) are reported with intervals and without a claim.

**Family D, how much a start can matter.** `rough` against `metis` at `pol`, one test. If the verdict is "too small to
matter", the last steps wipe out even a very bad start, and a better start, with a mesh or without, cannot be expected
to change finished maps. If it is "worse", starts do matter, and family A decides about the mesh.

**Speed and variety.** Reported without a test: cost of the best of N starts for N = 1, 2, 4 (`--best-of`), the same at
equal CPU seconds, and cost at `des`, which stands for a visitor who does not wait.

## Decisions

**Question 2, "a mesh helps to draw districts":**

- Yes, when a candidate of family A is "better" than both `metis` and `page`, does not split more counties by the size
  that matters, and has a Polsby-Popper score that is not "worse".
- No, when each candidate is "too small to matter" or "worse" against at least one of the two baselines.
- Otherwise: not shown.
- "Only for quick maps", when the answer is not yes but a candidate is "better" than both `metis` and `metis-county` at
  `des`. This claim must name that limit.

**Question 1.** Each input gets one of four verdicts:

- *Sets the finished districts:* a test of it in family B is "better" at `pol`.
- *Sets the mesh only:* not that, but a test of it is "better" at `fin`; or C1 holds (for county lines); or an interval
  of C2 lies wholly beyond 5% (for population density, in the direction that it shows).
- *Does not matter:* every test of it in family B is "too small to matter" at `pol`, it does not set the mesh, and for
  population density C2 holds.
- *Not shown:* everything else.

A "worse" result is reported as harm by that input. Inputs that were settled on the tuning states or by argument keep
the verdict of `docs/mesh-size/theory.md`, marked "tuning states only".

## When a claim is dropped

- **Question 2 is closed for this project** when the answer is no: no mesh code goes into `redistricting/` or `site/`,
  and STATUS.md gets the numbers. No further variants are tried on the held-out states.
- **Question 1 is answered "none for finished districts"** when no input is "better" at `pol`. C1 can still support
  "county lines shape the mesh", and the text must then say that finished districts do not change.
- **A route is dropped** when its candidate is "worse" than `cells/none` (for cells) or `metis` (for elements) at `pol`.
- The result stands whatever it is. The held-out states are not run a second time with other settings.

## Time and stop rules

DRAFT: the estimate follows from the tuning run.

- The run goes state by state. Nothing is analysed before all states are done. The runner prints no scores.
- If a method crashes or runs out of memory in a state, that state is left out of every comparison of that method and is
  named in the report. The code is not repaired and run again on that state, except for a crash that gives no result
  line at all; then the repair and its reason are listed below.
- If the run takes more than twice the estimate, methods are cut in this order, for all states: `rcb`,
  `elements-30/people+county+gradation`, `cells/people+direction`. Families A and D are never cut.

## Commands

```
python research/mesh_size/run.py --set heldout --seeds 0-7 --out heldout.csv \
    --plan-sha $(sha256sum research/mesh_size/plan.md | cut -d' ' -f1)
python research/mesh_size/theory_checks.py price --held-out --out research/mesh_size/results/heldout_price.csv \
    --states AL,AR,AZ,CA,CT,FL,GA,IA,IL,IN,KS,KY,MD,MI,MN,MO,MS,NC,NE,NJ,NM,NV,NY,OH,OK,OR,SC,TN,TX,UT,VA,WA
```

The seeds of the bootstrap and of the sign-flip test are fixed in `analyse.py`.

## What the tuning states showed

DRAFT: to be filled from results/tuning.csv.

## Changes after the review

None.
