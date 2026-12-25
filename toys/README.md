# Toys

Built, runnable toys. Serve `site/` locally (`python -m http.server -d site 8000`, then http://localhost:8000).

- **One state, many maps**: run several algorithms on one state, compare their maps and combine them with STAPLE. Here: `site/state/index.html`. Its data: `scripts/build_state_maps.py` and `scripts/build_mesh_demo.py`.
- **The whole US**: today's states with old or new districts, new states, or districts across state lines. Here: `site/regions/index.html`. Its data: `scripts/build_us_districts.py`. First copied from: SegmentAnyMesh `research/redistricting_regions/`.
- **Draw your own**: click a block group and a district grows from it; compare to the official map. Here: `site/draw/index.html`. First copied from: SegmentAnyMesh `research/redistricting_draw/`.
- **State solver** (more settings for one state; holds the solver of "One state, many maps"): Here: `site/fair-lines/index.html`. First copied from: SegmentAnyMesh `research/redistricting_toy/`.
- **Solver package (Python)**: `redistricting/` here. First copied from: SegmentAnyMesh `redistricting/`.

Edit all of these here, not in SegmentAnyMesh (see README, "Site layout").

To put the toys on your own website see [`embed/README.md`](../embed/README.md).
