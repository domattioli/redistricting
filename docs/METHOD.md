# `redistricting`: fair congressional districts by meshing science

<p align="center"><img src="assets/redistricting_all_states.png" width="900" alt="Generated congressional districts for all 50 states"/></p>

A congressional plan is a **domain decomposition**: split a domain into *k*
subdomains with equal load (population), small interfaces (compact districts)
and no disconnected pieces (contiguity). That is the same problem as
partitioning an unstructured mesh across MPI ranks, for example ADCIRC's
`adcprep` split of a coastal mesh. `redistricting` applies the standard meshing
tools to Census population:

| Step | Meshing technique | Redistricting role |
|---|---|---|
| 1. Neighbours | Element adjacency: two block groups are neighbours when they share a stretch of border | The graph every later step works on; parts that touch nothing are joined by a listed water link (see "What contiguous means here") |
| 2. Seed | Recursive coordinate bisection (RCB) along principal axes | Deterministic, balanced start (no random draw that someone could cherry-pick) |
| 3. Balanced geodesic CVT | Lloyd relaxation: power-diagram assignment, then centroid update. Distances run along the neighbour graph (Dijkstra) | Compact, equal-population districts that go around bays and lakes, not across them |
| 4. Capacity constraint | Damped Newton on the semi-discrete transport dual. The Jacobian is a district-graph Laplacian (diffusion load balancing) | Every district gets about P/k people |
| 5. Contiguity | Connected components over the neighbour graph | Detached pieces join the neighbour they share the most edges with |
| 6. Refinement | Batched Fiduccia–Mattheyses boundary moves (as in METIS) | Balance to about 0.1%; cheapest moves by moment of inertia and border length, with a penalty for each new county split. Block groups that hang on a moving one move along, and two districts may swap one block group each. A move that would disconnect a district is never taken |
| 7. Several starts | The cuts of step 2 are turned by a fixed angle for each further start | The finished plan with the shortest district borders and the fewest split counties is kept (both count equally) |

**The plans stored on the site** come from the solver inside the state page (`site/fair-lines/`),
which runs the same steps in the browser and adds one more, a clean-up:

- Each start uses random centres instead of step 2. The random numbers come from a fixed seed, the same for every
  state, so a second run gives the same maps.
- Before the clean-up, people are made equal: the two neighbouring districts with the steepest difference are joined and
  cut again, by a line, by distance from a random block group, or by moving block groups across the border.
- The clean-up joins two neighbouring districts and cuts them again along a straight line in a random direction, with
  whole counties on each side of the line, or moves one block group across a border. It keeps a change when the map
  gets shorter borders and fewer split counties. Early on it also accepts some changes for the worse, so that it does
  not get stuck (simulated annealing). Every map on the way has whole districts.
- One split county counts as much as 15% of the border length per district of a plain bisection map of that state. The
  formula is the same for every state.
- Out of 8 finished maps per state, the one with the lowest cost is kept. Population differences below 0.15% count as
  equal. The votes in the data files are removed before the solver starts, and it does not use the official map.

```bash
node scripts/solve_plans.js plans/ --starts 8 --seed 1     # draw the maps (Node 22, no packages)
python scripts/store_plans.py --from plans/                # check them, store them, rewrite every number
python scripts/store_plans.py --check                      # do the stored plans and numbers agree?
```

The Python package below has steps 1 to 7 without the clean-up, so its maps differ from the stored ones: with one start
per state they split 846 counties in total instead of 257, and the district borders are 37% longer.

**Novelty: none claimed.** Every step above is an established method (see
References). Balanced centroidal power diagrams for districting go back to
Hess et al. (1965) and Cohen-Addad, Klein & Young (2018), and capacitated
p-median models on network distances come from location science. This
package is a neutral baseline for comparison, not a new algorithm.

## What contiguous means here

A district is contiguous when you can go from any of its block groups to any other
without leaving the district, stepping only between **neighbours**. Two block groups
are neighbours in one of two cases:

1. **Shared border.** Their outlines share a stretch of border of some length in the
   Census Bureau's cartographic boundary file for 2020 block groups
   (`cb_2020_us_bg_500k`, scale 1:500,000, public domain). Touching at one corner does
   not count. The file is cut at the shore of the ocean and the Great Lakes. Rivers and
   inland lakes are not cut out, so the block groups on the two banks of a river are
   neighbours, with or without a bridge.
