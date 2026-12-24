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

**Equal budget.** Every method gets the same seeds, the same number of starts and the same last steps: seeds 0 to 5, and
seeds 0 to 2 in the four states with more than 12,000 block groups (CA, FL, NY, TX). The CPU seconds of every stage are
recorded. Extra seconds for a start can only help the method that takes them. So if the answer to question 2 is yes for
a method that needs more than 1.25 times the seconds of a baseline per finished start, summed over the states, the
answer stands only if the mean advantage is still 2% when the baseline keeps the best of more starts in the same time.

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
  because a method can buy one of the two with the other. The local search lowers this same cost, so `pol` shows what is
  left of a start when a strong search has done its work. That is what a finished map is.
- **Secondary:** mean Polsby-Popper score on Census outlines, split counties, km of border, lowest Polsby-Popper score,
  and all of them at `raw`, `fin` and `des`.
- **Rules, not measures:** every district in one piece and within 0.1% of equal people. A map that breaks a rule at
  `pol` counts as a failure. A method with failures in more than one state is dropped.

**What is large enough to matter.** 2% of cost, 0.010 of mean Polsby-Popper, or 1 split county per state.
The reason is what a visitor can have without any new method. On the tuning states, keeping the better of two starts
lowers the cost by 1.7%, the best of four by 2.9%, the best of eight by 3.9%. The Polsby-Popper score rises by 0.004,
0.007 and 0.010. A method that gains less than 2% can be matched by one more press of the button. For comparison, real
border lengths gained about 0.07 in the earlier study.

## Comparisons

`analyse.py` holds the statistics and is part of this commit. For each comparison: the mean over states of the paired
difference, a 95% bootstrap interval over states (10,000 draws), and a two-sided sign-flip test. p values are corrected
with Holm's method inside each family. The verdicts are:

- **better / worse:** the interval excludes 0, corrected p < 0.05, and the mean is at least the size that matters;
- **too small to matter:** the whole interval lies within plus or minus that size;
- **unclear:** neither. This is reported as "not shown", never as a trend.

In 1,500 made-up studies this interval held the true mean 94% of the time with 32 states, but only 84% with five. The
tuning intervals in this file therefore look more certain than they are.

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

Eight tests at each of two stages: one family of 16. We expect a lower cost at `fin` in B4 and B5, perhaps too small for
this test to show, and nothing "better" at `pol`.

**Family C, question 1 without a solver.** `theory_checks.py price --held-out` runs once. It measures how much longer
the shortest border between two sides of a strip gets when it must follow whole elements. It draws no districts, so no
solver can hide an effect. There are two measures. `price_per_district` is the main one: every window of district size
counts the same, as every district does in a mean compactness score. `price` adds up km over whole strips, so long
borders in the country decide it. `price_per_district` was added on the tuning states, after `price` alone had led to
the claim that equal people is the worst size rule; the new measure did not confirm that claim. The tests are about the
mean over states of 100 * log(price ratio), with the same bootstrap:

- **C1, main.** With 30 elements per district of even size, elements that do not cross county lines have a lower
  `price_per_district` than elements that may cross them. (Tuning: -12.2% [-16.6, -7.2].) Refuted when the interval
  reaches 0.
- **C2, main.** The size rule makes no difference: for even size against equal people, the interval of
  `price_per_district` lies inside plus or minus 5% in all four cases. These are 30 elements without and with county
  lines, then 100 elements. (Tuning: +0.6% [-2.6, +3.0], +0.9% [-0.6, +2.4], -1.1% [-3.6, +1.7], +1.7% [+0.4, +3.2].)
  Refuted when one of the four intervals leaves that range. The margin is 5% and not 2% because this measure varies too
  much between the tuning states for 2%; "no difference" means "less than 5%" in this claim.
- **C3, side claims on `price`.** The county effect of C1 (tuning: -11.2% [-15.0, -7.0]), and an advantage of even
  size only with 100 elements per district that may cross county lines (tuning: -5.1% [-7.5, -2.8]). Both are reported
  and neither changes a verdict on an input.

