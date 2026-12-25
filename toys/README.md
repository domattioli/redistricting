# Toys

Built, runnable toys. Serve `site/` locally (`python -m http.server -d site 8000`, then http://localhost:8000).

- **State solver and Borderless US**: equal-population, contiguous, compact districts for any state, or all 435 across the country. Here: `site/fair-lines/index.html`. First copied from: SegmentAnyMesh `research/redistricting_toy/`.
- **Draw your own**: click a block group and a district grows from it; compare to the official map. Here: `site/draw/index.html`. First copied from: SegmentAnyMesh `research/redistricting_draw/`.
- **Re-draw the states**: regroup the borderless districts into 2 to 60 new states with nearly equal people. Here: `site/regions/index.html`. First copied from: SegmentAnyMesh `research/redistricting_regions/`.
- **Mesh to map**: blocks with equal people turn into districts in three steps, for 44 states. Here: `site/mesh/index.html`. Its data: `scripts/build_mesh_demo.py`.
- **Compare the maps**: five ways to draw the same districts, in a table with dots, a plot and maps. Here: `site/compare/index.html`. Its data: `scripts/build_compare_data.py`.
- **Solver package (Python)**: `redistricting/` here. First copied from: SegmentAnyMesh `redistricting/`.

Edit all of these here, not in SegmentAnyMesh (see README, "Site layout").

To put the toys on your own website see [`embed/README.md`](../embed/README.md).