2. **Water link.** Some parts of a state touch nothing else: islands, and peninsulas
   that are reached only across water. Each such part is joined to the rest by one link
   to the nearest block-group centre. There are 490 of these links in 30 states, and
   they are listed apart from the borders. 400 block groups have no outline in the file
   because they hold only water; 4 people live in them in total. They are joined the
   same way.

The lists are in `site/data/graphs/<ST>.json` (`edges`, `border_km`, `water_links`) and,
for the whole country, in `site/data/national_borders.json`, which adds the 6,220
borders that cross a state line and 2 water links (to Alaska and to Hawaii). The state
files were made by GitHub user Meme-Bo22 (pull request 3). We read the Census file again
with separate code and got the same 647,160 borders, none missing and none extra.
`redistricting/borders.py` has the reader and the check (`pieces`).
`tests/test_stored_plans.py` (state plans) and `tests/test_borderless_plan.py` (the 435
districts without state lines) fail if a stored plan is not in one piece by this rule.

What this rule does not say:

- **The borders are simplified.** The Census Bureau says that these files should not be
  used for geographic analysis that includes area or perimeter calculation, and that some
  small areas are left out. We use them because the detailed files (TIGER/Line) extend
  into the water, so that they count borders in the middle of a bay. The two give different lists
  in states with much water. Lengths in km, areas and Polsby-Popper scores here
  are good for comparing maps with each other. They are not survey values.
- **A very short border counts.** Any length above zero makes two block groups neighbours, although the file is not
  exact to the metre. One stored district depends on that: Colorado's district 1 is held together by a border of 2 m.
  Without all borders shorter than 100 m, 5 of the 435 stored districts would come apart (in Colorado, New York and
  Texas).
- **Water links are the fewest that work.** An island has one link even if ferries or
  bridges go to several places. A real map can use a crossing that is not on our list.
- **Official maps are drawn from smaller pieces.** This site gives each whole block group
  to the official district that holds its centre, but many states split block groups between
  districts. So an official district can look broken here although it is not. We do not
  report a piece count for official maps for that reason.

Earlier versions of this site took the neighbours from a triangulation of block-group
centres. Only 76% of those links are real shared borders (540,608 of 711,039), and 29 of
the 44 stored plans with more than one district had at least one district in more than
one piece on real borders (149 districts). All stored state plans were solved again on
real borders. The triangulation is still used where no outlines are stored (2010
population, other block-group files); the output then says so.

## What "fair" means here

The plan is a function of population counts,
their locations, the borders between block groups, county membership and the state outline. **No** election results, party
registration, incumbent addresses, race or ethnicity data enter the process,
so the plan cannot be tuned for a partisan or racial outcome. The seeds are
fixed, so anyone can rerun the generator and get the same plan. The audit reports the neutral criteria that courts and commissions
use: population deviation, contiguity, Polsby-Popper, Reock and county splits.

## Usage

```bash
pip install numpy scipy "shapely>=2.1" matplotlib   # no package to install: run from the repository root
python -m redistricting --state PA             # one state
python -m redistricting --all --out plans/     # all 50 states (about a minute)
python -m redistricting --state TX --pop-year 2010                    # 2010 population instead of 2020
python -m redistricting --state PA --init random --seed 7            # random start (seed ensembles)
python -m redistricting --state OH --districts 33                    # e.g. a state senate
```

```python
from redistricting import generate_plan
plan = generate_plan("MI")                 # 13 seats (2020 apportionment)
plan.stats.max_abs_deviation_pct, plan.stats.mean_polsby_popper
plan.write("plans/")                       # assignment.csv, districts.geojson, stats.json
plan.write_fort14("MI_population.14")      # the population mesh, loadable by CHILmesh
```

Each `out/<ST>/` directory holds:

- `assignment.csv`: block-group GEOID, district, population. This is the plan as a block-equivalency file.
- `districts.geojson`: district polygons for drawing (union of the cells around the block-group centres, clipped to the state) with per-district stats.
- `stats.json`: plan and per-district metrics, which neighbours were used, the seed, the data vintage, and the run time.
- `map.png`: the map. The palette deliberately avoids a red/blue pair.