All other variants in the output of that script (towns, places, commuting zones, roads, rivers, lakes, the state
outline, narrow parts, density changes) are reported with intervals and without a claim.

**Family D, how much a start can matter.** `rough` against `metis` at `pol`, one test. If the verdict is "too small to
matter", the last steps wipe out even a very bad start, and a better start, with a mesh or without, cannot be expected
to change finished maps. If it is "worse", starts do matter, and family A decides about the mesh.

**Quick maps (cost at `des`).** Both candidates against `metis` and `metis-county`: four tests. `des` stands for a
visitor who does not wait.

**Best of N.** Reported without a test: cost and Polsby-Popper score of the best of 1, 2 and 3 starts (`--best-of`).

**What this number of states and seeds can show.** On the tuning states the difference between two methods varies by
1.4% from state to state at `pol` with 8 seeds, and the noise between seeds explains all of that. With 32 states and the
seeds above, the 95% interval at `pol` should be about plus or minus 0.6% of cost and 0.004 of Polsby-Popper score, so
an effect of 2% is found almost surely and "too small to matter" can be shown. `fin` is much noisier: about plus or
minus 4%, and after the correction only effects above about 7% are found reliably. Smaller ones at `fin` will end as
"not shown".

## Decisions

**Question 2, "a mesh helps to draw districts":**

- Yes, when a candidate of family A is "better" than both `metis` and `page`, does not split more counties by the size
  that matters, and has a Polsby-Popper score that is not "worse".
- No, when each candidate is "too small to matter" or "worse" against at least one of the two baselines.
- Otherwise: not shown.
- "Only for quick maps", when the answer is not yes but a candidate is "better" than both `metis` and `metis-county` at
  `des`. This claim must name that limit, and it takes the place of "no".

`question_2` and `question_1` in `analyse.py` apply these rules.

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

- **Budget:** about 2 hours on one processor slot. The solver part has 17 methods, 32 states and 6 seeds (3 in the
  four large states): 3,060 starts. From the seconds of the tuning run, scaled with the number of block groups (and
  with districts times block groups for the starts), it takes about 1.6 hours. Family C took 28 s for WI and
  50 s for PA, in line with the number of block groups, which gives about 0.3 hours. The large states were not timed,
  because no held-out state may run before the review; the total could reach 3 hours. Eight seeds would add half an
  hour and narrow the interval at `pol` only from 0.6% to 0.5%, so the plan has six.
- **One run.** `run.py` accepts for the held-out states only the methods, the seeds and the output file named here. A run
  that was stopped goes on where it was; no line is ever made twice.
- The run goes state by state. Nothing is analysed before all states are done. The runner prints no scores.
- If a method crashes or runs out of memory in a state, it leaves no result line for that state, and the runner goes on
  with the next one. The crash may be repaired and the state run again; the repair and its reason are then listed below.
  Without a repair that state is left out of every comparison of that method and is named in the report. A result line
  that exists is never replaced.
- **Stop rule.** If the solver part is not done after 3.5 hours of its own running time (waiting for a slot does not
  count), methods are dropped for all states, in this order, until the rest fits in one more hour: `rcb`, `random`,
  `elements-30/people+county+gradation`, `cells/people+direction`. The choice looks at time only. Families A and D are
  never cut. Lines of a dropped method stay in the file; `analyse.py --drop` leaves it out and its test is "not tested".

## Commands

```
python research/mesh_size/run.py --set heldout --seeds 0-5 --out heldout.csv \
    --plan-sha $(sha256sum research/mesh_size/plan.md | cut -d' ' -f1)
for st in AL AR AZ CA CT FL GA IA IL IN KS KY MD MI MN MO MS NC NE NJ NM NV NY OH OK OR SC TN TX UT VA WA; do
    out=research/mesh_size/results/heldout_price_$st.csv
    [ -e $out ] || python research/mesh_size/theory_checks.py price --held-out --states $st --out $out > /dev/null
done
python research/mesh_size/analyse.py heldout.csv --plan
python research/mesh_size/analyse.py $(cd research/mesh_size/results; ls heldout_price_*.csv) --price
```

