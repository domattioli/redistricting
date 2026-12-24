# Plan of the held-out run

This plan was written and committed before any method was run on a held-out state. The run records its hash.
`run.py` refuses the held-out states without that hash, and refuses to run when the code or `methods.json` is not
committed. A change after the review needs a new review, and it is listed at the end of this file.

## The two questions

1. Which inputs should set the mesh size function for districting?
2. Do districts get better when they are made with such a mesh?

"None" and "no" are allowed answers. The sections "Decisions" and "When a claim is dropped" say in advance which
result leads to which answer.

**What the second question covers.** The mesh is tested as a start: it proposes a first map, and the same local search
finishes every map. So a "no" means: a mesh as a start does not give better finished maps with this local search. It
does not mean that a mesh cannot help. A mesh inside the search, for example a search that goes from coarse elements to
fine ones, is not tested here. The only trial of that was one state (WI) with 3 seeds. It found no gain in the same
time, but it is too small to show anything.

## States

- **Tuning states:** CO, LA, MA, PA, WI. Every choice in this plan was made on them.
- **Held-out states:** the 32 other states with three or more districts, touched once: AL, AR, AZ, CA, CT, FL, GA, IA,
  IL, IN, KS, KY, MD, MI, MN, MO, MS, NC, NE, NJ, NM, NV, NY, OH, OK, OR, SC, TN, TX, UT, VA, WA.
- States with one or two districts take no part.
- **What "held-out" means here:** no mesh method and no METIS start of this study has seen these states. The solver of
  the state page is not new to them. Its last step is our stage `pol`, and its starts 0 to 7 with seed 1, which are the
  starts of `page` in this run, were already run on all 44 states with more than one district (commit dd27d48). Some
  inputs that `docs/mesh-size/theory.md` rejects by argument were also looked at in other states than the tuning states.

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
recorded, and extra seconds for a start can only help the method that takes them.

**The same seconds.** For a candidate and a baseline, take the CPU seconds per finished start (`raw` + `fin` + the last
stage), summed over the states. If the candidate needs more than 1.25 times the seconds of the baseline, the baseline
keeps the best of n starts, and n is that ratio rounded up. On the tuning states `cells/people` needs 1.35 times the
seconds of `metis`, so it would meet the best of 2 starts, which is worth 1.7% of cost. Every yes to question 2 must
hold after this step. `same_time` in `analyse.py` does it.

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
| `elements-30/even` | even area with a limit on people: equal area, but at most 10% of a district's people | none |
| `elements-30/even+county` | equal area with the same limit | county lines |
| `elements-100/people`, `/people+county`, `/even` | as above with 100 elements per district | |
| `elements-30/people+county+gradation` | as `people+county`, and the size changes by at most 0.3 km per km | county lines |
| `cells/none` | the control: every unit pulls the centre of its cell with its people, no size function | |
| `cells/people` | every unit pulls with `h^-4`, the density that asks for cells of equal people | |
| `cells/people+direction` | the same, and stretched along nearby county lines | |

The held-out run takes exactly the methods of these two tables (`HELDOUT` in `run.py`).

Two things in these tables are easy to misread:

- **`even` is not a rule without population density.** Its limit on people uses the density. On the tuning states, with
  30 elements per district, the limit sets the size where 46% to 81% of the people live (CO 81%, LA 57%, MA 46%, PA 57%,
  WI 58%), which is 13% to 24% of the elements. With 100 elements it is 14% to 39% of the people. So `people` against
  `even` compares two size rules. It cannot show that population density does not matter.
- **Both kinds of cells hold equal people,** because every cell is balanced. They differ only in how strongly dense
  places pull the centre of a cell: with the density, or with its square.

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
  `pol` counts as a failure. A state without lines for a method, or with a seed missing, counts as a failure of that
  method, unless the crash is repaired. One such state is left out for that method. A method with failures in more than
  one state is dropped, and its tests count as "not tested", never as passed.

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
people is the worst size rule) did not survive a better measure on the tuning states. Equal people is the simpler rule,
and its elements leave districts closer to equal people. `even+county` stays in as a comparison.

**Family B, question 1 (cost at `fin` and at `pol`).** One choice is changed with everything else equal:

| Test | Compared | Choice |
|---|---|---|
| B1 | `elements-30/people` against `elements-30/even` | size rule: equal people, or even area with a limit on people |
| B2 | the same with 100 elements per district | |
| B3 | `elements-30/people+county` against `elements-30/even+county` | the same size rules, with county lines |
| B4 | `elements-30/people+county` against `elements-30/people` | county lines as hard edges |
| B5 | the same with 100 elements per district | |
| B6 | `elements-30/people+county+gradation` against `elements-30/people+county` | gradation limit |
| B7 | `cells/people` against `cells/none` | pull of a cell: density squared, or density |
| B8 | `cells/people+direction` against `cells/people` | direction of county lines |