`summary.csv` and `all_states.png` cover the whole run.

## Data

| Input | Source | Pinned |
|---|---|---|
| Population | Census *Centers of Population* by block group (`CenPop<year>_Mean_BG.txt`). Default: **2020**, `research/redistricting_2020/CenPop2020_Mean_BG.txt` (50 states + DC, 331,449,281 people; built from the CC0 CRAN mirror `USpopcenters` by `build_cenpop2020.py`, because census.gov is unreachable from the build host). `--pop-year 2010`: the official 2010 file from a public GitHub mirror (national total 312,471,327 incl. PR, exactly the 2010 Census figure) | sha256 |
| Borders | Census cartographic boundary file `cb_2020_us_bg_500k` (2020 block groups, 1:500,000, public domain), stored as lists in `site/data/graphs/`, `site/data/shapes/` and `site/data/national_borders.json` | sha256 of the source file, in `redistricting/borders.py` |
| Outlines | `us-atlas@3.0.1` `states-10m.json` (Census cartographic boundaries 1:10M), from the npm registry | npm sha512 integrity |
| Seats | 2010 and 2020 House apportionment (435 each) | in code |

Downloads are cached in `~/.cache/redistricting` (or `$REDISTRICTING_CACHE`);
the 2020 file is copied there from the repository and hash-checked. If the
checkout has no copy, the Bureau's own `CenPop2020_Mean_BG.txt` is downloaded
from census.gov and checked against its own pinned sha256, so the first run
needs network. Any other Centers-of-Population block-group file can be passed
with `--cenpop` (same format). The default run combines 2020 population with
2020 seat counts. The repository's 2020 copy comes from a mirror, not
census.gov directly; verify it against the Bureau's `CenPop2020_Mean_BG.txt`
before using a plan for anything official.

## Results (2020 block groups, 2020 seats)

All 50 states (435 districts, 239,209 block groups), solved on real shared borders by the state page's solver with 8 starts per state. Every district is one piece on real borders and the listed water links.
Largest difference from equal population: 0.10% (CT). Mean Polsby-Popper of the 44 states with more than one district: 0.40. Split counties in total: 257. District borders in total: 65,095 km.
`scripts/store_plans.py` writes the table and the line above it from the stored plans.

Polsby-Popper is 4π × area / perimeter². Here it is measured on the Census outlines, so a jagged coast lowers it: Alaska as one single district scores 0.01. Earlier versions of this table measured it on the drawn cells, which are smoother; those numbers (mean 0.42) cannot be compared with these. Reock (area / area of the smallest circle around it) is still measured on the drawn cells. Alaska has one district, so nothing is drawn there. The earlier tables are in the git history.

The 44 states with more than one district, all maps measured in the same way on the same borders:

| | Earlier plans (triangulation) | Stored plans | Official maps |
|---|--:|--:|--:|
| Districts in more than one piece | 149 | 0 | not counted, see above |
| Difference from equal population, mean of states / worst state | 0.08% / 0.20% | 0.08% / 0.10% | not comparable |
| Mean Polsby-Popper | 0.29 | 0.40 | 0.26 |
| District borders | 93,999 km | 65,095 km | 103,767 km |
| Split counties | 866 | 257 | 401 |

Official maps are drawn from census blocks, which are smaller than block groups, and must meet rules that this solver does
not know, such as the Voting Rights Act and state law. The table shows what the measures give. It does not say that one map
is lawful or right.