The seeds of the bootstrap and of the sign-flip test are fixed in `analyse.py`.

## What the tuning states showed

From `results/tuning.csv`: 17 methods, 5 states, 8 seeds. Cost is relative to the mean of `rcb`, `random` and `metis` at
`pol`. Everything here is from the tuning states only and is no evidence for the answers.

| Method | cost `raw` | `fin` | `des` | `pol` | Polsby-Popper `raw` | `fin` | `des` | `pol` |
|---|--:|--:|--:|--:|--:|--:|--:|--:|
| `rough` | 1.865 | 1.880 | 1.058 | 1.002 | 0.250 | 0.255 | 0.365 | 0.376 |
| `rcb` | 1.628 | 1.620 | 1.061 | 1.001 | 0.298 | 0.298 | 0.368 | 0.375 |
| `random` | 1.678 | 1.679 | 1.045 | 1.002 | 0.297 | 0.297 | 0.370 | 0.371 |
| `metis` | 1.355 | 1.471 | 1.038 | 0.998 | 0.391 | 0.346 | 0.371 | 0.374 |
| `metis-county` | 1.204 | 1.427 | 1.037 | 0.995 | 0.342 | 0.309 | 0.366 | 0.375 |
| `page` |  |  |  | 0.992 |  |  |  | 0.379 |
| `elements-30/people` | 1.356 | 1.554 | 1.043 | 1.001 | 0.368 | 0.314 | 0.368 | 0.371 |
| `elements-30/people+county` | 1.057 | 1.500 | 1.046 | 0.994 | 0.378 | 0.313 | 0.364 | 0.377 |
| `elements-30/even` | 1.411 | 1.598 | 1.046 | 0.990 | 0.364 | 0.311 | 0.365 | 0.379 |
| `elements-30/even+county` | 1.061 | 1.511 | 1.055 | 1.001 | 0.376 | 0.307 | 0.364 | 0.372 |
| `elements-30/people+county+gradation` | 1.079 | 1.524 | 1.053 | 0.995 | 0.374 | 0.305 | 0.369 | 0.373 |
| `elements-100/people` | 1.439 | 1.599 | 1.038 | 0.995 | 0.349 | 0.307 | 0.368 | 0.373 |
| `elements-100/people+county` | 1.198 | 1.482 | 1.047 | 0.990 | 0.368 | 0.317 | 0.369 | 0.376 |
| `elements-100/even` | 1.443 | 1.590 | 1.044 | 1.000 | 0.353 | 0.310 | 0.369 | 0.373 |
| `cells/none` | 1.704 | 1.684 | 1.059 | 0.997 | 0.292 | 0.293 | 0.362 | 0.376 |
| `cells/people` | 1.669 | 1.670 | 1.054 | 0.994 | 0.293 | 0.293 | 0.366 | 0.372 |
| `cells/people+direction` | 1.641 | 1.688 | 1.063 | 1.003 | 0.286 | 0.281 | 0.362 | 0.373 |

- All 17 methods end within 1.3% of each other at `pol`, also `rough`, whose worst district starts more than 100% away
  from equal people. We therefore expect the answer "no" to question 2 and "too small to matter" in family D.
- The balancing in `fin` damages good starts: `metis` goes from 0.391 to 0.346. This is not why the starts end equal.
  Without that step the short local search gave about the same result (CO and WI, 6 seeds).
- Elements that keep to county lines split fewer counties before the local search (18.0 instead of 20.1 per state at
  `fin`). After the full search the difference is gone (7.5 and 7.5).
- Family A on the tuning states: `elements-30/people+county` against `metis` -0.4% [-1.4, +0.7] and against `page` +0.2%
  [-0.4, +0.9]; `cells/people` -0.3% [-1.0, +0.4] and +0.2% [-0.3, +0.6].
- `metis` was picked from 12 settings of METIS on these states, by its Polsby-Popper score at
  `raw` and `fin`.

## Changes after the review

None.
