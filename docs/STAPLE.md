# STAPLE for district maps: cores, the contested band, and the enacted map as a held-out rater

## In short (for people)

**The idea.** Every way of drawing districts (a neutral sampler that keeps counties whole, one that follows watersheds,
our mesh solver, a map grown from social ties, ...) has its own habits and errors, but each one is still "annotating"
the same state: the same people, towns and roads. Medical imaging has the same problem when several doctors outline an
organ: nobody knows the true outline, but STAPLE (Warfield, Zou & Wells 2004) combines the outlines, estimates how
reliable each doctor is, and gives every pixel a probability of being inside. Here every **block group** gets a
probability of belonging to each district, every **method** gets a reliability score, and the **enacted map** is
scored afterwards as a rater that was never part of the fit.

**The truth is latent.** We never claim the consensus *is* the true map. The useful object is the confident region:
**district cores** (block groups that at least 90% of the method weight puts in the same district) versus the
**contested band** (everything else). The doctor can say "that is a bone" without knowing its edge to the millimetre;
the question is whether the methods can say "this area is a district" in the same way.

**What we found** (Pennsylvania, North Carolina, Texas, Wisconsin; 27-29 maps from 9-10 methods in 4-5 families):

1. **Cores exist, but they are smaller than the raw algorithm claims.** About **13-26% of people** sit in cores
   (PA 13%, NC 26%, TX 13%, WI 15%), another 25-31% in a "likely" zone (0.75-0.9). Across all 44 multi-district
   states the median is 29% (from 4% in IL to 90% in HI). Raw STAPLE says **98-99%** of people are "certain"; that
   number is wrong (point 3).
2. **The cores are stable, which supports the latent-structure idea.** Leaving out a whole method family keeps
   73-100% of core population as cores of the same district (one exception: WI without the physical-geography family,
   52%); over five random restarts 86-100% is kept on average. When each family votes alone, families agree on the district for
   **84-100%** of the people that both call core. Across 44 states, the median worst-case family-removal still keeps
   93% of core population (computed more cheaply, with the alignment held fixed).
3. **Raw STAPLE is badly overconfident on real maps; a plain weighted vote is honest.** Holding out each method family
   and asking "when the fit says p, how often does the held-out family agree?", the STAPLE posterior says ~1.0 where
   held-out families agree only ~65-70% of the time. The weighted vote share is close to calibrated (slightly
   optimistic at the top) and wins on held-out log-likelihood in all four states (vote -0.87 to -1.27 vs STAPLE -1.92
   to -2.37; tempering STAPLE narrows the gap, and its posterior predictive nearly closes it: it is ahead of the vote
   in PA, -1.08 vs -1.10, and behind in the other three. The vote has the better Brier score in all four). Reason:
   STAPLE assumes raters err independently, and these maps do not (several maps per sampler, shared compactness
   habits, genuinely different but equally good answers). So **cores are defined from the vote share**, and STAPLE is
   kept for what it does well: the most-likely-district map and per-method reliability.
4. **When a planted truth exists, STAPLE does what it promises (sanity check only).** On a synthetic grid with 3 good
   and 6 poor raters, STAPLE stays at ~4.7% wrong as the poor raters get worse, while the vote climbs to 9.5%. STAPLE
   beats the best single rater while the poor raters are moderately bad (offset up to 5 cells) and about ties with it
   beyond that (4.6-4.7% vs 4.6%). When several raters share one bias, STAPLE and the vote both fail (20%+ wrong);
   giving each group one vote between them (what we do per scheme) halves the error. This shows the algorithm works;
   it says nothing about whether real maps have a truth.
