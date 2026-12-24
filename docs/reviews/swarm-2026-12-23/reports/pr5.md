# Review: paper plan pull request (#5, `pr/5` = 3394506, docs only)

**Verdict: merge after named fixes, into `development`, together with or after the consensus-map pull request (#4).** Alone it points at files that do not exist.
2 files, +112 lines: `docs/PaperPlan.md` (new, 108), `STATUS.md` (+4). Merges clean. Same bytes as the plan already inside #4.

## Must fix
1. **Dangling paths.** Not on `main` or `development`: `docs/LiteratureReview.md`, `docs/FairMapIdeals.md`, `docs/OFFICIAL_VS_CONSENSUS.md`, `docs/GRAPH_SENSITIVITY.md`, `redistricting_addons/`, `site/data/ensembles|consensus|legislative` (`PaperPlan.md:30,91-94,98-101`). Line 93 also cites a log on one person's own machine. Only commit message and PR body say #4 is needed; document must say it.
2. **"Decided (the owner)"** (`:70-73`, `STATUS.md:37` "the owners' choices"): race data measured, repo owner full co-author. No record in this repo. **Operator must confirm or strike.** Line 66 "you decided 2026-11-13" has no clear "you".
3. **Headline outruns evidence** (`:8`, "strongest finding": outlier verdict changes with neutral rules). No number given. I recomputed, Census graph, 7 variants, 95% one side: verdict differs in **10 of 132** state-elections (8 of 44 states). Site graph: also 10 of 132. State number, soften "strongest". Principle VI.
4. **"7 of 44 states"** (`:8`, `:94`): 3 of 7 (PA, AL, AZ) under sampler's own noise limit. Say so.
5. **"Seven keep-whole variants"** (`:8`): six, plus plain ReCom.
6. **"Consensus map is new"** (`:9`): search found none; that is "not found". `docs/STAPLE.md:53-56` words it right. Plan also ignores consensus work already on `development` (`mapstaple`).
7. **"Works at national scale"** (`:7`): 137 of 320 senate runs failed the gate (`:92` itself: 183 passed), state houses at 8 of 210 runs.
8. Small: 704 files (`:91`) is 703; Montana 11.55% (`:93`) needs context (state-house split of senate districts, not congress).

## Constitution
- Principle I: measuring race data does not put it in the solver, so no breach. But repo declares Voting Rights Act out of scope: reporting opportunity districts needs an owner decision, maybe an amendment.
- Principle II: sources named, paths broken (item 1). Principle VI: failures reported honestly; items 3, 6, 7 go too far.
- Politically neutral wording: yes.

## Checked and right
Against #4 (fcf30a5): 44 congress maps, agreement .758 (.581 to .967), repair 7.6% (max 23.95); 48 senate maps, .609 (min .425), 21.7% (max 47.1); 183 of 320. Citations plausible, not each opened.
