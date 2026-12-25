# Redistricting

(better name TBD)

Maps are fun, and district maps have a mesh hiding in them.

An engineer who builds a mesh starts with a size function: it says how small the pieces should be in each place. A district map has one too. Equal people means small districts in cities and large ones in the country. This project plays with that link: what else, besides where people live, sets the size and shape of districts, and what can meshing methods do with it?

The toys draw districts and whole new states from Census block groups with meshing and optimal-transport methods. They are for exploring. They do not say how any state should be divided.

## Run locally

No build step, just Python 3:

```
git clone https://github.com/domattioli/redistricting && cd redistricting && python -m http.server -d site 8000
```

Then open http://localhost:8000. The tools are the static pages in `site/` ([site/index.html](site/index.html) is the landing page).

## Embed in your site (see embed/README.md)

`site/` is self-contained and copies as a unit into any static site, under any subpath. Copy it, then link or iframe `fair-lines/`, `draw/`, `regions/`, `mesh/` and `compare/`; or skip the 62 MB of data and point the toys at jsDelivr with `window.REDISTRICTING_DATA_BASE`. Copy-paste iframe snippets, the CSP notes and the three recipes are in [embed/README.md](embed/README.md); a machine-readable description is in [embed/manifest.json](embed/manifest.json).

## Toys

**1. State solver** ([`site/fair-lines/index.html`](site/fair-lines/index.html)). Pick any state and get equal-population, contiguous, compact districts from Census block groups, computed with a balanced centroidal power diagram. A slider morphs the solver map toward the official map and shows how many people change district on the way.

**2. Borderless US** ([`site/fair-lines/index.html`](site/fair-lines/index.html), national view). The same solver run across the whole country: 435 equal-population districts that ignore state lines.

**3. Draw your own** ([`site/draw/index.html`](site/draw/index.html)). Segment-Anything-style drawing: click a block group and a district grows from it. Then hand off with Finish my map, Improve my map or Solve from my seeds, and compare your plan to the official map on a scorecard.

**4. Re-draw the states** ([`site/regions/index.html`](site/regions/index.html)). Press once and get 50 new states with nearly equal people, each in one piece over land or listed water links. Choose 2 to 60 states, add land, compare with the Census regions.

**5. Mesh to map** ([`site/mesh/index.html`](site/mesh/index.html)). Three steps for 44 states: blocks with equal people, blocks joined to districts, borders improved by a search. The study behind it ([docs/mesh-size/result.md](docs/mesh-size/result.md)) found that a mesh as the start gives no better maps on average.

**6. Compare the maps** ([`site/compare/index.html`](site/compare/index.html)). The official map and four computed ones, for one state or all 44: length of the borders, counties split, people who change district, and how far people live from the middle of their district. The numbers come from `scripts/build_compare_data.py`.

## How it works

Block-group adjacency graph from the Census borders, then a start, then Lloyd relaxation with optimal-transport balancing (damped Newton on the power-diagram weights), then contiguity repair, then boundary refinement (Fiduccia-Mattheyses style moves) with a penalty for splitting counties. The state page starts from random centres; the Python package starts from recursive coordinate bisection (RCB). The whole-country solve on the page also starts from RCB, skips the relaxation, and does not look at counties.

## The rules of a solver map

Equal population, contiguous, compact and county-respecting. Contiguous means in one piece over shared borders of block groups, plus listed links across water where land is cut off, such as islands. No party, race or incumbent data enters the solver. Race data may be used to measure finished plans, never to draw or choose them. Voting Rights Act compliance and communities of interest are out of scope.

## Data

2020 Census block groups (population and population-weighted centroids). Election data used today: 2016 and 2020 presidential returns from precinct results disaggregated to blocks, plus 2024 presidential county totals spread over block groups by the 2020 pattern. Planned: 2024 precinct-level, and 2026 when certified. Full provenance is in the toy's `SOURCES.md` (see `toys/README.md`).

## Site layout

`site/` is a static, framework-free prototype site (landing page plus the toys). Layout: `site/fair-lines/`, `site/draw/`, `site/regions/`, `site/mesh/`, `site/compare/` (one `index.html` each), `site/data/` (all shared JSON, about 62 MB: the 50 state files, `graphs/` with the real borders between block groups, `shapes/`, `national.json` at 9.3 MB, `national_borders.json`, `national_counties.json`, `borderless*.json`, `cities.json`, `us.json`, `us_sizefn.json`, `layers/`, `regions/`, `mesh/`, `compare/`) and `site/img/`. Pages read data from `window.REDISTRICTING_DATA_BASE`, else `../data/`; a link cannot change the address. No file is near GitHub's 50 MB warning size, so no Git LFS is used; if a future data file passes it, keep it out of git and fetch it at build time.

This repository is the source of the pages, the data and the solver package: edit them here. They were first copied from the SegmentAnyMesh research repo, and `site/SYNC.json` records the commit of the last copy. The scripts in `scripts/` build the borders, shapes, cities, stored plans and borderless districts; those for the older data files are still in SegmentAnyMesh.

Check the site: `python scripts/verify_site.py` (needs Playwright with Chromium; set `PW_CHROMIUM` to a browser binary if needed). It serves `site/` under the subpath `/projects/redistricting/`, loads every page, runs a PA solve and a draw Finish, checks the `REDISTRICTING_DATA_BASE` override against a second server, checks that a `?data-base=` link has no effect, checks the iframe snippets, and fails on any console error or 404. Python tests: `pytest tests` (needs numpy, scipy, shapely, networkx, matplotlib, and Playwright with Chromium for the pages).

## Links

- Write-up: [TBD]
- STAPLE consensus of map-drawing methods (cores, contested band, enacted map as a held-out rater): [docs/STAPLE.md](docs/STAPLE.md); review of PRs #3/#4: [docs/reviews/PR3_PR4.md](docs/reviews/PR3_PR4.md)
- Origin: research in the SegmentAnyMesh repo (`research/redistricting_*`, `redistricting/`)
