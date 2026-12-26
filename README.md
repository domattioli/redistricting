# Imaginary Maps

District and state maps that do not exist, drawn with meshing methods. Formerly "redistricting".

Maps are fun, and district maps have a mesh hiding in them.

An engineer who builds a mesh starts with a size function: it says how small the pieces should be in each place. A district map has one too. Equal people means small districts in cities and large ones in the country. This project plays with that link: what else, besides where people live, sets the size and shape of districts, and what can meshing methods do with it?

The toys draw districts and whole new states from Census block groups with meshing and optimal-transport methods. They are for exploring. They do not say how any state should be divided.

## Run locally

No build step, just Python 3:

```
git clone https://github.com/domattioli/ImaginaryMaps && cd ImaginaryMaps && python -m http.server -d site 8000
```

Then open http://localhost:8000. The tools are the static pages in `site/` ([site/index.html](site/index.html) is the landing page).

## Embed in your site (see embed/README.md)

`site/` is self-contained and copies as a unit into any static site, under any subpath. Copy it, then link or iframe `play/`, `state/`, `regions/`, `draw/` and `fair-lines/`; or skip the 69.0 MB of data and point the toys at jsDelivr with `window.REDISTRICTING_DATA_BASE`. Copy-paste iframe snippets, the CSP notes and the three recipes are in [embed/README.md](embed/README.md); a machine-readable description is in [embed/manifest.json](embed/manifest.json).

## Toys

The landing page shows two: the whole-US playground and Draw your own. The other pages keep their addresses as older demos.

**The whole US playground** ([`site/play/index.html`](site/play/index.html)). Switch rules on and off (state lines, counties, cities, water, ridges, commuting and friendship ties) and watch the map answer, for the country or one state at a time, next to the real map. Data: `scripts/build_play_graph.py`; plan: [docs/PLAYGROUND.md](docs/PLAYGROUND.md).

**1. One state, many maps** ([`site/state/index.html`](site/state/index.html)). The official map and five computed ones for each of the 44 states with two or more districts: State solver, Short borders, Counties first, Straight cuts and From a mesh. Run an algorithm live, compare the maps, and combine the ones you tick with STAPLE ([docs/STAPLE.md](docs/STAPLE.md)). Data: `scripts/build_state_maps.py`. The study behind the mesh map ([docs/mesh-size/result.md](docs/mesh-size/result.md)) found that a mesh as the start gives no better maps on average.

**2. The whole US** ([`site/regions/index.html`](site/regions/index.html)). Four ways to divide the country: today's states and districts, today's states with new districts, 2 to 60 new states with whole districts inside, and 435 districts that may cross state lines (or have no states at all). Data: `scripts/build_us_districts.py`.

**3. Draw your own** ([`site/draw/index.html`](site/draw/index.html)). Segment-Anything-style drawing: click a block group and a district grows from it. Then hand off with Finish my map, Improve my map or Solve from my seeds, and compare your plan to the official map on a scorecard.

The full **State solver** ([`site/fair-lines/index.html`](site/fair-lines/index.html)) has more settings for one state, a slider toward the official map, and a live solve of 435 districts without state lines. Its solver is also the engine of "One state, many maps", so keep the folder.

## How it works

Block-group adjacency graph from the Census borders, then a start, then Lloyd relaxation with optimal-transport balancing (damped Newton on the power-diagram weights), then contiguity repair, then boundary refinement (Fiduccia-Mattheyses style moves) with a penalty for splitting counties. The state page starts from random centres; the Python package starts from recursive coordinate bisection (RCB). The whole-country solve on the page also starts from RCB, skips the relaxation, and does not look at counties.

## The rules of a solver map

Equal population, contiguous, compact and county-respecting. Contiguous means in one piece over shared borders of block groups, plus listed links across water where land is cut off, such as islands. No party, race or incumbent data enters the solver. Race data may be used to measure finished plans, never to draw or choose them. Voting Rights Act compliance and communities of interest are out of scope.

## Data

2020 Census block groups (population and population-weighted centroids). Election data used today: 2016 and 2020 presidential returns from precinct results disaggregated to blocks, plus 2024 presidential county totals spread over block groups by the 2020 pattern. Planned: 2024 precinct-level, and 2026 when certified. Full provenance is in the toy's `SOURCES.md` (see `toys/README.md`).

## Site layout

`site/` is a static, framework-free prototype site (landing page plus the toys). Layout: `site/state/`, `site/regions/`, `site/draw/`, `site/fair-lines/` (one `index.html` each), `site/data/` (all shared JSON, about 69 MB: the 50 state files, `graphs/` with the real borders between block groups, `shapes/`, `national.json` at 9.3 MB, `national_borders.json`, `national_counties.json`, `borderless*.json`, `cities.json`, `us.json`, `us_sizefn.json`, `layers/`, `regions/`, `mesh/`, `maps/`, `us_districts.json`) and `site/img/`. Pages read data from `window.REDISTRICTING_DATA_BASE`, else `../data/`; a link cannot change the address. No file is near GitHub's 50 MB warning size, so no Git LFS is used; if a future data file passes it, keep it out of git and fetch it at build time.

This repository is the source of the pages, the data and the solver package: edit them here. They were first copied from the SegmentAnyMesh research repo, and `site/SYNC.json` records the commit of the last copy. The scripts in `scripts/` build the borders, shapes, cities, stored plans and borderless districts; those for the older data files are still in SegmentAnyMesh.

Check the site: `python scripts/verify_site.py` (needs Playwright with Chromium; set `PW_CHROMIUM` to a browser binary if needed). It serves `site/` under the subpath `/projects/imaginary-maps/`, loads every page, runs a PA solve and a draw Finish, checks the `REDISTRICTING_DATA_BASE` override against a second server, checks that a `?data-base=` link has no effect, checks the iframe snippets, and fails on any console error or 404. Python tests: `pytest tests` (needs numpy, scipy, shapely, networkx, matplotlib, and Playwright with Chromium for the pages).

## Links

- Write-up: [TBD]
- STAPLE consensus of map-drawing methods (cores, contested band, enacted map as a held-out rater): [docs/STAPLE.md](docs/STAPLE.md); review of PRs #3/#4: [docs/reviews/PR3_PR4.md](docs/reviews/PR3_PR4.md)
- Origin: research in the SegmentAnyMesh repo (`research/redistricting_*`, `redistricting/`)
