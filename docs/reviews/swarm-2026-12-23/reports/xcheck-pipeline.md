# Cross-check of agent `pipeline`: eight branches (reviewer: agent `reviewer`)
Every diff read against development d6d7249. Ran in scratch exports; nothing pushed. "Old" = new test file on development's source. Suite = `python -m pytest tests -q`, network blocked, Census and outline files in cache. Exit codes given only where captured; own-test and suite runs were piped, counts only.

| Branch | sha | Verdict | Own tests | Old | Suite |
|---|---|---|---|---|---|
| fix/census-download-fallback | e81c3d9 | APPROVE, note 1 | 9 passed | 1 failed, 8 errors | 29 passed, 0 failed |
| fix/outline-stray-lines | 2cf94e7 | APPROVE | 6 passed | 6 failed, stated reason (GeometryCollection) | 25 passed, 1 known red |
| fix/antimeridian-geojson | 021ba56 | APPROVE | 4 passed | 3 failed, stated reason (longitude -182) | 23 passed, 1 known red |
| fix/mesh-keeps-every-unit | b8d4448 | APPROVE | 8 passed | 8 failed, stated reasons (6 QhullError, 2 graph not connected) | 27 passed, 1 known red |
| fix/reread-changed-population | 3de8f7a | **CHANGES (low)**, note 2 | 4 passed | 3 failed, stated reason (old population) | 23 passed, 1 known red |
| docs/fifty-state-count | c044bcf | APPROVE | none | - | 19 passed, 1 known red |
| docs/method-install-command | fbe054f | APPROVE | none | - | 19 passed, 1 known red |
| test/mesh-plan-cli | 2861bc8 | APPROVE on reading and one run; note 3 | 207 passed, 16.6 s, exit 0, empty cache, network blocked | - | not run |

Known red = `test_default_population_is_2020`, FileNotFoundError, same as development.
1. **Fallback.** Real pin, local server: one changed byte, half file (with and without announced length), empty body, HTML page: all refused, cache left empty; official file accepted. Offline + empty cache: exit 1, message names URL, save path, `--cenpop`. Real download from census.gov: exit 0, sha256 e4a7ebbf... = pin. Two small points, not blocking: (a) old-code failures are AttributeError in fixture (`tests/test_data_census_fallback.py:53-54`), not the stated FileNotFoundError; with `raising=False` there and at line 103: 7 failed, 2 passed, download tests then fail with FileNotFoundError. The existing known-red test does prove the stated bug. (b) damaged file at the save path + offline: message says "save that file as" that same path, never says the file there is wrong.
2. **Reread: new hang.** `mkfifo p; cat CenPop2020_Mean_BG.txt > p & python -m redistricting --state DE RI --no-render --cenpop p`: development exit 0; branch prints DE, then hangs (killed at 25 s, exit 124; seen twice). Cause `redistricting/data.py:264-265`: a named pipe's modification time changes once read, so the drained pipe is opened again. `<(...)` and `/dev/stdin` still work. Fix: use time and size only for regular files. Stated bug itself fixed: 2,000 fast rewrites, stale reads 1,999 before, 0 after.
3. **Tests.** Checks recompute with networkx, shapely, written files; no order, clock or network dependence seen on reading. One mirror: picture size in `test_render_grid_writes_one_picture_for_any_number_of_plans`. Planted-fault sweep NOT done (budget hold), so pipeline's "24 faults caught" is unconfirmed.

**50 states, official file, each mesh fix and all eight merged (merges clean):** labels, edges, bridges, triangles, `assignment.csv`, fort.14 identical to development in 50 of 50. Development equals `site/data`: 239,209 units, 711,039 edges, 0 mismatches. Only `districts.geojson` of DE, OR (outline) and AK (antimeridian) change.
**Alaska:** valid, 137 parts before and after, area equal to 1e-15, longitudes -179.14 to 179.77; also valid without overlap at 5 districts.
**Delaware row right:** own TopoJSON decode and projection, no package code: 0.380537 (0.381); with stray line 0.375670 (old 0.376). Oregon stays 0.515.
**"50 states, not DC" true for site too:** 50 state files, no DC.json, `us.json` and `national.json` list 50 states; corrected sizes match (21.0 MB). No party-leaning wording in any of the eight.
**Not checked:** planted faults; merged full suite; that `research/` paths exist in SegmentAnyMesh (private); parallel first runs sharing one cache; other package versions than installed (the new install command did work in a clean virtual environment, exit 0).
