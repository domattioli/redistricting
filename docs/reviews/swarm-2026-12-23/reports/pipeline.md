# Report: agent `pipeline` (mesh, data, plan, cli, render)

Default 2020 run works again; 5 bug fixes, 2 doc fixes, 207 new tests. All on own branches off `d6d7249`, pushed. No PR.
"Before" = same new test file against development's code. On every branch except the first, the full suite still has the one known red test (`test_default_population_is_2020`).

## Branches
1. `fix/census-download-fallback` e81c3d9 (synced: data.py, cli.py, docs/METHOD.md; new tests/test_data_census_fallback.py)
   - Repository copy still first. If missing: official census.gov file, own pinned sha256, cached. Wrong hash refused. Offline error names URL, path to save file, `--cenpop`.
   - NEEDS NETWORK on first run, also for `test_default_population_is_2020`. The state outline (npm registry) already needed it.
   - Official file against `site/data`: 239,209 rows, 50 states, 0 population and 0 county mismatches, positions equal to the 10 m rounding. 50 states + DC = 331,449,281.
   - Official file through development's code: all 50 shipped plans, all graph edges and every METHOD.md table row (seats, units, deviation, compactness, splits) reproduced.
   - Before: 2 failed, 8 errors, exit 1. After: `python -m pytest tests -q` from an empty cache, real download: 29 passed, exit 0.
   - `python -m redistricting --state DE PA --fort14`, empty cache: exit 0; DE 1 district, PA 17, max deviation 0.090%, contiguous. Development, `--state DE`: FileNotFoundError, exit 1.
2. `fix/outline-stray-lines` 2cf94e7 (synced: mesh.py, docs/METHOD.md; new tests/test_mesh_outline_lines.py)
   - Defective DE and OR outlines left LineStrings: districts were GeometryCollections, the line counted as perimeter. DE Polsby-Popper 0.376 is really 0.381 (table row corrected). Other 48 outlines byte-identical; DE and OR plans unchanged.
   - Before 6 failed; after 6 passed.
3. `fix/antimeridian-geojson` 021ba56 (synced: mesh.py; new tests/test_mesh_antimeridian_output.py)
   - Alaska `districts.geojson` had longitudes down to -187.54. Now cut and shifted into [-180, 180]; bounds equal the source outline. HI and WA files byte-identical. fort.14 left continuous on purpose (triangles).
   - Before 3 failed, 1 passed; after 4 passed.
4. `fix/mesh-keeps-every-unit` b8d4448 (synced: mesh.py; new tests/test_mesh_degenerate_units.py). LOW: synthetic input only.
   - Units on one line crashed Qhull; units within rounding of each other became isolated nodes. No real state triggers it (closest pair 6 m); 711,039 edges of 50 states still equal `site/data`.
   - Before 8 failed; after 8 passed.
5. `fix/reread-changed-population` 3de8f7a (synced: data.py; new tests/test_data_reread_cenpop.py). LOW: library use only.
   - `load_units` returned old populations after the file changed within one process.
   - Before 3 failed, 1 passed; after 4 passed.
6. `docs/fifty-state-count` c044bcf (not synced: STATUS.md, README.md, embed/README.md, embed/manifest.json)
   - "50 states plus DC" and "51 files" are false: 50 in Python, 50 state files, `state_by_abbr("DC")` raises KeyError. `us.json` had been counted. Four sizes corrected by 0.1 MB.
7. `docs/method-install-command` fbe054f (synced: docs/METHOD.md)
   - `pip install -e ".[districts]"` fails (no pyproject.toml or setup.py). Replaced with the four dependencies; note that `research/` paths are in SegmentAnyMesh.
8. `test/mesh-plan-cli` 2861bc8 (6 new test files, no source change)
   - 207 passed in 14 s on development as is; earlier 206-test version also passed with proxy blocked and no cache. Full suite there: 226 passed, 1 failed (the known one), exit 1.
   - Independent checks: networkx spanning tree over all unit pairs, seats recomputed from populations (Huntington-Hill), Snyder's printed projection value, recount from written files, pixels of the PNG. 24 hand-made code faults: 22 caught at first, tests strengthened, the other 2 then caught.

All 8 merged locally in that order without conflict (not pushed): 258 passed, exit 0; DE, OR, AK runs exit 0.

## Leads refuted or harmless
- `_dedupe` misses pairs under 1 m in different rounding cells: true, harmless. Delaunay handles them down to about 1e-9 km; file precision is about 1e-4 km.
- Straight projected outline edges instead of parallels: at most 0.08% of area, no unit changes side.

## Found, not fixed
- metrics.py (agent solver): Reock 0.65% too high; the bounding "circle" is a 32-sided polygon. Disc scores 1.0065, square 0.6407 instead of 0.6366. `pi * shapely.minimum_bounding_radius(g)**2` would fix it; Reock column shifts in the third decimal. My message to solver was not delivered (not reachable).
- solver.py (agent solver): `n_init=0` with k > 1 raises TypeError; the CLI accepts `--n-init 0`.
- `unit_cells`: GEOS can raise TopologyException for units closer than about 1e-8 km. Not reachable at Census precision.
- `_read_cenpop`: a STATEFP padded with spaces gives a false "no block groups" error. No known Census file has that.
- docs/METHOD.md: top image `assets/redistricting_all_states.png` is not in this repo.
- An unknown state on the command line ends in a KeyError traceback, message clear.

## Questions for the operator
- Branches 1 to 5 and 7 edit synced files. Land here, or make the change in SegmentAnyMesh? A re-sync overwrites them. For 7, the old command may be right upstream.
- Is a network download on the first test run acceptable, or commit the 10.6 MB file?

## Not checked
- The repository's own pinned 2020 copy (not here), so "same data" rests on `site/data`. The site and `verify_site.py` (site pages not touched). fort.14 in CHILmesh or ADCIRC. shapely, scipy or numpy versions other than the installed ones.
