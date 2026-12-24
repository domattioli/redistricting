# solver: 3 bugs fixed, 1 test branch, all pushed (base d6d7249)

Known baseline failure `test_redistricting.py::test_default_population_is_2020` (missing Census file) fails on every branch, so full-suite exit = 1 everywhere. No other failure.

## fix/no-empty-districts, ab97819 (synced file)
Files: `redistricting/solver.py` (+22/-2), new `tests/test_solver_no_empty_districts.py`.
Bug: `partition` returns fewer than k districts. Assignment stage starves districts; nothing refills. `rcb` too.
Command line, official Census file: `python -m redistricting --state AK --districts 20 --cenpop <file>`
- before: 11 of 20 districts in assignment.csv, max deviation 127.6 %, contiguous False
- after: 20 of 20, max deviation 2.24 %, contiguous True
site/data, default start: Alaska has empty districts at 21 of the 40 values k=2..41; after: 0. Also WY k=62 (2 empty), VT 150 (1), NH 400 (15). Also 400 units, k=5, one unit with 60 % of people.
Fix: halve most populous district until all k have units, then `refine`; `rcb` leaves each side >= 1 unit per district still to cut.
Own tests: before 10 failed, 1 passed, exit 1. After 11 passed, exit 0. Full suite: 30 passed, 1 known failure.

## fix/contiguity-repair-stalls, 9ee2344 (synced file)
Files: `redistricting/solver.py`, new `tests/test_solver_contiguity_repair.py`.
Bug a: smallest detached piece has no neighbour: same piece picked every round, no other repair. Reproduced through `partition` on a graph with an isolated unit.
Bug b: stops after 200 rounds. 40x40 grid, random labels, 4 districts: 850 pieces in, 520 left. After: 1 piece each (30x30 test).
Reach: neither seen on real states. Site meshes are connected; most detached pieces at congressional size = 1 (CA, TX not counted). Robustness fix, not a wrong published plan.
Own tests: before 3 failed, 1 passed, exit 1. After 4 passed, exit 0. Full suite: 23 passed, 1 known failure.

## fix/reock-true-circle, 196062b (synced file)
Files: `redistricting/metrics.py`, new `tests/test_metrics_reock.py`.
Bug: `shapely.minimum_bounding_circle` is a 32-gon inside the circle. Every Reock 0.65 % too high; disk scores 1.0064, above the maximum 1. Now pi * `minimum_bounding_radius`^2.
Own tests: before 7 failed, exit 1. After 7 passed, exit 0. Full suite: 26 passed, 1 known failure.
Side effect: Mean Reock column in `docs/METHOD.md` is too high, all 50 rows, by up to 0.004 (computed from the factor, plans not re-run). File is synced; not edited.

## test/solver-invariants, 78a5638
New: `tests/test_solver_invariants.py`, `test_solver_assignment.py`, `test_solver_real_states.py`, `test_metrics_plan.py`. 180 tests, 17 s, exit 0 on development as is. Full suite: 199 passed, 1 known failure.
Independent checks: plain-Python recount, networkx contiguity, linear programme for assignment cost, best path cut by enumeration, closed-form shapes, hashes from 3 fresh processes. Real data: 12 states at House seats, 7 at state-senate size.
Mutation check: 26 hand-made faults, 24 caught. One gap closed with a new test. One survives: dropping the first of two `enforce_contiguity` calls (the second one covers it).
Reock is checked to 1 % here; exact check sits with the fix.
New test dependency: networkx (not used elsewhere in the repo). Fix-branch tests do not need it.

## Checks across branches
- Plans at House seats, base against each solver fix, site/data: 37 states under 9,000 block groups x 2 starts, 74/74 same labels; 7 larger states, default start, 7/7 same. Includes CA, TX.
- All 4 branches merged locally (detached, not pushed): no conflict, 221 passed, 1 known failure. Fuzz 374 cases: 0 non-contiguous; 2 with zero-population districts, both k = n with zero-population units, unavoidable.

## Leads refuted
- `_connected_without` on a district already in pieces: 300 runs, never more pieces.
- Balance after the final `enforce_contiguity`: `refine` never disconnects (400 runs), so that call changes nothing on a connected mesh.

## Found, not fixed
- Balance can stall on island and peninsula states at large k: AK k=20 random start 57.7 %, HI k=25 random start 15.7 % (site/data). Every remaining useful single-unit move would disconnect its district. Needs multi-unit moves: design change. `docs/METHOD.md` step 6 "Exact balance to block-group granularity" does not hold there.
- Assignment stops after 10*k steps, before it converges, on Alaska: likely root cause of the starved districts. Refill cures the symptom. Raising the cap would risk changing published plans.
- All-zero population: valid contiguous labels plus divide warnings. No documented behaviour; left.
- `balanced_assign` with one centre: `ValueError: kth(=1) out of bounds (1)`. `partition` never calls it with k=1.
- `kmeans_pp` with zero total population: ValueError. Unused by `partition`.

## Not checked
Browser/JS solver, `plan.py`/`cli.py` beyond the Alaska runs, `lloyd_power` direct calls, 2010 data, other machines or BLAS builds.

## Operator questions
1. Three fixes touch files synced from SegmentAnyMesh. Land here, or upstream first? A re-sync overwrites them.
2. Is networkx acceptable as a test dependency?
3. After the Reock fix lands, regenerate the `docs/METHOD.md` table?
