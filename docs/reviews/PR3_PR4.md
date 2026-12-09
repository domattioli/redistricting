# Review: PR #3 (ensemble-baseline) and PR #4 (staple-consensus)

Reviewed 2026-12-09 at PR heads `bdd43e6` (#3) and `9736289` (#4; #4 contains #3). Nothing was merged or commented on.

## Recommendation

- **PR #4 (and with it #3): do not merge as is. Merge the code, not most of the data,** after the four fixes below. The
  code is careful, tested and additive; the risks are repo size, a sync conflict that would silently delete part of it,
  and one data defect.
- If only one thing is taken now: `redistricting_addons/graphs.py` and the Census-border graphs
  (`site/data/graphs/`, 9.9 MB). The contiguity finding they support is real (checked below) and the solver now has an
  option to use them (SegmentAnyMesh `development` `54b5931`, `--graph`).

## What is solid

- 317 tests, all pass locally (`pytest tests`, 39 s), once the Census population file is available (see "broken").
- Additive layout: new code in `redistricting_addons/`, `site/addons/`; the synced pages get one `<script>` line each.
- Docstrings say what every file does, with sources and hashes pinned for downloads.
- The **true-adjacency finding checks out**: on average 76.3% of the toys' triangulation links are shared Census borders
  (44 multi-district states, computed here from the PR's graphs). The solver plan shipped in `site/data/<ST>.json`
  (`plan`) is in pieces on true borders in **29 of 44** states, as the PR says; this is independent of the PR's own
  report (own script, same graph files). Caveats: the stray pieces are small (median 0.09% of the state's people among the 29; RI
  13.7%, WA 3.5%, VA 2.0% are the largest); the graph itself comes from the PR (`cb_2020_us_bg_500k`, not re-downloaded:
  census.gov is blocked from this sandbox); and the enacted maps also fail the same check in 22 of 44 states, probably mostly
  because they are assigned to block groups by centre point, so contiguity-on-this-graph is a strict test.
  The current solver (SegmentAnyMesh `development`, compact objective, default start) is in pieces in 28 of 44; with
  the new `--graph` option it is one piece per district in **44 of 44** (checked with an independent script).

## What is risky or broken

1. **Size.** Working tree grows from 45 MB / 151 files to 241 MB / 2,346 files; the PR's history adds ~210 MB of blobs
   (~100 MB packed). The largest parts are `site/data/layers/geo` (~91 MB incl. relief PNGs), `ensembles` (18 MB),
   `sci` (16 MB), `graphs` (9.9 MB), `sci_states` (9 MB). Suggest: keep code, graphs, consensus, summaries; move bulk
   layers / ensembles' stored maps / sci_states shapes to a release asset or build step (README already describes the
   "keep it out of git and fetch at build time" rule for big data).
2. **Re-sync would delete part of it.** `scripts/sync_from_research.py` mirrors `site/data/layers/` recursively and
   deletes anything upstream does not have: a dry run against SegmentAnyMesh `development` reports **132 removals**
   (all of `site/data/layers/geo/`, JSON and PNG) and overwrites the three pages, dropping the add-on `<script>` lines.
   Either move the PR's layers out of `layers/` or teach the sync to leave `layers/geo/` and the hook lines alone.
3. **Data defect (social-ties maps on real borders).** In 15 of 44 states (CA CO FL GA IL IN MI MO NC NJ NY OH PA TX VA)
   both `sci/districts/<ST>.adjusted.compact.census.json` and `<ST>.zcta.census.json` have more cut edges than their
   own cap and identical labels; `start_score` is -1. The optimiser never got under the cap, so the stored "social
   ties" map is its random spanning-tree start. These are mislabelled; any figure or consensus that uses them as social
   ties maps is affected (`consensus.py --with sci` would be). Inferred from the files' own metadata; the optimiser was
   not re-run.
4. **`tests/conftest.py` downloads at import.** Without the private `research/` copy it fetches from census.gov while
   pytest collects; offline (or behind a proxy that blocks census.gov) the whole test session errors before any test.
   It should skip instead.
5. **STAPLE in `consensus.py`** (detail in `docs/STAPLE.md`): the posterior `W` is computed and thrown away; the
   per-unit `agree` score is the plain weighted vote share, not STAPLE; "STAPLE accuracy" in `inputs` is agreement with
   the final labels, not the STAPLE sensitivity. The consensus labels then go through heavy repair (contiguity,
   balance, 3,000-10,000 polish steps), so the published map is a usable plan near the consensus, not the STAPLE
   estimate. None of this is wrong for a "usable consensus plan", but the naming oversells it.
6. **`compare_official.py`**: neutral maps are scored leave-one-map-out, but the consensus they are aligned to was
   fitted with them and with their two siblings from the same sampler; this flatters the neutral maps a little.
   `docs/STAPLE.md` re-does the comparison leaving out whole method families.

## Licence note

The repo is Apache-2.0 (`LICENSE`), the synced solver comes from the PolyForm Noncommercial SegmentAnyMesh repo, and the
decision is still open (`STATUS.md`). The PR adds no licence statement of its own, so under Apache-2.0 section 5 the
contribution would come in under Apache-2.0 by default; worth a one-line confirmation from the contributor before
merging, especially if the repo moves to PolyForm. Data: the PR records Meta's SCI (HDX) as "public domain, not
restricted" (not checked here); the election arrays the seat counts are computed from are CC BY-SA 4.0 (already the
case on `main`); USGS/TIGER inputs are public domain.

## Not checked

PR #3's tests on their own (only #4, a superset, was run); the browser add-ons (`site/addons/*.js`) and pages were not
loaded; ReCom chain convergence claims; block-level refinement; anything needing census.gov, AWS terrain tiles or HDX.