Eight tests at each of two stages: one family of 16. We expect a lower cost at `fin` in B4 and B5, perhaps too small for
this test to show, and nothing "better" at `pol`.

**Family C, question 1 without a solver.** `theory_checks.py price --held-out` runs once. It measures how much longer
the shortest border between two sides of a strip gets when it must follow whole elements. It draws no districts, so no
solver can hide an effect. The elements are the ones that districts are made of (`elements.build_elements`), and their
number is matched between the variants. The tests are about the mean over states of 100 * log(price ratio).

There are two measures, and neither is trusted alone. `price_per_district` takes windows of district size, so every
district counts the same. It lets an element carry a few block groups from one fixed side of a window to the other, so
the price can fall below 1. `price_strict` forbids that, but it must leave out the windows where an element touches both
sides. The two disagreed about the size rule with 30 elements on the tuning states. So a verdict needs the same answer
from both, in the same direction.

One size decides every test of this family, for a difference and for no difference: **3%**.

- *matters:* the interval excludes 0, corrected p < 0.05, and the mean is at least 3% away from 0;
- *no difference that matters:* the whole interval lies inside plus or minus 3%;
- *unclear:* everything else, also when the two measures give different answers.

The tests are C1, both cases of C2, and C3: a family of four for Holm's method.

- **C1, county lines.** Elements that do not cross county lines against elements that may cross them; equal people, 30
  elements per district. Claim: *matters*, with a shorter border.
- **C2, size rule.** Even area with a limit on people against equal people, 100 elements per district, without and with
  county lines. Claim: *no difference that matters* in both cases.
- **C3, real border lengths.** Elements cut by a builder that takes every border as equally long, against the builder
  that sees the real lengths; equal people, 30 elements per district, no county lines. Claim: *matters*, the blind
  builder gives longer borders. This is a statement about the builder of the elements, not about their size, so it
  changes no verdict of question 1.

The tuning states, in percent, with the bootstrap interval of `analyse.py` (five states, so the intervals look more
certain than they are, and the corrected p cannot fall below 0.25, so *matters* is out of reach):

| Test | `price_per_district` | `price_strict` |
|---|---|---|
| C1 | -6.0 [-8.8, -3.2] | -4.6 [-7.8, -1.6] |
| C2 without county lines | -1.4 [-2.3, -0.6] | -1.5 [-2.4, -0.9] |
| C2 with county lines | +0.8 [-1.0, +2.8] | +0.3 [-1.0, +2.1] |
| C3 | +10.9 [+10.0, +11.9] | +11.1 [+9.7, +12.4] |
| side: size rule with 30 elements, without county lines | +2.7 [+0.9, +4.3] | +1.5 [+0.1, +3.2] |
| side: size rule with 30 elements, with county lines | +4.7 [+2.0, +8.6] | +1.9 [+0.7, +3.3] |
| side: even area without any limit on people, 30 elements | +0.5 [-4.3, +5.0] | +2.6 [-0.4, +6.6] |
| side: the same with 100 elements | -1.8 [-2.4, -0.9] | -1.8 [-2.8, -0.9] |

If these means and spreads are true, the interval at 32 states is plus or minus 0.3% to 1.5%. Then C1 comes out as
*matters* in 98% of studies, C3 in all, and each case of C2 as *no difference that matters* in more than 99%.

**There is no claim about the size rule with 30 elements.** The tuning states lean to equal people there. That result is
reported next to C2, and any sentence that says the size rule makes no difference must name it and the 100 elements.

Side results get the same three words, with a correction of their own, and change no verdict. They are C1 with 100
elements and with the other size rule, C2 with 30 elements, C3 with county lines and with 100 elements, and even area
*without* any limit on people against equal people in four cases. `price`, which adds up km over whole strips, so that
long borders in the country decide it, is printed without a verdict. When no window of a state can be measured strictly,
that state is left out of `price_strict`; with more than one such state the verdict is *unclear*.

An earlier version measured simple nearest-seed cells instead of the real elements. There the county effect was about
-12%, twice the effect in the table, because the real builder already follows short borders. That number is not used.

**Family D, how much a start can matter.** `rough` against `metis` at `pol`, one test. If the verdict is "too small to
matter", the last steps wipe out even a very bad start, and a better start, with a mesh or without, cannot be expected
to change finished maps. If it is "worse", starts do matter, and family A decides about the mesh.

**Quick maps, "faster" (cost at `des`).** Both candidates against `metis` and `metis-county`: four tests. `des` stands
for a visitor who does not wait. *Faster* means: a lower cost at `des` by 2% after the baseline got the same seconds.
Otherwise the answer to "faster" is no or not shown, by the same rules as for finished maps. On the tuning states the
seconds up to `des` are 0.71 for elements, 0.86 for cells, 0.50 for `metis` and 0.59 for `metis-county`. So against
`metis` both candidates would meet the best of 2 starts.

