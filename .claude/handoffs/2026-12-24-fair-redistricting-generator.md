# Handoff: "fair redistricting generator" session (closed 2026-12-24)

Written for the redistricting swarm. Facts only. Items I could not re-check on closing are marked **unsure**. This session ran 2026-12-09/10 for the STAPLE part and earlier for the solver and toys; `development` has moved since, so check paths against the current tree.

## What was built, and where

| Thing | Where | Commits |
| --- | --- | --- |
| Solver: RCB seed, Lloyd + balanced power diagram, contiguity repair, FM boundary refinement; default objective `compact` (minimise shared Voronoi border length), `--objective balance` for the old behaviour | SegmentAnyMesh `redistricting/solver.py`, `tests/test_redistricting.py`; synced copy in this repo `redistricting/` | SegmentAnyMesh `9014f52` and earlier |
| Optional given adjacency graph for the solver (`--graph DIR`, e.g. Census shared borders) | SegmentAnyMesh `redistricting/solver.py` | SegmentAnyMesh `54b5931`, `a996a1e` |
| Toys: Fair Lines, Draw, Re-draw the states; embed packaging | `site/`, `embed/manifest.json`, `embed/README.md`, `scripts/sync_from_research.py`, `scripts/verify_site.py` | this repo, before `a8d8988` |
| `mapstaple`: label fusion of district maps (alignment, weighted vote, multi-label STAPLE with soft posteriors, held-out scoring, stability, calibration, synthetic test, rendering) | `mapstaple/`, `scripts/staple_analysis.py`, `scripts/staple_figures.py`, `tests/test_staple.py` | `3a3edce`, `8b3e40b` |
| Solver maps as STAPLE raters, 44 states, 3 starts, both objectives | `data/staple/<ST>.solver.json` | `8b3e40b` (**unsure** which of the two) |
| STAPLE write-up, 18 figures, all numbers | `docs/STAPLE.md`, `docs/staple/*.png`, `docs/staple/summary.json` | `5936655` |
| Review of PR #3 and PR #4 | `docs/reviews/PR3_PR4.md` | `82fc8f5` |

An older `HANDOFF.md` (`a8d8988`) was later untracked by `1abeb5a`; this file replaces it.

## Mesh and size-function work