| State | Seats | Block groups | Max \|dev\| % | Mean Polsby-Popper | Mean Reock | Counties split | Contiguous | District borders km |
|---|--:|--:|--:|--:|--:|--:|:-:|--:|
| AL | 7 | 3,925 | 0.097 | 0.390 | 0.487 | 5 | yes | 1,749 |
| AK | 1 | 504 | 0.000 | 0.011 | 0.146 | 0 | yes | 0 |
| AZ | 9 | 4,773 | 0.099 | 0.458 | 0.480 | 4 | yes | 1,862 |
| AR | 4 | 2,294 | 0.079 | 0.392 | 0.512 | 2 | yes | 1,035 |
| CA | 52 | 25,607 | 0.100 | 0.410 | 0.471 | 25 | yes | 6,503 |
| CO | 8 | 4,058 | 0.098 | 0.485 | 0.482 | 7 | yes | 1,577 |
| CT | 5 | 2,716 | 0.100 | 0.405 | 0.456 | 3 | yes | 335 |
| DE | 1 | 706 | 0.000 | 0.346 | 0.258 | 0 | yes | 0 |
| FL | 28 | 13,388 | 0.097 | 0.409 | 0.443 | 20 | yes | 3,107 |
| GA | 14 | 7,446 | 0.099 | 0.405 | 0.481 | 10 | yes | 2,476 |
| HI | 2 | 1,083 | 0.031 | 0.144 | 0.090 | 1 | yes | 23 |
| ID | 2 | 1,284 | 0.026 | 0.304 | 0.345 | 0 | yes | 674 |
| IL | 17 | 9,898 | 0.095 | 0.487 | 0.503 | 8 | yes | 2,082 |
| IN | 9 | 5,290 | 0.096 | 0.478 | 0.461 | 6 | yes | 1,503 |
| IA | 4 | 2,703 | 0.083 | 0.520 | 0.513 | 1 | yes | 952 |
| KS | 4 | 2,461 | 0.077 | 0.605 | 0.542 | 2 | yes | 771 |
| KY | 6 | 3,581 | 0.078 | 0.376 | 0.506 | 4 | yes | 1,106 |
| LA | 6 | 4,294 | 0.100 | 0.253 | 0.410 | 4 | yes | 1,342 |
| ME | 2 | 1,184 | 0.086 | 0.119 | 0.486 | 1 | yes | 255 |
| MD | 8 | 4,079 | 0.085 | 0.306 | 0.437 | 4 | yes | 448 |
| MA | 9 | 5,116 | 0.099 | 0.318 | 0.480 | 8 | yes | 565 |
| MI | 13 | 8,386 | 0.096 | 0.476 | 0.461 | 7 | yes | 1,596 |
| MN | 8 | 4,706 | 0.080 | 0.442 | 0.489 | 4 | yes | 1,422 |
| MS | 4 | 2,445 | 0.064 | 0.345 | 0.455 | 3 | yes | 912 |
| MO | 8 | 5,031 | 0.096 | 0.450 | 0.490 | 5 | yes | 1,673 |
| MT | 2 | 900 | 0.019 | 0.446 | 0.500 | 1 | yes | 734 |
| NE | 3 | 1,648 | 0.080 | 0.508 | 0.518 | 2 | yes | 397 |
| NV | 4 | 1,963 | 0.066 | 0.501 | 0.420 | 2 | yes | 804 |
| NH | 2 | 997 | 0.090 | 0.337 | 0.333 | 1 | yes | 159 |
| NJ | 12 | 6,599 | 0.096 | 0.425 | 0.508 | 8 | yes | 759 |
| NM | 3 | 1,614 | 0.081 | 0.505 | 0.460 | 2 | yes | 914 |
| NY | 26 | 16,070 | 0.093 | 0.433 | 0.470 | 15 | yes | 1,908 |
| NC | 14 | 7,111 | 0.099 | 0.432 | 0.518 | 8 | yes | 2,161 |
| ND | 1 | 632 | 0.000 | 0.530 | 0.537 | 0 | yes | 0 |
| OH | 15 | 9,472 | 0.100 | 0.477 | 0.508 | 11 | yes | 2,084 |
| OK | 5 | 3,374 | 0.052 | 0.467 | 0.511 | 2 | yes | 1,100 |
| OR | 6 | 2,970 | 0.084 | 0.446 | 0.528 | 4 | yes | 1,246 |
| PA | 17 | 10,173 | 0.087 | 0.453 | 0.496 | 11 | yes | 2,370 |
| RI | 2 | 792 | 0.083 | 0.199 | 0.237 | 1 | yes | 41 |
| SC | 7 | 3,408 | 0.099 | 0.382 | 0.505 | 4 | yes | 1,389 |
| SD | 1 | 694 | 0.000 | 0.577 | 0.494 | 0 | yes | 0 |
| TN | 9 | 4,562 | 0.090 | 0.383 | 0.440 | 5 | yes | 1,615 |
| TX | 38 | 18,638 | 0.092 | 0.407 | 0.499 | 23 | yes | 7,496 |
| UT | 4 | 2,020 | 0.074 | 0.534 | 0.478 | 3 | yes | 798 |
| VT | 1 | 552 | 0.000 | 0.384 | 0.379 | 0 | yes | 0 |
| VA | 11 | 5,963 | 0.098 | 0.348 | 0.456 | 7 | yes | 1,607 |
| WA | 10 | 5,311 | 0.085 | 0.280 | 0.428 | 7 | yes | 1,885 |
| WV | 2 | 1,639 | 0.045 | 0.254 | 0.524 | 1 | yes | 314 |
| WI | 8 | 4,692 | 0.098 | 0.480 | 0.508 | 5 | yes | 1,346 |
| WY | 1 | 457 | 0.000 | 0.773 | 0.617 | 0 | yes | 0 |

