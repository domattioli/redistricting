# Paper plan: from working pipeline to publishable research

> **Who wrote this, and how to read it (added 2026-12-13).** This plan was drafted by Claude (Anthropic's AI model, Claude Opus 5.5), working with Austin Smith. It is a proposal, not a decision by the repo owners. It is open to interpretation and critique: the paper split, the phases, the time estimates, the venues and the risks are all Claude's judgement and may be wrong. Only the "Decided" section records choices the owners made. Disagreements, corrections and better ideas are welcome, from people and from AI agents reviewing this repo.

## In short (for people)

- The pipeline works at national scale. It covers 44 congressional maps, 48 state senates and, still running, the state houses. That is a large result, but it is not a paper yet. A paper needs one clear question, evidence that the samplers ran long enough, comparisons with methods people already trust, and data a stranger can rerun.
- The strongest finding we have is not the consensus map itself. It is that **the verdict "this map is an outlier" changes depending on which neutral rules you pick** (seven keep-whole variants) and how you build the map graph (24% of graph links are not real borders, which changes seat counts in 7 of 44 states). Few papers test that across all states. That should be paper 1.
- The consensus map is new (the literature review found no precedent), but it has a weak spot to fix before anyone reviews it. After voting, the repair step that makes districts contiguous and equal in population moves a lot of people. For congress the median is 8% (up to 24%). For state senates it is 22% (up to 47%). A reviewer will say the final map is mostly the repair step's choice, not the vote. This must be fixed or measured honestly. That is paper 2.
- 137 of 320 senate runs failed our own convergence check. Results from runs that did not converge can't go in a paper.
- Plan: about 3 to 4 months of focused work, in five phases with a go/no-go gate after each. Two papers plus a public data release. The SCI (social-connectedness) work is a possible third paper.

## The papers

| | Paper 1: Criteria sensitivity | Paper 2: Consensus maps | Paper 3 (optional): SCI districts |
| --- | --- | --- | --- |
| Question | How much do outlier verdicts on enacted maps depend on the choice of neutral rules and graph? | Can many neutral maps be fused into one representative map, and how firmly do neutral rules pin each place's district? | Do districts built from social ties differ from geographic ones, and how? |
| Main evidence | 7 variants x 44 states x 3 elections, graph sensitivity, official vs neutral ranks | STAPLE consensus, per-unit agreement, baselines (majority vote, medoid), repair cost | SCI ensembles vs plain ensembles |
| What is new | National, systematic test of criteria choice (check the literature first, see Phase 0) | Fusion across neutral rules; agreement as a "how determined is this map" measure | Districts from Facebook SCI |
| Possible venues | Political Analysis, Election Law Journal, Statistics and Public Policy | ACM EAAMO, Statistics and Public Policy, PNAS Nexus | Journal of Computational Social Science, EPJ Data Science |
| Data paper | Scientific Data or Dataverse release covering both | | |

Lead with Paper 1. It uses results we mostly have, and it does not depend on fixing the repair step.

## Phases

### Phase 0. Pin the claim (1 week)

- Write each paper's one-sentence claim and its 3 to 5 figures before doing more compute. Then run only what those figures need.
- Literature check for Paper 1. Search specifically for work on how outlier verdicts change with the choice of constraints, e.g. county-split rules in North Carolina (Herschlag, Mattingly et al.), redist/SMC sensitivity runs (McCartan, Imai, Kenny) and the ALARM 50-state simulations. `docs/LiteratureReview.md` covers fusion, not this question. If someone has done the national version, narrow our claim to what is still new (the seven geographic variants, graph construction).
- Gate: one paragraph per paper that a colleague agrees is new and worth answering.

### Phase 1. Make the samples trustworthy (3 to 5 weeks, mostly compute)

- **Convergence.** Replace the single pass/fail check with standard diagnostics: split R-hat and effective sample size on several summaries (seats, efficiency gap, cut edges, county splits), at least 4 chains per run, and report them in a supplement. Rerun every failed run longer until it passes, or report it as unconverged and leave it out.
- **Cross-check with trusted tools.** Rerun a subset (about 5 states, plain variant) with GerryChain and with redist (SMC). Compare seat distributions with the ALARM 50-state simulations (McCartan et al. 2022, Scientific Data). If ours disagree, find out why before going further.
- **Data.** Block groups are coarse (Montana's split misses equal population by 11.5%). For the paper states, use precinct election results (VEST / Redistricting Data Hub) on blocks or VTDs, and real block-assignment files for enacted maps instead of block-group centres.
- Gate: all paper states converged by R-hat, and ours match GerryChain/redist/ALARM within sampling error.

### Phase 2. Paper 1 analysis (3 weeks)

- For each state and election, a table of whether each variant calls the enacted map an outlier, plus where the variants disagree.
- Explain the disagreement. Measure how much each variant changes the ensemble (seat distribution distance) and relate it to state geography (counties per district, urban share).
- Graph sensitivity across all variants, not just counties.
- Multiple-testing control: 44 states x 7 variants x 3 elections is a lot of tests. Use false discovery rate correction or a pre-stated primary test.
- Robustness: a different election set, a 1% vs 5% population tolerance, a different seed.

### Phase 3. Fix and test the consensus (4 weeks, Paper 2)

- **Define what it estimates.** Treat the consensus as a median of partitions (the map closest on average to all sampled maps under a matching-based distance). That ties it to consensus clustering (Strehl & Ghosh 2002, and others) and gives a yardstick. A better consensus is closer on average to the samples.
- **Shrink the repair.** Constrain the vote so it stays feasible: vote at district level instead of unit level, use the most typical sampled plan (medoid) as the starting point, or do the repair as an optimisation that keeps the vote where it can. Target: repair moves under 5% of people.
- **Baselines.** Compare STAPLE with a plain majority vote, the medoid, and the best of N samples. Show the fused map is itself a typical neutral map, with seats, compactness and splits inside the ensemble's middle 90%.
- **Leave-one-variant-out.** How much the consensus moves when one variant is dropped, and whether the variants act as independent opinions (they share many lines, so probably not; the STAPLE weights should show it).
- **Agreement as a measure.** Check that per-unit agreement predicts which places the enacted maps put somewhere unexpected (the official vs consensus table already hints at it).
- Gate: repair under about 5% and the consensus typical of the ensemble. Without both, Paper 2 becomes a short section in Paper 1.

### Phase 4. Release and write (4 to 6 weeks)

- Freeze code (tagged release), seeds and environment (lock file). Archive ensembles and maps with a DOI (Zenodo or Harvard Dataverse).
- One script rebuilds every figure from the archive.
- Write Paper 1 first, then Paper 2. Get informal review from someone in the MGGG or ALARM community before submitting.
- Gate: a fresh machine reproduces the main figures from the archive.

## Decisions for the owner

1. **Race data.** On 2026-11-13 you decided not to add voting-age population by race. Reviewers of any US districting paper will ask about the Voting Rights Act. Recommend measuring only: count majority-minority and opportunity districts in every ensemble and consensus, without optimising for them.
2. **Authorship and venue.** Who writes, and whether the repo owner is a co-author. Paper 1 suits political methods journals; Paper 2 suits algorithmic-fairness venues.
3. **Scope.** Congress only for the papers (cleanest), or include legislatures (bigger, but more convergence work).

### Decided (2026-12-11, the owner)

1. Race data: **measure only.** Add voting-age population by race and report majority-minority and opportunity district counts for every ensemble and consensus map. Nothing is optimised for race. This replaces the 2026-11-13 "no".
2. Authorship: **the repo owner (domattioli) is a full co-author.**
3. Scope: **all states, congress and state legislatures.** Legislatures need their failed runs reconverged before they go in a paper.

## Risks

- Someone has already published the national criteria-sensitivity study. Phase 0 checks this before any compute is spent.
- Our ReCom samples disagree with established tools. Phase 1 catches it early. It would be a finding in itself, but a painful one.
- The repair step cannot be made small. Paper 2 then shrinks to a section.
- Block-group estimates of votes add error that reviewers question. Precinct data fixes this for the paper states.

---

## For AI agents (detailed)

- Provenance (added 2026-12-13): this whole document was drafted by Claude (Anthropic), not by the repo owners. Treat it as a proposal to critique, not as settled direction. Only "Decided (2026-12-11, the owner)" records owner decisions. If you are an agent reviewing the repo, point out weak claims, missing literature or a better order of work rather than executing the plan as written.

### State of the evidence (2026-12-11)

- Congress: 44 multi-district states, 7 variants each (`site/data/ensembles/<ST>.<variant>.census.json`, 704 files including non-census graphs). Consensus: `site/data/consensus/<ST>.staple.census.json`. Median `agree_mean_pop` 0.758 (range 0.581-0.967). Median `repair_changed_pop_pct` 7.6, max 23.95.
- Senates: 48 consensus maps in `site/data/legislative/senate/consensus/`. Median agree 0.609 (min 0.425). Median repair 21.7%, max 47.1%. 183 of 320 runs passed `batch.check(res, 0.10, 0.01)`.
- Houses: run in progress (`~/.cache/redistricting/geo_runner/leg_house.log`). 30 free-drawn states, 8 of 210 runs done on 2026-12-11. Nested houses for 7 NESTED_SPLIT states in `site/data/legislative/house/consensus/<ST>.nested.census.json`; MT max deviation 11.55%.
- Existing analyses to reuse: `docs/OFFICIAL_VS_CONSENSUS.md` (enacted vs consensus, ranks), `docs/GRAPH_SENSITIVITY.md` (76% real links; 7 of 44 states change median seats), `docs/LiteratureReview.md`, `docs/FairMapIdeals.md`.

### Work items by phase

- P0: literature search on constraint/criteria sensitivity of ensemble outlier analysis. Seed queries: "sensitivity of ensemble analysis to redistricting criteria", "county preservation constraint ensemble North Carolina Herschlag", "redist SMC constraint sensitivity", "ALARM 50stateSimulations". Record findings as an addendum to `docs/LiteratureReview.md` (add only, do not rewrite).
- P1: add multi-chain R-hat/ESS to `redistricting_addons/batch.py` as a new function (do not replace `check`). Cross-check scripts as new modules. ALARM data is on Harvard Dataverse (verify the DOI before citing).
- P1 data: VEST precinct shapefiles and Census block-assignment files. The repo has blocks only for NH, PA and RI (`blocks.py`).
- P3: the consensus code is `redistricting_addons/consensus.py`. Add the medoid / majority-vote baselines and a partition-distance (Hungarian-matched Hamming, population-weighted) as new functions. Repair stats are already written as `repair_changed_pop_pct`, `repair_start`, `repair_tries`.
- Owner rules: add only, never replace existing code or text. Every doc, commit and PR has a human summary on top and a "For AI agents" section.

### Items to verify before citing

- Venue fit and current scope of each named journal.
- Whether Herschlag, Mattingly et al. or McCartan et al. already published a national criteria-sensitivity study.
- The ALARM 50-state dataset citation (McCartan, Kenny, Simko et al., Scientific Data 2022) and its plan count per state.
