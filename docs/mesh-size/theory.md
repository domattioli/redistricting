# What should set the mesh size when the task is to draw districts?

Note (2026-12-25): the commuting-zone file behind the rows below is no longer kept here, because its source states no
clear licence. The numbers are as measured before; `theory_checks.py` now skips that input.

The size function `h` says how long the side of a mesh element should be at every place. This note asks which inputs
should set it. It rests on short derivations, on papers ([sources.md](sources.md)) and on small checks in five tuning
states: Pennsylvania, Wisconsin, Colorado, Louisiana and Massachusetts. The checks run with
`research/mesh_size/theory_checks.py`; the size function is `research/mesh_size/fields.py`. No check of this note was
run on any other state. Two rows of the verdict table quote published results that cover more states: ZIP areas (44
states) and social ties (15 states). They concern split counties and failed runs, not meshes. The final test on the
other states belongs to [the plan of the study](../../research/mesh_size/plan.md).

## The answer

**The mesh should follow real borders: first their length, then county lines. Between the two size rules that were
compared, equal people and even area with a limit on people, there is no clear winner, and equal people is the
default.** This holds for the five tuning states. It is not confirmed before the other states are tested.

1. **One element per district: only people set the size, and they leave nothing to choose.** Equal people fixes the
   area of every district once its place is known. All other inputs can only change where a district lies and what
   shape it has.
2. **Many elements per district: cut the elements along short real borders.** This input matters most. A mesh that
   ignores border lengths makes borders 11 percent longer with 30 elements per district and 6 percent longer with 100,
   in all five states.
3. **County lines that no element crosses come second.** They shorten borders by another 5 to 6 percent. With 100
   elements per district this is clear on both measures below; with 30, one of them leaves doubt.
4. **The size rule comes last.** With 100 elements per district both rules differ by less than 2 percent. With 30 the
   result is unclear and leans to equal people. This does not say that population is unimportant: even area needs a
   limit on people as well, or one element can hold a whole district.
5. **Smaller elements near a line, the coast or a narrow place do not help.** None of eleven inputs earned a place in
   the size function.
6. **A mesh cannot beat a good search on block groups.** Every plan made of whole elements is also a plan made of
   block groups. Elements can save time or help a search that gets stuck; they cannot reach a better optimum.

"Matters" means in this study: the 95 percent interval is clear of zero and the mean is at least 3 percent. "No
difference that matters" means: the whole interval lies within plus or minus 3 percent. Everything else is "unclear".
The value of 3 percent was chosen after the tuning states were seen and before any other state was tested.

## One element per district

Let `P` be the people of the state, `k` the number of districts and `rho` the people per square kilometre.

**The size is an output.** District `i` must hold `P/k` people, so its area is `P / (k * mean of rho in i)`. This is
an identity. With `h` as the square root of the area:

    h(x) = sqrt(P / (k * rho_s(x))),   rho_s = rho averaged over the district around x

The only number left is the length over which `rho` is averaged, and the district itself sets it: about half an
element. For a square of side `h`, the distance between two random points along one axis has a standard deviation of
`h / sqrt(6) = 0.41 h`. The check agrees.

| Averaging length, in element sizes | 0 | 0.1 | 0.3 | 0.5 | 0.8 | 1.2 |
| --- | --- | --- | --- | --- | --- | --- |
| Share of the size differences that `h` foretells (R2, mean of five states) | 0.25 | 0.47 | 0.72 | 0.80 | 0.74 | 0.63 |
| Slope of real size on `h`, both as logarithms (1 is right) | 0.35 | 0.53 | 0.77 | 1.00 | 1.46 | 2.44 |

The real districts are 40 equal-people plans per state from random starts. The place alone explains 88 to 96 percent
of the differences in size. At a given place, the size still varies by a factor of 1.12 to 1.23 from plan to plan.

**The gradation limit does not fit here.** Mesh generators bound the change of `h`, often to 0.2 or 0.3 km per km.
Between a city and its surroundings, equal people needs a change above 1. With a limit of 0.3, elements on 90 percent
of the land in Colorado would hold anything between 0.1 and 4 times an equal share of people. The limit protects the
shape of triangles in a simulation. Districts have no such need.