5. **The enacted map as a held-out rater.** Measured as agreement with the consensus of methods it never joined:
   North Carolina's 2025 map (0.47) and Texas's 2025 map (0.41) are **below every one** of the 27 method maps (each
   scored with its own family left out); Pennsylvania's court map (0.51) sits at the low end of the method range (above
   7%), and Wisconsin's court-selected map (0.60) is typical (above 48%). Nationally, the enacted map is the lowest
   "method" in the median state, and in 21 of 44 states it is below every method's average. As a second,
   label-free measure, the share of **core** population that a map puts outside the district holding most of its core:
   NC 17% and TX 15% are at the top of the method range but not outside it, WI 24% is above all methods (the
   Wisconsin map keeps much of the earlier map's shape; a low score means unusual, not unlawful), PA 6% is below the
   median. Splitting cores is a weaker detector than agreement because most cores are rural.

**What it is not.** Not a proof of a gerrymander (Voting Rights Act districts, communities of interest and
least-change rules all move real maps away from neutral ones), not a claim of a single true map, and not novel in its
parts: STAPLE is 2004, consensus clustering of partitions (Strehl & Ghosh 2002) is the label-free cousin, and
"where does an enacted plan sit in a neutral ensemble" is standard (ReCom, SMC). A light search found no prior use of
STAPLE on redistricting plans; treat that as "not found", not "new".

## The figures (all in `docs/staple/`)

| File | What it shows, in plain words |
| --- | --- |
| `analogy.png` | Wisconsin as a segmentation problem: 11 methods' district lines drawn on top of each other (colour = family), then how much of the method weight agrees per block group, then the cores (solid), the likely zone (pale) and the contested band (grey). |
| `<ST>_raters.png` (PA, NC, TX, WI) | The inputs side by side: one map per method (typical map of each neutral scheme, social-ties maps where usable, the solver's compact and balance maps), the enacted map (held out) and the STAPLE consensus. Districts are renumbered to the consensus, so the same colour means the same consensus district. |
| `<ST>_cores.png` | Six panels: (a) STAPLE's most likely district; (b) the plain weighted vote, black where it differs from (a) (4.0-4.4% of people); (c) agreement per block group; (d) cores / likely zone / contested band; (e) what raw STAPLE would call certain (98-99%, overconfident); (f) a label-free view: how much of the method weight draws a line between each pair of neighbouring block groups (no district numbers involved). |
| `<ST>_official.png` | The enacted map's lines over the cores. Red: core people the enacted map puts outside the district holding most of their core. Right: the same score for every method map, each scored against a consensus fitted without its own family. |
| `reliability.png` | For each state, every map's held-out agreement with the other families' consensus, enacted map in red. |
| `calibration.png` | Is the confidence honest? Confidence the fit gives vs how often a held-out family agrees, for raw STAPLE, tempered STAPLE and the weighted vote. On the dashed line = honest. |
| `stability.png` | Top: share of core population still a core of the same district after leaving out each family, and over 5 random starts. Bottom: each family voting alone; of the people both families call core, the share they put in the same district (and how many people that is). |
| `synthetic.png` | Sanity check with a planted truth (48x48 grid, 6 districts, 20 trials): (A) unequal rater quality, (B) raters sharing one bias, with and without group weights, (C) calibration. |
| `national_methods.png` | Every method family and the enacted map in every multi-district state: held-out agreement minus that state's median method (blue = more central, red = less), and the national ranking. Social ties is blank where its stored map is unusable (see review). |

Numbers behind the figures: `docs/staple/summary.json`.

## Answers to the specific questions

- **Does PR #4 expose the soft posterior?** No. `consensus.staple()` returns `W`, but `consensus()` discards it; the
  per-unit `agree` it stores is the plain weighted vote share, and "accuracy" per input is agreement with the final
  labels, not the STAPLE sensitivity. `mapstaple` keeps `W`, `theta` (per-method confusion matrices), the vote and the
  label-free edge view.
- **Raters as methods.** Here the raters are 7 neutral ReCom schemes (21 maps), the mesh solver with both objectives
  (3 random starts each, SegmentAnyMesh `development` `a996a1e`, `data/staple/<ST>.solver.json`) and the two
  social-ties maps where usable. Each scheme shares one unit of weight among its maps. The enacted map is never a rater.
- **Label switching.** Handled by Hungarian alignment to the current estimate; the consensus is defined only up to
  renumbering. Five restarts from random reference maps give the same most-likely map for 88-96% of people and keep
  86-100% of cores on average (Texas lowest). The label-free edge view (binary STAPLE over neighbouring pairs) correlates 0.66-0.77 with the
  vote's line share.
- **Multi-modality.** Real: three plain-ReCom maps of the same state agree on the district of only ~1% of people (the
  "plain ReCom alone" core share), and solver maps agree with each other far more than neutral samples do. One
  consensus map hides this; the core/band split shows it.
- **Correlated raters.** The biggest practical problem (synthetic panel B, calibration figure). Scheme weights and
  leave-one-family-out scoring are the mitigation used here.
- **Factors behind cores** (social ties, commuting, geography, communities): the family-alone matrices in
  `stability.png` show which families agree on which cores. Commuting is not a family (no commuting-based neutral
  sampler exists in the PR data; drive time exists only as a Draw-toy layer). Social-ties maps are usable only in WI
  of the four (see below).

## Data problems found on the way

- In 15 of 44 states (incl. PA, NC, TX) both stored social-ties maps on Census borders exceed their own compactness
  cap and are identical: the optimiser never left its random start. They are skipped as raters here
  (`mapstaple/data.py`). Details: `docs/reviews/PR3_PR4.md`.

- The six solver maps per state (`data/staple/<ST>.solver.json`) were drawn on a triangulation of block-group
  centres, before the solver knew the real borders. On real borders and water links 168 of the 264 maps have at least
  one district in more than one piece; in 8 states all six are whole. This study used them as they are. A repair on
  real borders moves 0.07% of people in the median map (mean 0.9%, most 27%, in one Rhode Island map). The numbers in
  this document were not computed again with repaired maps.

## Not done

- **Enacted maps over time** (113th-119th Congress, PA 2018, NC 2016/2019, ...): not done. The Census TIGER /
  cartographic district files are on `www2.census.gov`, which this sandbox's proxy refuses (also `www.census.gov`,
  `cdmaps.polisci.ucla.edu`, `cdn.jsdelivr.net`). No historical district shapes are in either repo. Only the current
  (2026) enacted map is compared.
- The enacted map is now read from the Census Bureau's TIGER/Line 2026 file (`scripts/build_current_districts.py`);
  figures and `summary.json` were rebuilt from it (2026-12-25).
- **Persistence of historical cores vs STAPLE cores** and the compact-random-plan baseline: not done (needs the
  historical maps above).
- **2010 rebuild (migration):** not done. 2010 block-group populations are obtainable (the solver's pinned 2010
  source), but the neutral method maps exist only on 2020 units, so a 2010 consensus would have one family.

## Reproduce

Needs numpy, scipy, matplotlib, shapely and a checkout of PR #4 (for `site/data/ensembles/maps`, `sci/districts`,
`graphs`):