## Research experiments

The `research/` folders and `docs/REDISTRICTING_LITERATURE.md` named here are in the SegmentAnyMesh repository, not in this one.

- `research/redistricting_seeds/`: 30 random starts per state (`--init random`) and 5 for the borderless national solve; seat projections, efficiency gap and compactness spread (`SUMMARY.md`).
- `research/redistricting_leastchange/`: share of people moved from the 2026 maps against compactness gained, all 44 multi-seat states (`README.md`, figure, ranking).
- `research/redistricting_county/`: county-aware solves (county-level transport LP, county cost in the metric) against production on 10 states. Halves county splits at a ~25 % Polsby-Popper cost.
- `docs/REDISTRICTING_LITERATURE.md`: literature survey and what is and is not new here.

## Limitations (read before citing a plan)

- **Granularity.** Block groups average about 1,400 people, so plans are
  balanced to about 0.1%. Congressional plans are held to "as nearly
  equal as practicable" (*Karcher v. Daggett*), which in practice means
  near-zero deviation at **block** level. Refining these plans to blocks
  (PL 94-171 data) is the next step and is not implemented.
- **Voting Rights Act.** Race-blind generation does not check Section 2
  compliance. A neutral plan can still dilute minority voting strength where
  the VRA requires an opportunity district. Treat these plans as a neutral
  baseline, not as a legally sufficient plan.
- **Neutral process does not guarantee proportional outcomes.** Because
  partisans are not spread evenly across a state, compact neutral maps can
  still favour one party (Chen & Rodden 2013). The generator guarantees
  process neutrality; it does not measure outcomes.
- **Other criteria.** Counties are a preference with a fixed price, not a rule. Some
  splits cannot be avoided, because whole counties rarely add up to equal districts.
  Municipalities, communities of interest and VTDs are not modelled.
  The drawn state outlines are 1:10M generalisations, so district polygons are
  for display; the block-group assignment is the plan.
- **Optimality.** Lloyd iteration finds a local optimum of population-weighted
  moment of inertia. `--n-init` keeps the best of several starts, chosen by
  border length and split counties and never by votes. Better plans can exist.

## References

Hess, Weaver, Siegfeldt, Whelan & Zitlau (1965), *Nonpartisan political
redistricting by computer*, Operations Research 13. · Du, Faber & Gunzburger
(1999), *Centroidal Voronoi tessellations*, SIAM Review 41. · Aurenhammer,
Hoffmann & Aronov (1998), *Minkowski-type theorems and least-squares
clustering*, Algorithmica 20. · Cohen-Addad, Klein & Young (2018), *Balanced
centroidal power diagrams for redistricting*, SIGSPATIAL. · Kitagawa, Mérigot
& Thibert (2019), *Convergence of a Newton algorithm for semi-discrete optimal
transport*, JEMS. · Hu & Blake (1999), *An improved diffusion algorithm for
dynamic load balancing*, Parallel Computing. · Karypis & Kumar (1998), *A fast
and high quality multilevel scheme for partitioning irregular graphs* (METIS).
· Chen & Rodden (2013), *Unintentional gerrymandering*, QJPS.