**Best of N.** Reported without a test: cost and Polsby-Popper score of the best of 1, 2 and 3 starts (`--best-of`).

**What this number of states and seeds can show.** On the tuning states the difference between two methods varies by
1.4% from state to state at `pol` with 8 seeds, and the noise between seeds explains all of that. With 32 states and the
seeds above, the 95% interval at `pol` should be about plus or minus 0.6% of cost and 0.004 of Polsby-Popper score. In
300 made-up studies for each true gain, with this noise, both baselines and all rules for a yes, the answer was "yes" in
none at 0% and 1%, in 19% at 2%, in 84% at 2.5% and in all at 3%. So a gain of 3% is found, and a gain of just 2% is
mostly not. "Too small to matter" was reached in 99% or more of the studies when the true gain was 0% or 1%. A candidate
that needs more seconds must gain more: about 1.7% more for the best of 2 starts. `fin` is much noisier: about plus or
minus 4%, and after the correction only effects above about 7% are found reliably. Smaller ones at `fin` will end as
"not shown".

## Decisions

**Question 2, "districts are better when they start from a mesh":**

- **Yes,** when a candidate of family A meets all of these against both `metis` and `page`:
  - its cost at `pol` is "better";
  - its Polsby-Popper score and its number of split counties are not "worse";
  - its mean gain is at least 2% when the baseline gets the same seconds, also after leaving out any one state. So no
    single state can carry a yes. The median over the states is printed next to the mean.
- **"Only for quick maps",** when the answer is not yes but a candidate meets the same conditions at `des` against both
  `metis` and `metis-county`. This claim must name that limit, and it takes the place of "no".
- **No,** when each candidate is "too small to matter" or "worse" at `pol` against at least one of the two baselines.
  This uses the comparison start by start, where a candidate keeps its extra seconds for free. The sentence for a no is:
  "A mesh as a start does not give better finished maps with this local search."
- **Not tested,** for a candidate that lacks one of its two baselines or was dropped. Then "no" is not possible either.
- **Not shown,** otherwise.

**Question 1.** Each choice of family B gets one verdict. The first one that fits counts:

- *Sets the finished districts:* a test of it in family B is "better" at `pol`.
- *Sets the mesh only:* C1 *matters* with a shorter border (for county lines), or one of the two cases of C2 *matters*
  (for the size rule, and the text names the better rule and the case).
- *Gives a better balanced start only:* a test of it is "better" at `fin`. A balanced start is not a mesh, so this
  is no claim about the mesh.
- *Not tested:* one of its tests is missing.
- *Does not matter:* every test of it in family B is "too small to matter" at `pol`. For county lines C1, and for the
  size rule both cases of C2, must also show *no difference that matters*. For the size rule the sentence is: "Which of
  these two size rules is used does not matter for finished districts, or for the borders of elements when there are 100
  per district", followed by the side result for 30 elements. It is never "population density does not matter".
- *Not shown:* everything else.

A "worse" result is reported as harm, and so is a C1 that *matters* with a longer border. Inputs that were settled on
the tuning states or by argument keep the verdict of `docs/mesh-size/theory.md`, marked "tuning states only".

`question_2` and `question_1` in `analyse.py` apply these rules.

## When a claim is dropped

- **A mesh as a start is closed for this project** when the answer to question 2 is no: no mesh code goes into
  `redistricting/` or `site/`, and STATUS.md gets the numbers. No further variants are tried on the held-out states.
- **Question 1 is answered "none for finished districts"** when no choice is "better" at `pol`. C1 can still support
  "county lines shape the mesh", and the text must then say that finished districts do not change.
- **A route is dropped** when its candidate is "worse" than `cells/none` (for cells) or `metis` (for elements) at `pol`.
- The result stands whatever it is. The held-out states are not run a second time with other settings.

## Time and stop rules

- **Budget:** about 2 hours on one processor slot. The solver part has 17 methods, 32 states and 6 seeds (3 in the
  four large states): 3,060 starts. From the seconds of the tuning run, scaled with the number of block groups (and
  with districts times block groups for the starts), it takes about 1.6 hours. Family C takes about 25 s for a tuning
  state. Scaled in the same two ways, that gives 0.25 to 0.5 hours for the 32 states. The large states were not timed,
  because no held-out state may run before the review; the total could reach 3 hours. Eight seeds would add half an
  hour and narrow the interval at `pol` only from 0.6% to 0.5%, so the plan has six.
- **One run.** `run.py` accepts for the held-out states only the methods, the seeds and the output file named here. A run
  that was stopped goes on where it was; no line is ever made twice.