**The weight of a centroidal mesh is a red herring.** For a centroidal Voronoi mesh with weight `w`, the centres
spread like `w^(1/2)` (Hardin, Saff and Vlasiuk, Theorem 1.3). So `w = rho` gives cells with area `rho^(-1/2)` and
too many people in cities, and `w = rho^2` gives equal people in the limit of many cells. The check shows how far
away that limit is.

| Cells per district | People per cell, standard deviation / mean: `w = rho` | `w = rho^2` |
| --- | --- | --- |
| 1 | 0.48 to 1.40 | 0.34 to 0.67 |
| 5 | 0.81 to 1.65 | 0.37 to 0.63 |
| 25 | 0.87 to 1.42 | 0.44 to 0.63 |

So the cells need balancing weights in any case. Then `w = rho` has a reason of its own: for the cost
`integral of w |x - c|^2` under equal people, the border between two districts is the set where
`w(x) (|x - c_i|^2 - |x - c_j|^2) = (a_i - a_j) rho(x)`. It is a straight line exactly when `w` is a multiple of `rho`.
That is the population-weighted balanced power diagram of Cohen-Addad, Klein and Young.

**Even that is not the shortest border.** At fixed people per district, the total border is shortest when every border
has the curvature `(a_i - a_j) rho(x)`, three borders meet at 120 degrees, and borders reach the state outline at 90
degrees. Borders are almost straight in empty land and may bend in cities. No size function is needed to state this,
and a flow that shortens borders reaches it directly (compare Jacobs and Walch).

## Many elements per district

**Whole elements only take plans away.** The plans made of whole elements are a subset of the plans made of block
groups. The best plan on elements is therefore never better for the same goal. A coarse mesh is useful for speed, for
a start, or to force a rule such as whole counties.

**Tolerance sets the smallest useful number.** If all elements hold about the same people, a district can miss its
target by about half an element. Balance within a share `e` of a district needs elements below `2 e` of a district:
at least 10 elements per district for 5 percent, 50 for 1 percent and 500 for 0.1 percent. A district has about 600
block groups. So elements can only serve as a coarse level, and the last step must run on block groups.

**What an element mesh costs in border length.** The check lays strips over a state and finds the shortest border
that separates both sides, once on block groups and once on whole elements. No districts and no solver are involved.
The price is the ratio of both lengths; 1.00 means no loss.

The elements are the ones that this study makes districts from: block groups grouped by METIS along short real borders
(`elements.build_elements`). Every variant has the same number of elements. There are three measures:

- *Per district* averages over squares of district size around random people, so every district counts the same, as in
  mean compactness. An element belongs to a side when its middle lies there. It may carry a few block groups from one
  fixed side to the other, so this price can come out too low, even below 1.
- *Strict* does not allow that. It drops the squares where one element touches both sides, at most 6 percent of them.
  A verdict needs both of these measures.
- *Total km* adds up km over strips across the whole state, so long borders in the country decide it.

| Elements | 30 per district: per district | strict | total km | largest element, share of a district | 100 per district: per district | strict | total km | largest element |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Equal people | 1.13 | 1.20 | 1.08 | 0.10 | 1.13 | 1.16 | 1.09 | 0.04 |
| Equal people, county lines not crossed | 1.06 | 1.15 | 1.01 | 0.13 | 1.08 | 1.10 | 1.03 | 0.04 |
| Even area, at most 10 percent of a district | 1.16 | 1.22 | 1.11 | 0.17 | 1.11 | 1.14 | 1.07 | 0.11 |
| The same, county lines not crossed | 1.11 | 1.17 | 1.06 | 0.17 | 1.08 | 1.11 | 1.04 | 0.12 |
| Even area without a limit | 1.13 | 1.24 | 1.10 | 1.22 | 1.11 | 1.13 | 1.07 | 0.53 |
| Equal people, border lengths ignored | 1.26 | 1.35 | 1.21 | 0.12 | 1.20 | 1.23 | 1.20 | 0.04 |
| The same, county lines not crossed | 1.10 | 1.19 | 1.05 | 0.10 | 1.10 | 1.12 | 1.07 | 0.04 |

Differences between pairs in percent of border length, with the 95 percent interval over the five states (t interval of
the mean log ratio, one value per state):

