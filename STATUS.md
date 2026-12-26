# Status

## Works
- Whole-US playground (`site/play/`): pick a state, switch rules on and off, and see what each one gives and costs against the real map. It and Draw your own are the two demos on the landing page.
- State solver for all 50 states (not DC, which has no voting House seat), 2020 block groups, contiguous plans, runs in about a minute for the whole country.
- Least-change slider against the official 2026 maps.
- Borderless 435-district US plan.
- Draw-your-own prototype: click-to-grow, county-aware selection, Finish / Improve / Solve-from-seeds, scorecard.
- Re-draw the states: 2 to 60 new states with nearly equal people, or with today's sizes, from the borderless districts.
- Optional edge penalties in the draw tool: state lines, rivers and lakes. (Commuting zones were removed: the source states no clear licence.)

## Site
- `site/` is a self-contained static prototype (copy the folder; no hosting service assumed) (landing, whole-US playground, State solver, Draw, Re-draw the states, Mesh to map), first copied from SegmentAnyMesh (last copied commit in `site/SYNC.json`) and now edited here. Smoke-tested with Playwright (`scripts/verify_site.py`): zero console errors, PA solve and draw Finish both run.
- Embedding: `site/` copies as a unit under any subpath; all toys read shared data from `site/data/` by default and from `window.REDISTRICTING_DATA_BASE` when set (for example a jsDelivr URL). See `embed/README.md` and `embed/manifest.json`. The jsDelivr URL could not be fetched from the build sandbox (proxy 403), so only a stand-in CORS server was tested.
- Draw page only ships constraint layers (`site/data/layers/`) for states present in SegmentAnyMesh `layers/`; the "region" datasets (`?region=XX`) ship only for CA, TX and PA (`site/data/regions/`) because the rest are gitignored upstream.

## In progress
- Multi-seed runs for the headline results.
- Election data moving to 2024 precinct-level, then 2026 when certified.
- Migration of code out of SegmentAnyMesh: the pages, data and solver package live here now. The builders of the older data files, the benchmark and the research scripts have not moved yet.

## Known limits
- Block-group resolution gives up to 0.1% worst population deviation in the stored state plans; the legal standard for congressional maps is 0 to 1 person (needs block-level data).
- Compactness in the draw tool is a raster estimate (640 px); compare columns within the tool, not against the Python audit.
- Results are single-seed; multi-seed runs are pending.
- Election data vintage: 2016 and 2020 are sub-county estimates on 2010 geography carried to 2020 block groups; 2024 is a county-level swing applied to the 2020 pattern, not precinct data.
- "Contiguous" counts listed links across water. Of the 435 stored state districts, 126 need at least one, because islands or river banks are cut off on the Census borders; over land alone they are not in one piece.
- Official districts are assigned to block groups by centre point, so the official map looks less equal than it is on these units: 0.5% off on average, up to 2.4% (California), and in 25 of 44 states not in one piece. Checked in Illinois, New Mexico, Colorado and Arizona: the breaks come from the units, not from the official maps.

## Negative result
Density-adapted meshing (a population-size-function triangle mesh partitioned with METIS) did not help: plans were less compact than partitioning the block-group graph directly, in every state tested. Boundary-length edge weighting did help (about +0.07 Polsby-Popper), and it works on the block-group graph without any mesh.

Tested again in 2026 as a planned study on 32 states: a mesh as the *start* of the map gives finished maps no better than METIS on average, and is not faster. See [docs/mesh-size/result.md](docs/mesh-size/result.md).

## Decisions needed
- Final project name.

## Licence
- The code in this repository is Apache-2.0. This includes the `redistricting/` package and the pages that were first written in SegmentAnyMesh: their author licenses these copies under Apache-2.0 (decided 2026-12-25). SegmentAnyMesh itself stays PolyForm Noncommercial 1.0.0.
- Data files carry their own terms: see `site/data/SOURCES.md`. The election arrays are CC BY-SA 4.0 and must not be sold. Today's districts are U.S. Census Bureau files in the public domain.
