# redistricting_addons

## In short (for people)

These tools build a **neutral baseline** for every state: 10,000 district maps drawn by computer with no party data, following the method of Moon Duchin and Daryl DeFord's group (ReCom). The toys then show where any map (yours, the solver's, the official one) falls among them, for seats, compactness and county splits. Run `python -m redistricting_addons.batch` to rebuild everything; the results are already in `site/data/ensembles/`. See `docs/PLAN.md` for the bigger picture.

They also add: **true neighbours** (block groups that share a border, from Census boundary files, instead of the site's triangulation) with a report on how much that changes results; a **block-level refinement** that makes districts equal to within one person; and a way to **run the original solver in this fork** without the author's private data folder.

## For AI agents (detailed)

Add-on tools for the redistricting toys. They are additive: they read the same data as the site and change nothing in `redistricting/`, `site/` pages or existing data. They live outside `redistricting/` because `scripts/sync_from_research.py` mirrors that folder from SegmentAnyMesh and deletes files it does not know. `site/data/ensembles/`, `site/data/graphs/`, `site/data/blocks/` and the new files in `tests/` are also outside the sync's reach.

Needs numpy and scipy only (`generate.py` runs the original solver, which also needs shapely). Downloads (Census population file, boundary files, block shapes) are cached in `$REDISTRICTING_CACHE` or `~/.cache/redistricting` and checked against pinned sha256 hashes where noted.

### ensemble.py: a neutral baseline (ReCom)

Samples thousands of valid plans for a state with ReCom (DeFord, Duchin & Solomon 2019, [arXiv:1911.05725](https://arxiv.org/abs/1911.05725)). Each move merges two neighbouring districts, draws a random spanning tree over their block groups and cuts it at an edge where both sides are within the population tolerance. Every plan is contiguous and balanced, and compact plans are favoured without tuning.

```
python -m redistricting_addons.ensemble --state PA
python -m redistricting_addons.ensemble --state PA --county-weight 20 --out site/data/ensembles/PA.county20.json
```

| Option | Default | Meaning |
| --- | --- | --- |
| `--steps` | 20000 | ReCom moves per chain after burn-in |
| `--burn` | 1000 | moves discarded at the start of each chain |
| `--every` | 10 | keep every n-th plan |
| `--tol` | 0.01 | population tolerance (1% of the ideal; block groups cannot reach legal precision) |
| `--county-weight` | 1 | 1 = plain ReCom; above 1 keeps counties whole more (Clelland et al. 2021, [arXiv:2011.06049](https://arxiv.org/abs/2011.06049)) |
| `--chains` | 2 | chain 1 starts from the solver's plan, chain 2 from a random spanning-tree plan |

Input: `site/data/<ST>.json`. Output: `site/data/ensembles/<ST>.json` (about 5 kB), summaries only:

- `elections.<name>.seats_d_histogram`: how many sampled plans give Democrats each seat count (two-party; a seat = more D than R votes);
- `elections.<name>.sorted_d_share_quantiles`: for each district rank (least to most Democratic), the 5/25/50/75/95% Democratic share;
- `cut_edges`, `county_splits`, `max_dev_pct`: quantiles over the sample;
- `log_spanning_trees`: quantiles of the spanning-tree score, the natural log of each district's number of spanning trees (Kirchhoff's matrix-tree theorem) summed over districts. Compact districts have far more spanning trees, so higher = more compact (Procaccia & Tucker-Foltz 2021). A district in pieces is counted piece by piece. `--no-trees` skips it;
- `chain_agreement`: how far the two chains' seat histograms (total variation) and median district shares differ. Small numbers mean the sample is reliable;
- `reference.solver`, `reference.official`: each existing plan's numbers and the share of sampled plans at or below it.

Cut edges are counted on the site's block-group graph (a Delaunay triangulation of centre points), not on true shared borders. The official plan is assigned to block groups by centre point, so its population deviation here is larger than the real one.

Tests: `python tests/test_ensemble.py` (or `pytest tests/test_ensemble.py`).

### batch.py: every state

`python -m redistricting_addons.batch` builds both variants for every state in parallel (`--workers 12`), re-running a state with twice the moves when its two chains disagree, and records the outcome in `site/data/ensembles/index.json`. `--from-index` re-runs each state at the move count and seed that passed before, so the chains (and every existing number) are reproduced exactly; use it after adding a statistic.

### regions_votes.py: votes for Re-draw the states

`python -m redistricting_addons.regions_votes` writes `site/data/ensembles/regions_votes.json`: presidential votes for each of the 435 districts the regions page draws. Each block group in `site/data/national.json` is placed on the page's own district raster (nearest district for points on water), because the page's districts differ slightly from the borderless plan in `national.json`.

### Pages

`site/addons/ensemble-panel.js` (Draw, Fair Lines) and `site/addons/regions-sampler.js` (Re-draw the states) read these files. Each page loads its add-on with one `<script>` line; Fair Lines also publishes its state with one line (`window.__RD_PAGE`). The panel computes the spanning-tree score for the maps on the page in the browser (reverse Cuthill-McKee order and envelope Cholesky, about 50-90 ms a map); it matches the Python values to 0.01. A second switch picks the neighbour graph ("Site neighbours" or "Census borders"); with Census borders the panel loads `<ST>[.county20].census.json` and `data/graphs/<ST>.json` and computes cut edges and the spanning-tree score of the page's maps on that graph (checked: Pennsylvania's official plan, 1,467 cut edges, score 14,086, as in Python).

### cenpop.py and generate.py: run the original solver here

`redistricting.data` reads `research/redistricting_2020/CenPop2020_Mean_BG.txt` (only in the private SegmentAnyMesh repo) and pins its hash. `cenpop.py` downloads the official census.gov file (same 242,335 rows and populations, different bytes; sha256 `e4a7ebbf…`) and `cenpop.geoids(fips)` gives each site unit's GEOID (the site lists units in this file's order; checked by population and position). `python -m redistricting_addons.generate <solver options>` runs `redistricting.cli.main` with `--cenpop <official file>` added only when the private copy is missing and `--pop-year` is 2020. `tests/conftest.py` does the same for the original tests. `pyproject.toml` makes `pip install -e ".[districts]"` / `".[test]"` work.

### graphs.py: true neighbours from Census borders

`python -m redistricting_addons.graphs` writes `site/data/graphs/<ST>.json` from `cb_2020_us_bg_500k` (Census cartographic boundary file, shoreline-clipped, sha256 pinned): rook adjacency by exact matching of shared boundary segments, `border_km` per edge, and `water_links` joining land components (islands, peninsulas across water) to their nearest unit, recorded separately. Units without a polygon have zero population. Use with `ensemble.py --graph census` (add `--no-water-links` to leave the links out; states with islands then cannot be sampled) or `batch.py --variants plain-census county20-census` (files `<ST>.census.json`, `<ST>.county20.census.json`). When the solver's plan is not contiguous on the chosen graph, chain 1 starts from a random spanning-tree plan instead (recorded in `chains`). Census-graph ensembles: 99 of 100 pass the two-chain check; California county-weighted (`CA.county20.census.json`) does not (seat TV 0.110, median share diff 0.039 after 312,000 moves per chain) and is kept, marked `passed: false` in `index.json`, so the panel warns on it. Its chains agree on median seats (44/45/40), so the sensitivity row is indicative; a longer run or more chains would settle it.

### graph_report.py: does the neighbour graph change the results?

`python -m redistricting_addons.graph_report` compares the site-graph and Census-graph ensembles per state: seat-histogram total variation per election, median seats, the official plan's place on each graph, median county splits, contiguity of the solver's and official plans on each graph, and graph facts. Writes `docs/GRAPH_SENSITIVITY.md` and `site/data/ensembles/graph_sensitivity.json`.

### blocks.py: within one person, at census-block level

`python -m redistricting_addons.blocks --state PA [--plan solver|official]` downloads TIGER/Line `tl_2020_<FIPS>_tabblock20` (block shapes with `POP20`), builds rook block adjacency (hashed segment keys; water blocks are ordinary nodes; islands joined by recorded water links), gives each block its block group's district, repairs districts that are in pieces (smaller pieces join the neighbour sharing most edges), then balances: one hop at a time from the largest surplus toward the nearest deficit, moving border blocks largest first without overshooting and never disconnecting a district, with a final step that swaps one border block each way for an exact net amount. Stops when the largest and smallest districts differ by at most one person. Writes `site/data/blocks/<ST>.<plan>.json` (report) and `<ST>.<plan>.bef.csv.gz` (block GEOID, district 1..k). Pilots committed: PA (336,985 blocks; from 1,265 people apart and 24 pieces to 1 person apart and 17 pieces; 530 blocks / 20,618 people changed; about 50 s), RI and NH (2 blocks each).

### sci.py: social ties kept together (Social Connectedness Index)

`python -m redistricting_addons.sci` downloads Meta's county-to-county Social Connectedness Index (`us_counties.csv` from the Humanitarian Data Exchange, 2026 snapshot, 245 MB, sha256 pinned, cached, never committed) and writes `site/data/sci/<ST>.json`: for each pair of the state's counties the raw SCI and a distance-adjusted SCI (SCI divided by what one national fit, log SCI = a + b log km over 10.2 million county pairs, predicts from the distance between population centres). The score of a plan is the share of cross-county friendship weight (SCI × both counties' populations) whose two counties' people share a district, split counties counting fractionally (`sci.ties_kept`). `ensemble.load_state` loads the file when present, so every sampled and reference plan gets `sci_ties_kept: {raw, adjusted}`; `load_state(..., sci=False)` leaves it out. It adds statistics only: the chains are unchanged, so `batch --from-index` reproduces every existing number. The panel shows a "Social ties kept together" section (distance-adjusted first, raw in brackets) with the page's maps placed among the neutral plans; the browser computation matches Python. Connecticut is skipped (the SCI uses its 2022 planning regions; the site uses its 2020 counties); a few tiny counties absent from the SCI for privacy are listed in each file. SCI follows migration, party and race, so the panel calls it a lens, not a neutral rule.

### sci_states.py: fifty states drawn by social connectedness

`python -m redistricting_addons.sci_states [--bursts 8000] [--variants free.raw free.adjusted capitals.raw capitals.adjusted]` redraws the country as 50 contiguous states of equal population (within 1%) that keep as many cross-county friendships inside one state as it can find. Units are counties, with counties above 100,000 people split into census tracts (67,503 units; 50 states plus DC, Puerto Rico left out). Adjacency: the per-state Census border graphs plus block-group borders across state lines; Alaska is joined to Washington and Hawaii to the nearest lower-48 unit by recorded water links. `free` lets states form anywhere (start: recursive random spanning-tree split); `capitals` keeps each of today's 50 capitals in its own state (start: the free split, then balanced ReCom moves pass surplus capitals toward states without one, `fix_capitals`). Both are then optimised by short bursts of ReCom moves with spanning trees that favour strongly tied edges (Cannon et al. 2023). Score = share of cross-county friendship weight inside one state (own-county pairs left out), raw or distance-adjusted; each output also scores today's 50 states (DC with Maryland) and neutral equal-population states drawn without the SCI. Writes `site/data/sci_states/<variant>.json` (states with unit GEOIDs) and `docs/sci_states/<variant>.png`. The unit graph is cached in the download cache, not committed.

### sci_districts.py: districts drawn to keep social ties together

`python -m redistricting_addons.sci_districts [--bursts 3000] [--workers 10]` draws, for each multi-district state with SCI data, the congressional map that keeps the most cross-county friendship weight inside districts (short bursts of plain ReCom from the solver's plan, 1% tolerance; distance-adjusted and raw objectives), and places it among the neutral ensembles: Democratic seats per election, cut edges, county splits, ties kept. Writes `site/data/sci/districts/<ST>.<objective>.json` (with the plan) and `docs/SCI_DISTRICTS.md`.

Friendship compactness: `--variants free.compact capitals.compact` score each state by its *cohesion*, the share of its people's friendship weight (raw SCI, pairs within one county included) that stays inside the state, and maximise the mean over states while every cut unit edge above today's state lines (2,491) costs 100 / 2,491 points. Each output records per-state cohesion, the mean and minimum, and its cut edges.

### samples.py: today's map, a neutral map and a social-ties map side by side

`python -m redistricting_addons.samples [--states PA NC TX WI] [--fifty free.compact]` writes `docs/samples/<ST>.png` (official map, a neutral county-weighted ReCom map from the ensemble chain, and the compact social-ties map, districts filled by 2020 Democratic share with outlines, seat counts for 2016/2020/2024 in the titles) and `docs/samples/states.png` (today's 50 states, a neutral equal-population ReCom sample, and the chosen social-ties variant, with the number of states voting Democratic in 2020).

### sci_grow.py: no corner touching, stronger compactness, states grown from today's capitals

`python -m redistricting_addons.sci_grow [--variants grown grown.strong free.strong] [--frac 0.05] [--floor 0.5] [--cap 0.85] [--bursts 3000]` adds three things to `sci_states` without changing it. **No corner touching:** each unit edge gets its shared border length in km (block-group borders summed, cached); an edge is kept only when it is at least `--frac` of the shorter land perimeter of its two units (water links kept; dropped edges are put back only where needed to keep the country connected), so states cannot hang together by a corner or a sliver (13,405 of 184,496 unit edges dropped). **Stronger compactness** (`StrongChain`): border measured in km over every unit edge, a soft cap (100 / cap points per km over it), and the least cohesive state's cohesion added with weight `--floor`. **Grown from capitals** (`grow`): each of today's capitals keeps its state's 2020 population (DC with Maryland) and, from one shared priority queue, takes the neighbouring unit whose county is most tied to the capital's county (raw SCI; ties by distance) while it stays within 1% over its target; leftovers join the bordering state whose capital they are most tied to; `balance_targets` re-splits neighbouring pairs between their capitals until every state is within 1% of its own target. `grown.strong` then smooths borders (capitals fixed, cap = today's border km); `free.strong` is the equal-population version with cap 0.85 × today's km; `capitals.strong` (today's capitals, equal populations, from the weighted capital Voronoi, smooth splits) is kept as an option but not committed: it cannot beat `capitals.compact` (63,000 km of border after 500 bursts), because equal populations force strips between clustered capitals. Writes `site/data/sci_states/<variant>.json` (plus `border_km`, per-state `target`), `docs/sci_states/<variant>.png` and `docs/SCI_GROW.md`. `samples --grown` writes `docs/samples/states_grown.png` (today's states beside the three, coloured by 2020 vote).

`python -m redistricting_addons.samples --states --fifty "" --techniques GA OH FL MI AZ IL` (added option) writes `docs/samples/<ST>.techniques.png`: one state drawn six ways (official, the Fair Lines solver, neutral ReCom plain and county-weighted after 3,000 moves from the solver plan, social ties distance-adjusted with and without the compactness cap), districts filled by 2020 Democratic share, seats for 2016/2020/2024 in each title.

### sci_states_page.py and site/sci-states/: the 50-state maps as a page

`python -m redistricting_addons.sci_states_page` writes `site/data/sci_states/shapes/<version>.json` (each state's outline, simplified and projected with Alaska and Hawaii as insets, and its facts: population, target, capital, friendship cohesion, 2020 vote, today's states it draws from) for today's states and every saved version, plus `index.json`. `site/sci-states/index.html` draws them: pick a version, colour by state, 2020 vote or cohesion, overlay today's state lines, click a state (map or table) for its details; `?v=<version>` links to one version. Needs shapely.

### sci_zcta.py and site/addons/sci-slider.js: ZIP-code friendship ties

`python -m redistricting_addons.sci_zcta [--bursts 3000] [--workers 8]` reads Meta's ZIP-code (ZCTA) Social Connectedness file (HDX `us_zcta.zip`, 1.95 GB from Google Drive, ten CSV shards, 9.4 GB, cached; read in parallel with a numpy parser, 408 million rows in about a minute, 12.9 million same-state pairs kept), places each block group in its ZCTA (population centre in the Census `cb_2020_us_zcta520_500k` polygon, nearest when in none), and writes `site/data/sci/zcta/<ST>.json`: ZCTA codes, each site unit's ZCTA and, per site graph edge, the rank (0-255) of the friendship tie between the endpoints' ZCTAs (raw, and beyond what distance predicts). It then draws, per state, a compact district map that keeps the most cross-ZCTA friendship weight inside districts (short bursts of ReCom from the solver plan, cut edges at most the county-weighted neutral median): `site/data/sci/districts/<ST>.zcta.json` and `docs/SCI_ZCTA.md`. The Draw toy gets a "friendship ties" slider (`site/addons/sci-slider.js`, loaded by the ensemble panel): it lengthens the weakest quarter of links (by tie rank) by up to 1 + λ, so the solver prefers to draw lines there; in North Carolina, λ = 0.25 moves the solver's lines onto weaker ties (average tie rank of cut links 138 → 122) for about a quarter more border.

### sci_census.py: social-ties maps on real borders

In short: the social-ties maps were drawn on the site's neighbour links (partly guessed from block-group centres), so some districts are in pieces on real borders. This redraws both on the Census shared-border graph and checks every district is one piece.

`python -m redistricting_addons.sci_census [--workers 5] [--bursts 3000]` calls `sci_districts.optimise(..., compact=True, graph="census")` and `sci_zcta.optimise((st, bursts, burst, seed, True, "census"))` (new optional `graph` argument in both; default `"site"` unchanged): Census graph with water links, start `ensemble.tree_seed(seed=1)`, cap = median cut edges of `<ST>.county20.census.json`. Writes `site/data/sci/districts/<ST>.adjusted.compact.census.json`, `<ST>.zcta.census.json` and `docs/SCI_CENSUS.md`. `tests/test_sci_census.py` checks every such file is one piece per district and within 1%.

### The maps remade with ZIP-code areas

Every county-based district map now has a ZIP-code version. `python -m redistricting_addons.batch --variants zip20` samples neutral maps that keep ZIP-code areas (ZCTAs) whole instead of counties (`Graph.zcta`, an added optional field: when set, ReCom's weight applies inside ZIP areas, and plans also record `zip_splits`); the panel offers them as "ZIP areas kept whole". `python -m redistricting_addons.sci_zcta --skip-read --free` adds social-ties-by-ZIP maps without a shape limit (`<ST>.zcta.free.json`). `python -m redistricting_addons.samples --techniques-zip ...` draws the six ways with ZIP versions (`docs/samples/<ST>.techniques.zip.png`). `sci_zcta.zip_report()` writes `docs/ZIP_MAPS.md`. The 50-state maps stay at county level.

### geo_layers.py and site/addons/geo-sliders.js: following the land and its communities

In short: district lines can follow mountains, river basins, big rivers, drive times, towns and school districts, in the Draw toy (six sliders) and in four new neutral ensembles.

`python -m redistricting_addons.geo_layers [--states ..] [--workers 5]` builds, for every state with 2+ districts, what each link between neighbouring block groups crosses: the ridge climb (USGS 3DEP elevation via AWS Terrain Tiles), the 8- and 10-digit USGS watersheds of each end (WBD map service), the largest river (USGS 1:1,000,000 streams, Strahler order 4+) and lake it crosses, the drive time between the two population centres (every county's Census TIGER 2020 roads, speeds by road class, Dijkstra), and each block group's town (incorporated place, else county subdivision with a government) and school district (Census 2020 Block Assignment Files). Output: `site/data/layers/geo/<ST>.json` (per-edge and per-unit values), `<ST>.shapes.json` (outlines for display) and `<ST>.relief.png` (shaded relief). The Draw toy gets a "Geography & communities" group (`site/addons/geo-sliders.js`, loaded by the ensemble panel): a slider and a draw-on-map box per layer, using the page's own penalty mechanism. `python -m redistricting_addons.batch --variants nature20 huc20 town20 school20` samples neutral maps that follow rivers & ridges or keep river basins, towns or school districts whole (`geo_layers.attach`, using the added `Graph.keep_edges` / `keep_groups`; every plan also records `town_splits`, `school_splits`, `huc8_splits` and `natural_cut_edges`). `--report` writes `docs/GEO_LAYERS.md`; `samples.py --techniques-geo ST ..` draws `docs/samples/<ST>.techniques.geo.png`.

### plans_census.py, batch.py --maps and audit_maps.py: every stored map usable

In short: the official and Fair Lines maps get usable copies on real borders, every neutral ensemble on real borders now keeps a typical map and its chains' final maps, and one command checks that every stored map has each district in one piece and within 1%.

- `python -m redistricting_addons.plans_census [--states ..] [--workers 5]`: `make_contiguous` (stray pieces to the neighbour with most shared links), `balance` (contiguity-keeping single-unit moves to 0.9%), and only if that gets stuck `resplit_pairs` (merge the worst district with the neighbour whose combined population is closest to two ideal districts, re-split by a balanced spanning-tree cut; added for California's official map). Writes `site/data/plans/<ST>.<official|solver>.census.json` (labels, pieces and deviation before/after, units changed, `resplit_pairs` when used).
- `python -m redistricting_addons.batch --variants <v> --maps`: `ensemble.run(..., keep_maps=True)` keeps candidate plans while sampling and each chain's final plan; `typical_and_final` picks the candidate nearest the median 2020 Democratic seats, then cut edges and sorted vote shares. Written to `site/data/ensembles/maps/<ensemble file name>` (`typical`, `final`, `typical_stats`). New variants `zip20-census`, `town20-census`, `school20-census`, `nature20-census`, `huc20-census` run the same schemes on the Census graph (files `<ST>.<scheme>.census.json`). `--from-index` re-runs at the move count and seed that passed before.
- `python -m redistricting_addons.audit_maps [--tol 0.0101]`: checks `site/data/plans/*.census.json`, `site/data/sci/districts/*.census.json` and every map in `site/data/ensembles/maps/` on `load_state(graph="census")`; writes `docs/MAP_AUDIT.md`, exits 1 on any failure. `tests/test_plans_census.py` covers the fix steps on grids and every stored map.

### consensus.py: one map agreed by all neutral maps (STAPLE)

In short: takes every stored computer-drawn map for a state (no official maps), lines up their district numbers, lets each block group go where most maps put it (maps that agree more get more say), then makes it one piece per district within 1% and tidies it. `python -m redistricting_addons.consensus [--states ..] [--workers N] [--with solver sci] [--vote]`.

For AI agents: see the module docstring. Inputs `site/data/ensembles/maps/<ST><suffix>.json` for `SCHEMES` (typical + finals; equal total weight per scheme). `align` = Hungarian on shared population; `staple` = multi-label EM (confusion matrix per map, population-weighted, log space), started from the weighted vote and iterated with re-alignment. Repair (run from two starts, the vote and `priced_vote`, keeping the usable one with more agreement): `seed_empty`, `make_contiguous`, `balance_by_vote`, `flow_balance` if still above 0.9%, up to 6 rounds of `resplit_pairs` + `balance_by_vote`, else `fallback_from` (best-accuracy input map; unused as of 2026-12-03). Then `polish` (3000 merge-and-resplit steps on co-vote-weighted spanning trees, accepted only when agreement rises). Output `site/data/consensus/<ST>.staple.census.json` (`labels`, per-unit `agree`, `inputs` with STAPLE accuracy, seats, deviation, repair counts). Checked by `audit_maps` (source `consensus`) and `tests/test_consensus.py`.

### legislative.py: state-senate pilot (neutral maps + consensus)

In short: draws neutral maps for five state senates (PA, MI, WI, CO, NC) with the same seven schemes, then one consensus senate map per state. `python -m redistricting_addons.legislative [--states ..] [--workers N] [--steps N] [--redo] [--consensus-only]`.

For AI agents: see the module docstring. `job` = `batch.job` with `g.k` = `SENATE[st]` and `g.plans = {}` (tree-seeded starts, no congressional references). Output `site/data/legislative/senate/ensembles/<ST><suffix>.json` (+ `maps/`, `index.json` with chain agreement) and `.../consensus/<ST>.staple.census.json`. Checked by `audit_maps.audit_legislative` and `tests/test_legislative.py`.

### compare_official.py: official maps vs the consensus

In short: lines each enacted congressional map up with the consensus and scores how much the neutral maps agree with it, ranked against the neutral maps themselves. `python -m redistricting_addons.compare_official [--states ..]`.

For AI agents: see the module docstring. Output `site/data/consensus_compare/<ST>.json`, `docs/OFFICIAL_VS_CONSENSUS.md`. Test: `tests/test_compare_official.py`.

### Save-and-resume for long ensemble runs (added 2026-12-05)

In short: a long ReCom run can save its progress every 30 minutes and pick up where it stopped after a restart, with exactly the same result as if it had never stopped. Off unless asked for.

For AI agents: `ensemble.run(..., checkpoint=folder, checkpoint_every=seconds)` -> `_run_checkpointed` (`_Checkpoint`: `state.pkl` written atomically with chain, move, labels, `rng.bit_generator.state`, chain metadata, finals, stored-map candidates; `samples_<c>.pkl.gz` appended gzip members, truncated to the saved count on resume). Settings are part of the saved state; resuming with other settings raises. The caller deletes the folder after writing its result. `recom_chain(rng=)` and `batch.job(checkpoint=)` added. Test: `tests/test_checkpoint.py`.