| Comparison | 30: per district | 30: strict | 100: per district | 100: strict |
| --- | --- | --- | --- | --- |
| Border lengths ignored, against used | +10.9 [+9.4, +12.4] | +11.1 [+9.0, +13.2] | +6.1 [+2.8, +9.3] | +6.4 [+2.9, +9.9] |
| The same with county lines not crossed | +3.9 [+0.1, +7.8] | +3.1 [+0.7, +5.5] | +2.0 [+0.5, +3.5] | +1.6 [-0.2, +3.4] |
| County lines not crossed, equal people | -6.0 [-10.7, -1.3] | -4.6 [-9.9, +0.7] | -4.6 [-8.8, -0.5] | -4.5 [-8.6, -0.4] |
| County lines not crossed, even area with limit | -3.9 [-8.6, +0.8] | -4.2 [-8.8, +0.5] | -2.4 [-6.7, +1.8] | -2.7 [-6.9, +1.5] |
| Even area with limit, against equal people | +2.7 [-0.2, +5.5] | +1.5 [-1.1, +4.1] | -1.4 [-2.8, -0.0] | -1.5 [-2.7, -0.3] |
| The same with county lines not crossed | +4.7 [-0.8, +10.3] | +1.9 [-0.1, +3.9] | +0.8 [-2.2, +3.8] | +0.3 [-2.2, +2.7] |

Border lengths and county lines do part of the same work: shortest borders often are county lines, so a builder that
sees lengths finds many county lines by itself. Without border lengths, county lines are worth 13 percent instead of 6.

The two size rules are these; the limit on people is what keeps even elements usable in cities:

    equal people:  h(x) = sqrt( P / (m * k * rho_s(x)) )                                m elements per district
    even area:     h(x) = min( h_even, sqrt(share * P / k / rho(x)) ),   share = 10 percent

**A simpler mesh, as an upper bound.** The first version of this check used nearest-seed cells that ignore border
lengths (`theory_checks.py seed_cells`). There, county lines are worth -12.2 [-19.5, -4.9] percent with 30 elements
and -3.9 [-7.2, -0.7] with 100, and the size rules differ by -1.1 to +1.7 percent. These numbers are too high for the
elements of this study. They serve only to sort out the many other lines and inputs: what brings nothing there will
hardly bring more to elements that already see border lengths.

This check was corrected twice, each time because it had said too much. At first it had only the total km and called
equal people the worst size rule; the measure per district did not support that. Then a review found that it used the
simpler cells, which doubled the worth of county lines.

**Lines instead of size.** Real borders have very different lengths for the same distance. The shortest cut on block
groups is only 0.57 to 0.68 of the length of a cut along a straight line, and it follows some lines far more often than
chance.

| Line | Share in the shortest cuts / share in the strips around them (WI, CO, LA, MA, PA) | Same, borders on county lines left out |
| --- | --- | --- |
| County | 4.1, 2.9, 2.4, 1.8, 4.0 | |
| Commuting zone (all are county lines) | 4.2, 2.8, 2.6, 1.7, 4.6 | |
| County subdivision | 1.2, 2.0, 1.3, 2.0, 1.6 | 1.2, 1.8, 1.1, 2.1, 1.5 |
| Primary road | 1.0, 1.9, 1.5, 1.7, 1.2 | 1.6, 3.1, 1.9, 1.8, 1.4 |
| River | 1.2, 1.9, 1.1, 1.6, 1.2 | 1.7, 1.4, 1.1, 1.8, 1.2 |
| Place (city limits) | 0.6, 0.7, 0.8, 1.3, 0.8 | 0.9, 0.9, 1.0, 1.3, 0.8 |

A border gains only when it lies on such a line. Smaller elements near the line do not bring it there. In the simpler
mesh, with the same total number, smaller elements near any of the eleven tested inputs changed the price per district
by -1.7 to +4.3 percent. No gain was clear of zero; the losses near the outline and near narrow places partly were.

**Direction.** A metric tensor stretches elements along a line. A rectangle stretched by the factor `s` keeps `4 s /
(1 + s)^2` of its compactness: 0.99 at 1.25, 0.96 at 1.5, 0.89 at 2 and 0.75 at 3. That is the certain cost. The gain
is uncertain, because a border next to a county line and parallel to it gains nothing. A hard line has the gain
without the cost.

## The four hypotheses