- **Population mesh used by the solver:** Delaunay graph of 2020 Census block-group centroids, pruned to the state outline, islands joined with Kruskal bridges. Districts come from partitioning this graph, not from a triangle mesh of the land.
- **Mesh to districts:** recursive coordinate bisection gives seeds; Lloyd iterations with a balanced power diagram set populations; a contiguity repair pass; then FM boundary moves with rollback to the best pass. Population band 0.5%; balance guarantee max(0.1%, starting deviation). Penalties in the compact objective: county lines weight 8, geographic features weight 1.
- **Worked:** weighting edges by shared boundary length (`blen`). 50-state mean Polsby-Popper 0.421 to 0.472, total boundary down 13%, county splits 866 to 782 (measured on the solver's own approximate cells).
- **Failed:** density-adapted meshing, a triangle mesh sized by a population size function and partitioned with METIS. Plans were less compact than partitioning the block-group graph directly in every state tested. Recorded in `STATUS.md` under "Negative result". **Unsure:** the exact size-function formula and which input factors were tried beyond population density; that work was done early in the session and I did not re-read it. Look in SegmentAnyMesh `research/redistricting_*` and `docs/REDISTRICTING.md`. I did not work on the swarm's `feat/mesh-size-function` branch.
- **Constraint factors tried in the Draw toy (edge penalties, not size functions):** state lines, rivers and lakes, USDA ERS commuting zones.
- **Fast engine** (grid index, CG solve, multilevel), about 10 times faster, is not compact-aware and does not emit `blen`.
- **True borders:** on the Census shared-border graph from PR #3, the shipped solver plans are in more than one piece in 29 of 44 multi-district states (stray pieces small, median 0.09% of people). With `--graph`, plans are one piece in all 44; mean Polsby-Popper drops 0.472 to 0.432, county splits 782 to 741.

## Other methods and results

All numbers below are in `docs/staple/summary.json` unless stated. Featured states: PA, NC, TX, WI (full analysis). The 44-state numbers use a cheaper calculation with label alignment held fixed.

- **Raters:** 7 ReCom keep-whole schemes from PR #4's data (plain, counties, ZIP areas, towns, school districts, rivers and ridges, watersheds; 3 maps each), the mesh solver with both objectives, social-ties maps where usable. Enacted map is never a rater. Rater data comes from a checkout of PR #4 (`site/data/ensembles/maps`, `sci/districts`, `graphs`), which is not on `development`.
- **Cores** (at least 90% of method weight on one district): PA 13%, NC 26%, TX 13%, WI 15% of people; median 29% over 44 states (`national.core_vote`).
- **Stability:** worst family removal keeps PA 91%, NC 77%, TX 80%, WI 52% of core population; five random restarts keep 94%, 99%, 86%, 100% on average (`featured.<ST>.stability`).
- **Calibration:** raw STAPLE calls 98 to 99% of people certain; held-out families agree 65 to 70% of the time. Held-out log-likelihood, vote vs raw STAPLE: PA -1.10 / -2.09, NC -0.87 / -1.92, TX -1.27 / -2.37, WI -0.90 / -1.98 (`featured.<ST>.calibration`). Cores are therefore defined from the grouped weighted vote, not from the STAPLE posterior.
- **Enacted map as held-out rater** (agreement with consensus; share of method maps scoring lower): NC 0.47, 0%; TX 0.41, 0%; PA 0.51, 7%; WI 0.60, 48% (`featured.<ST>.enacted`, `enacted_support_rank`). In 21 of 44 states the enacted map is below every family's average (`national.support`).
- **Synthetic planted truth:** 3 good + 6 poor raters, STAPLE about 4.7% wrong vs vote 9.5%; with 5 of 9 raters sharing a bias, vote 18%, STAPLE 20%, grouped about 7.5% (`synthetic`).
- **Solver vs official scorecards and least-change slider:** in the toys' data under `site/data/`; **unsure** of the exact files after the swarm's changes.

## Known faults

- In 15 of 44 states (incl. PA, NC, TX) PR #3's "social ties on real borders" maps are identical to each other and break their own compactness cap; the optimiser appears never to have left its random start. Inferred from file metadata, not by re-running. Excluded as raters in `mapstaple/data.py`.
- Raters are not independent: most are ReCom variants that modify one spanning-tree step. This is why raw STAPLE is overconfident.
- PR #3/#4 size: working tree 45 MB to 241 MB, not the ~25 MB stated. `scripts/sync_from_research.py` would delete 132 of the PR's files (dry run). PR #4's `consensus.py` computes the STAPLE posterior and discards it; its `agree` is the plain vote share.
- PR tests need a local Census population file; `tests/conftest.py` downloads from census.gov at collection.
- Alaska and Hawaii: FM can get trapped on zero-population bridge nodes. Not fixed by me.
- Official districts are assigned to block groups by centre point; they fail the true-border contiguity check in 22 of 44 states, probably for that reason (not checked).
- Commits `3a3edce` to `5936655` and SegmentAnyMesh `54b5931` carry a co-author trailer naming a different model from the one the session was told to use. Not rewritten.
- `docs/assets/redistricting_all_states.png` in SegmentAnyMesh was stale when last checked.

## Open hypotheses (none tested)

- H1 Cores reflect how people are organised, not compact geometry. Partial evidence: in PA, plain ReCom voting alone gives cores for 0.5% of people, communities family 24%, physical geography 26%, solver 60% (solver is high because its maps vary little).
- H2 Areas every enacted map since 2012 kept together coincide with the cores.
- H3 Cores built on 2010 populations carry over to 2020.
- H4 Counties, watersheds, commuting zones or social ties explain core membership.
- H5 The seven ReCom schemes behave as one rater family; report an effective number of raters.
- H6 Cores survive adding a rater family with no spanning-tree step (sequential Monte Carlo does not qualify; it shares that construction).
- H7 The agreement score is lower for maps struck down by courts than for court- or commission-drawn maps.
- H8 Disagreement concentrates in metropolitan areas; a location-dependent rater model would calibrate better.
- H9 A hierarchical model (families as raters) beats the grouped vote on held-out families.

## Next steps not started

- Enacted maps over time and historical cores (H2, H7). Data is reachable now from the "Redistricting research" cloud environment.
- Data-driven rater families (H5) and a compact-random baseline (H1).
- Full analysis on all 44 states.
- Fast engine: compact objective and `blen`; recompute `national.json`; 2024 precinct and 2026 House overlays; re-render all-states image; rerun ensembles.
- Decision on merging PR #3 and #4 (recommendation: code yes, most data no, after fixes).

## Data sources and licences

- Census 2020 block-group centres of population and TIGER/cartographic boundaries: US government, public domain.
- Election data: 2024 precinct via Redistricting Data Hub / `dra2020/vtd_data`; 2026 House scraped from NBC; `STATUS.md` records the election arrays as CC BY-SA 4.0, no resale. Scraper in SegmentAnyMesh `research/redistricting_elections/`. **Unsure** of the terms for the scraped 2026 results.
- USDA ERS commuting zones: US government. Final 2020 vintage (598 zones, January 2026) exists; **unsure** which vintage the Draw layer uses.
- From PR #3 (not on `development`): Meta Social Connectedness Index via HDX, USGS elevation / watersheds / streams, Census Block Assignment Files. Licences as stated in that PR; not checked by me.
- Historical districts for H2/H7: UCLA congressional district shapefiles, v2.0.0, 1789 to 2025, MIT licence, authors ask to be told of use.
- Code licence is undecided: this repo is Apache-2.0, the origin code in SegmentAnyMesh is PolyForm Noncommercial 1.0.0 (`STATUS.md`, "Decisions needed").

## Links

- Fair Lines page: `site/fair-lines/` in this repo. No public URL was set up by this session; the owner declined GitHub Pages and embeds via a separate site bot (`embed/README.md`).
- STAPLE cores write-up (private Claude doc, owner must share it): https://claude.ai/artifact/9SmW3CBrCihmim3oebw1Ze
- In-repo version: `docs/STAPLE.md`.

## Checked afterwards (2026-12-24, by the session that took over)

- **Social-ties maps stuck at their random start: confirmed.** 15 states: CA CO FL GA IL IN MI MO NC NJ NY OH PA TX VA. In each, the maps from raw and from adjusted ties on Census borders are the same map and exceed their own limit on cut links. The files cover 43 states, not 44.
- **Plans in several pieces: confirmed.** 29 of 44 states, 149 of 429 districts. The plans stored in this repository have since been solved again on Census borders: 0 broken districts, 252 split counties (866 before).
- **Official maps in several pieces in 22 of 44 states: confirmed.** Checked in IL, NM, CO and AZ: the cause is that whole block groups are assigned by centre point.
- **Input factors of the failed size function: population only.** County lines, water, roads and the rest were never tried in a size function.
- **Mean Polsby-Popper 0.421 to 0.472: as recorded in the research notes, on approximate cells.** Not run again. The figures with `--graph` (0.432, 741 splits) were not checked.