- The run goes state by state. Nothing is analysed before all states are done. The runner prints no scores.
- If a method crashes or runs out of memory in a state, it leaves no result line for that state, and the runner goes on
  with the next one. The crash may be repaired and the state run again. The repair and its reason then stand in the
  commit and in the report, and this file stays as it is, so its hash stays too. Without a repair that state counts as a
  failure of the method. `analyse.py --plan` checks all 17 methods, 32 states and their seeds, and prints what is missing
  before any result. A result line that exists is never replaced. Family C has no answer until all 32 states are there.
- **Stop rule.** If the solver part is not done after 3.5 hours of its own running time (waiting for a slot does not
  count), methods are dropped for all states, in this order, until the rest fits in one more hour: `rcb`, `random`,
  `elements-30/people+county+gradation`, `cells/people+direction`. The choice looks at time only. Families A, C and D
  are never cut. Lines of a dropped method stay in the file; `analyse.py --drop` leaves it out and its test is "not tested".

## Commands

```
sha=$(sha256sum research/mesh_size/plan.md | cut -d' ' -f1)
python research/mesh_size/run.py --set heldout --seeds 0-5 --out heldout.csv --plan-sha $sha
for st in AL AR AZ CA CT FL GA IA IL IN KS KY MD MI MN MO MS NC NE NJ NM NV NY OH OK OR SC TN TX UT VA WA; do
    out=research/mesh_size/results/heldout_price_$st.csv
    [ -e $out ] || python research/mesh_size/theory_checks.py price --held-out --plan-sha $sha --states $st --out $out
done
python research/mesh_size/analyse.py heldout.csv --plan \
    --price-files $(cd research/mesh_size/results; ls heldout_price_*.csv)
```

The analysis stops when the price files do not hold exactly the 32 states. It reads the solver part only as a whole:
the methods that lack lines are named, and dropped by the rule above.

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
  Without that step the local search ended at about the same cost: `metis` in CO and WI at `des` (own test, 6 seeds), and
  `elements-30/people+county` against `metis` in LA and MA at `pol` (the reviewer's test, 6 seeds): -0.1% and -0.5%
  without the step, -0.8% and +1.1% with it.
- Elements that keep to county lines split fewer counties before the local search (18.0 instead of 20.1 per state at
  `fin`). After the full search the difference is gone (7.5 and 7.5).
- Family A on the tuning states: `elements-30/people+county` against `metis` -0.4% [-1.4, +0.7] and against `page` +0.2%
  [-0.4, +0.9]; `cells/people` -0.3% [-1.0, +0.4] and +0.2% [-0.3, +0.6].
- After the same seconds, `cells/people` is 1.2% worse than `metis` at `pol`. At `des` both candidates are worse than
  `metis` by 3% to 4%. We expect "no" for "faster" as well.
- `metis` was picked from 12 settings of METIS on these states, by its Polsby-Popper score at
  `raw` and `fin`.

## Limits, known before the run

- A mesh inside the search is not tested, see the top of this file.
- Cells with a price for crossing a county line have no arm in this run. On the tuning states that price lowered the cost
  of `cells` at `fin` by about 11%, and by less than 1% at `pol`. County lines are tested with elements only (B4, B5).
- `even` contains a limit that uses population density, so no test here removes the density completely, except the side
  result without a limit in family C.
- The maps are judged by the same cost that the local search lowers.

## Changes after the review

The first version had the SHA-256 476d56ee01c280324b0512ab091aeab55ec22f5e1a80db3b20d70bda64a87eb6 (commit e643dd4). A
reviewer who had written none of it asked for changes. All of them were made before any held-out run:

1. A missing test counted as passed, so a dropped candidate could win. Now it is "not tested".
2. A method with broken maps in several states was still compared on the other states. Now it is dropped.
3. Lost lines were not noticed. Now they are named, and they count as failures. The price files must hold all 32 states.
4. The rule about seconds stood only in the text. Now it is in the code, with a number of starts. Question 1 now has one
   command that includes family C.
5. "Faster" had no definition.
6. Family C measured other elements than the ones districts are made of. With the real elements a verdict now needs two
   measures that agree, and the four tests are corrected together. `theory_checks.py` now also asks for the hash of this
   file.
7. C1 held for any value below 0, and C2 allowed up to 5%. Both now use 3%. C2 makes a claim only for 100 elements per
   district. The claim for 30 elements was taken back after the new tuning numbers, which lean to equal people. C3 is
   new. It came from the same tuning numbers and needs no extra run.
8. `even` was called a control for population density. It is a second size rule.
9. A "no" is limited to a mesh as a start.
10. The text said that an effect of 2% is found almost surely, which is wrong, and it did not say what had been run on
    the held-out states before.
11. A yes must survive leaving out any one state, quick maps have the same conditions on shape and split counties as
    finished maps, and B7 and "better at `fin` only" have names that say what they are.