| Hypothesis | Verdict | Why |
| --- | --- | --- |
| T1. With one element per district, equal people alone fixes the size. | **True, by identity.** | See above. Other inputs can change place and shape only. A smoothing length other than about half an element, or a gradation limit, breaks equal people. |
| T2. With many elements the size is free, and an input earns its place only by putting borders where district borders should run. | **True, but the freedom is worth little.** | Real border lengths and county lines earn a place. Two very different size rules differ by 1 to 5 percent, and mostly not clearly. |
| T3. A centroidal mesh with weight `w` has `h` like `w^(-1/4)`, so `w = rho^2` gives equal people. | **True in the limit, of no use here.** | At one cell per district, people per cell still spread by 34 to 67 percent. Balancing is needed anyway, and then the weight to use is `rho`. |
| T4. After the same finisher the effect of the start may vanish. | **Partly answered.** | Mesh starts and METIS starts end about the same on average. A crude start was not tested by the rules of the plan. See [result.md](result.md). |

## Verdict for every input

"Alone" and "after county" say how much the price per district changes with 30 elements per district when no element may
cross this line, without and with county lines in the mesh. "As size" says how much it changes when elements near the
input are smaller, at the same total number. Minus is better. Means of five states, in percent. These three numbers
come from the simpler mesh and are upper bounds. "Real mesh" marks numbers from the elements of this study.

| Input | Role | Formula | Reason | Evidence so far | What would refute this |
| --- | --- | --- | --- | --- | --- |
| **Population density** | Size | `h = sqrt(P / (m k rho_s))`, `m` elements per district | Equal people is a hard rule. At `m = 1` it fixes the size; at larger `m` it keeps elements small enough to balance. | `m = 1`: R2 0.68 to 0.91, slope 0.92 to 1.04. Real mesh, equal people against even area with a limit on people: unclear at 30, no difference that matters at 100. | Even area with a limit is better by 3 percent or more on the other states. |
| Smoothing length of the density | Smoothing | 0.5 `h` | A district averages over itself. | R2 is highest from 0.4 to 0.6 in all states. | A better fit at another length on the other states |
| **County lines** | Hard edge | No element crosses them | Shortest cuts follow them, and county respect is a goal of its own. | Real mesh: -6.0 at 30 and -4.6 at 100 with equal people. Upper bound -12.2. As size -1.7, not clear of zero. | On the other states the interval reaches zero or the mean is below 3 percent. |
| **Real border lengths** | Weight of the cut between elements | Elements are cut where the shared border is short | Shortest cuts are 0.57 to 0.68 of straight ones. An element with a short outline leaves the short borders open for districts. | Real mesh: without them +10.9 at 30 and +6.1 at 100, in all states | The same rule on the other states |
| Number of districts `k` | Size | In the formula above | Sets the scale of everything. | By identity | None |
| Tolerance `e` | Size, as a limit | At least `1 / (2 e)` elements per district | Elements must be small enough to balance. | By arithmetic; the last step runs on block groups. | None |
| Block group size | Size, as a lower limit | `h >= sqrt(area of the unit)` | Units are not cut. | A district has about 600 block groups. | None |
| Gradation limit `g` | Not an input | | Protects the shape of triangles, not of districts. Breaks equal people at `m = 1`. | `g = 0.3` against none: -1.2, not clear of zero | A clear gain of either on the other states |
| Population gradient | Not an input | | It is already in the density. | As size -0.5 | A clear gain as size |
| State outline, curvature, coast | Domain only | Borders end there at 90 degrees | The outline is fixed. More elements there buy nothing. | As size +4.2, clearly worse | A clear gain as size |
| Narrow places, medial axis | Not an input | | Water flow needs several elements across a channel; a district border needs one. | As size +4.3 | A clear gain as size |
| Distance to the neighbour state | Not an input | | No district crosses the line, and the outline costs every plan the same km. | As size +2.6 | A clear gain as size |
| County subdivisions (towns) | Hard edge in town states, for study only | No element crosses them | In New England, towns are what counties are elsewhere. | Alone -4.0, after county +0.4; Massachusetts -9 and -5 | A gain in states without strong towns, or none in New England |
| Places (city limits) | Not an input | | Districts must cut large cities anyway, and small places fit inside one element. | Alone +1.7, after county +0.4, as size +0.9 | A clear gain after county |
| Primary roads | Not an input | | They run through cities, where people are. | Alone -3.6, after county -2.0, mostly from Colorado; as size +0.3 | A clear gain after county in most states |
| Rivers, lakes | Not an input | | Few borders lie on them. | Alone -0.1 and +0.3, after county +0.3 and 0.0 | A clear gain with a finer river map |
| Commuting zones | Not an input | | Their borders are county lines, so they add nothing to them. | Alone -4.5, after county +0.2 | A clear gain after county |
| Commuting ties between counties | Not a size input | At most a weight between elements | A tie joins two places. It says nothing about size. Only county pairs are at hand. | Argument only | Plans with such weights are more compact or split fewer counties |
| Watersheds | Not an input | | A river, with its towns, runs through the middle of a watershed. Its edge is mostly empty land. | Total km only: large ones alone 0, after county 0; small ones +2 and +2 | A clear gain after county |
| Ridges, elevation | Not an input | | Few people live on ridges, so the density already shows them. | Total km only: alone 0, after county 0 | A clear gain after county in mountain states |
| School districts | Not an input | | In many states they repeat towns or counties. | Total km only: alone -5, after county 0; in Massachusetts they help like towns | A clear gain after county outside New England |
| ZIP areas | Not an input | | They are mail routes, and they cross county lines. | Neutral maps that try to keep ZIP areas whole split 1,075 counties, against 382 when they try to keep counties whole (medians added up over 44 states). | Whole ZIP areas without more split counties |
| Social ties | Not an input | | A tie joins two places and says nothing about size. | No usable evidence: the existing maps on Census borders are stuck at their start in 15 states. | A repaired map set with shorter borders |
| Communities of interest | Not an input | | Out of scope by the constitution. There is no national data set, and choosing one would be a political choice. | None | None |
| Present district lines | Not an input | | They were drawn with knowledge of votes and incumbents, so they could carry forbidden inputs into the mesh. | None, on purpose | None |