```
python scripts/staple_analysis.py --data-root ../redistricting-pr4 --featured PA NC TX WI --national --cache /tmp/mapstaple
python scripts/staple_figures.py --data-root ../redistricting-pr4 --cache /tmp/mapstaple
pytest tests/test_staple.py
```

About 35 minutes on 4 cores (Texas's calibration and stability fits are most of it). Block groups are drawn as Voronoi
cells clipped to the state outline (no block-group polygons offline); water-only block groups are not drawn.

---

## For AI agents (detailed)

- Code: `mapstaple/core.py` (align, majority, staple, fuse, score_rater, entropy, edge_staple), `experiments.py`
  (cores at `CORE = 0.9` on the weighted vote, `core_stability`, `core_split`, `held_out` leave-one-family-out with
  the vote recomputed on the full-fit alignment, `stability` (5 random starts, leave-one-family-out refits,
  family-alone refits), `calibrate` (leave-one-family-out, STAPLE at tau in {1, .5, .3, .2, .12} plus vote and
  posterior predictive `W @ mean(theta)`), `data.py` (rater loading; families: plain ReCom; communities & admin units =
  counties/ZIP/towns/school districts; physical geography = rivers & ridges, watersheds; social ties; mesh solver),
  `synthetic.py`, `render.py`. Scripts: `scripts/staple_analysis.py`, `scripts/staple_figures.py`.
- STAPLE M-step is population-weighted; E-step exponents are the scheme weights (1/m for m maps of one scheme).
- `held_out` for the enacted map uses the full fit; for method maps a fit without their family (stricter for them).
- National scores (`summary.json` `national`) use the vote with the full-fit alignment and leave-one-family-out
  without re-alignment.