Forbidden inputs. The constitution of this repository keeps them out, and nothing was computed with them.

| Input | Reason |
| --- | --- |
| Race | May only be used to measure finished plans, never to draw them (Principle I). |
| Party and votes | The solver is party-blind by definition (Principle I). A mesh that is finer where one party lives would decide outcomes before any plan is drawn. |
| Incumbents | Same rule. Present district lines carry this input in a hidden form. |

## Two other routes, both dropped

**A density-equalising map.** Stretch the state until people are spread evenly, draw even cells there, map back. Such a
map can only keep shapes where the logarithm of the density is harmonic, so where it has no peaks or dips. Cities are
peaks. The map therefore stretches the land, by a median factor of 1.3 to 2.2, and districts pay for it. With less
smoothing it was worse in all five states. It also solves a problem that the balanced power diagram does not have.

**An advancing front.** Draw one district after another from the edge inwards. The last ones get what is left: in
Wisconsin the first half of the districts has a compactness of 0.32 and the second half 0.23.

Mean compactness (Polsby-Popper) of finished plans, 12 seeds (map: density averaged over half a district):

| Start | WI | CO | LA | MA | PA |
| --- | --- | --- | --- | --- | --- |
| Balanced power diagram | 0.339 | 0.354 | 0.207 | 0.286 | 0.344 |
| Density-equalising map | 0.295 | 0.312 | 0.188 | 0.294 | 0.319 |
| Advancing front | 0.285 | 0.303 | 0.168 | 0.237 | 0.269 |

## What is known and what is new

Known: the density law of centroidal cells; balanced power diagrams for districts; size functions with curvature,
feature size and a gradient limit; hierarchies of counties and precincts; multilevel districting; density-equalising
maps for districts (Tobler 1973).

New here, as far as a short search can tell:

- The mesh size function treated as an open question for districts, with a verdict per input.
- The ranking for elements made of block groups: border lengths first, county lines second, size rule last.
- The price check, which compares meshes without drawing one district.

## Limits

- Five states chose these verdicts. They count as tuning evidence until the other states confirm them.
- The checks tried about 30 variants per mesh size. A single small gain can be chance. Only the worth of border lengths
  is clear in all five states on both measures.
- The two measures disagree by up to 3 percent about the size rule with 30 elements. That is as large as the effect.
- The price check looks at one border at a time and ignores equal people. A real plan needs both.
- Rivers and lakes come from a coarse map (Natural Earth). A finer map could raise their numbers.
- Results for watersheds, school districts and ridges use layers of an open pull request; they are not in the script.
- Whether counties, watersheds, commuting zones or social ties explain which places stay together across many neutral
  maps is a separate question. It was not tested here.
