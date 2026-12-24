# Review: neutral ensembles pull request (#3, `pr/3` = bdd43e6)

**Verdict: merge after named fixes (F1 to F7 below).** Target `development`, not `main` (its GitHub base is `main`).
Maps valid, sampler sound, contributor open about most limits. Blockers: breaks repo's site check, 45 mislabelled maps, 9 failed runs recorded as passed, 132 files our next sync deletes, 96 MB of new git objects.
Nothing posted. Branch read only. Code read before running; ran in scratch export, no network except official Census files.

## Must fix before merge
- **F1. Breaks `scripts/verify_site.py` (constitution Principle IV).** development: ALL OK, exit 0. development + #3: exit 1, `FAIL draw: ?region=PA`, HTTP 404 on `data/ensembles/PA+.county20.json` and `data/sci/PA+.json`; 3 runs, same result. Cause: `site/addons/ensemble-panel.js:358-359` builds file names from `ctx.abbr` unchecked; region view abbr is `PA+`. More 404s: Connecticut (`data/sci/CT.json`), Alaska in Draw (`data/layers/geo/AK.json`). Fix: load only files known to exist.
- **F2. 45 social-ties maps are not what they say.** `redistricting_addons/sci_districts.py:59` (`score`) returns -1 while cut edges exceed cap; Census-graph run starts from random tree plan (`:50`; ZIP: `sci_zcta.py:288`). In 15 states (CA CO FL GA IL IN MI MO NC NJ NY OH PA TX VA) search never got under cap, so files `<ST>.adjusted.compact.census`, `.raw.compact.census`, `.zcta.census` hold the unoptimised random start: all three label lists identical, over cap (Ohio 1,550 cut edges, cap 1,137). `method` also says "from the solver's plan" (`:73`): false for every Census-graph file. `docs/SCI_CENSUS.md:7` totals (223 to 226, 229 to 229, "same method") rest on these. Fix: penalty that rewards getting nearer cap, or drop files; test the cap (none does).
- **F3. 9 runs recorded as passed, shipped files fail the PR's own gate** (total variation 0.10, share 0.01, `batch.py:105-106`). `site/data/ensembles/index.json` describes later longer runs (100,000 to 200,000 moves); files hold first failed 50,000-move runs. Values file TV / share: AZ nature20 .075/.015, GA nature20 .151/.020, MD nature20 .047/.010, MD school20 .115/.010, MI nature20 .074/.012, MN huc20 .107/.014, NJ nature20 .116/.005, OH nature20 .166/.006, OH huc20 .167/.008. 616 checked, 9 wrong. Panel warning (`ensemble-panel.js:436-438`) reads index, so shows none (seen in browser, Ohio). With 4 honestly marked failures (CA county20-census, CA huc20, CA huc20-census, PA nature20): 13. `docs/GEO_LAYERS.md:11` lists 2. Fix: ship the longer runs, or mark failed; add test index = file.
- **F4. Our sync deletes 132 of its files.** Ran sync on copy of development + #3 with fake upstream equal to today's development: `removed: 132`, all of `site/data/layers/geo/`; hook lines gone from all 3 pages. Control on plain development: 0 removed. Folder sits inside mirrored `site/data/layers/`; own rule `docs/PLAN.md:21-24` says avoid that. Page-hook loss disclosed (`docs/PLAN.md:124`), folder loss not. Fix: move to `site/data/geo/`, change `geo-sliders.js:27`.
- **F5. Size.** Tree 54.2 MiB (development) vs 225.9 MiB (#3); 2,026 files; 100,358,518 bytes of new packed objects (95.7 MiB), permanent in history, in every clone and `site/` copy. `layers/geo` alone 89.2 MiB. No file over 50 MB. Fix: operator decides what ships; squash after removal, else history keeps it.
- **F6. Tests need network at collection.** `tests/conftest.py:23` downloads Census file on import, catches only `ImportError` (`:25`). Offline, empty cache: pytest exit 4, 0 tests run, old suite included. Fix: fixture, lazy.
- **F7. Wording beyond data / not neutral** (Principles I, VI):
  - `README.md:62`, `docs/PLAN.md:64`: "every possible plan gives Republicans 0 of 9 seats" in Massachusetts. Source abstract claims this for several of the elections studied, not all. Say so.
  - `docs/HIGHLIGHTS.md:35` "The official map packs Democratic voters into a few city districts" (Texas), `:77` "Long arms out of Chicago carry Democratic voters": motive/shape claims, no measure behind them. Remove.
  - `docs/HIGHLIGHTS.md:9-11` "Democratic edge", "as many seats as, or more than, at least 99%": true only by counting ties. Pennsylvania, fewer/same/more %: 2016 88.3/10.7/1.0; 2020 73.9/26.0/0.1; 2024 86.8/12.5/0.7. Census graph 2024: 98.3%, claim fails. Print all three shares.
  - `docs/HIGHLIGHTS.md:23,35`: pictured neutral maps give 7 (NC), 19 (TX); medians are 6 and 18. Use median map or say so.
  - `docs/GEO_LAYERS.md:10` "well below every neutral version": sum of medians 221 vs 228 to 233, no interval. Soften.
  - Voting Rights Act out of scope: MUST be stated (Principle I); absent from panel and HIGHLIGHTS.
  - Panel says "(site neighbours only)" for 5 variants (`ensemble-panel.js:21-26`); Census-graph files exist and load.
  - "10,000 plans": not independent. Colorado, my estimate: about 250 effective for 2020 seats, 750 to 2,250 other statistics.

## Should fix (can follow)
- Licences: code Apache-2.0 stated in PR body. Data: friendship index called CC0 (`docs/PLAN.md:109`), not verified (site blocked here). Terrain tiles called public domain (`geo_layers.py:782`); tile provider's terms ask for credit lines, none shown on page.
- Pins: 1.95 GB ZIP friendship file `ZIP_SHA256 = None` (`sci_zcta.py:46`); ZIP shapes unpinned (`:79`).
- "Changes median seats in 7 of 44 states": in 3 (PA, AL, AZ) difference is .081/.067/.030, under gate's own .10 noise level.
- "Real borders": 588 of 924 Census-graph ensemble maps, 56 of 88 plans, 164 of 260 social-ties maps are one piece only through added water links. Say next to claim.

## Sampler (`redistricting_addons/ensemble.py`)
- ReCom, random-weight maximum spanning tree (`:158-162`), not uniform tree; pair by uniform cut edge (`:245`); cut uniform among balanced edges (`:199`); up to 50 trees; failed proposal discarded, not counted (`:250-254`). No reversibility correction: stationary law unknown. "Neutral" = this recipe, not "all legal maps".
- "Roughly in proportion to spanning trees" (`:307`) fair: 4x4 grid, 70 plans, 40,000 moves: TV .052 from that law, .625 from uniform, noise .012.
- Settings: max(50000, 3000 x districts) moves, burn 2,000, keep every 10, 1% tolerance, 2 chains (solver plan, random tree), fixed seeds.
- Gate compares 2 chains on seats and median share only. Cannot see: both stuck in same region, tails (where 95 to 99% claims live), cut edges, splits. Failures re-run doubled until pass (65 of 700 runs): optional stopping. No R-hat, no effective size. Add both.

## What I recomputed, own code
- All 1,272 stored maps, 44 states: right district count, one piece each (Census graph + water links), worst deviation 1.0000%. 0 bad.
- "76% of links are real borders": 76.2% mean. "Solver plans in pieces in 29 of 44": 29. Census graphs rebuilt for RI NH HI WV CO PA: edge sets identical.
- Block plans NH RI PA: populations match official Census files, range 1 person. One piece only when water blocks count (disclosed).
- "Seven official maps outside": right for its graph and variant; 5 to 8 across others.
- Rhode Island rebuilt from seed (222 s): every compared field identical.
- Tests: #3 304 passed, 48 s, exit 0 (cached file, network blocked). development + #3: 310 passed, 50 s, exit 0. Merge clean, no conflict.
- Safety: downloads from Census, USGS, AWS, HDX, Google Drive only; no subprocess; deletes own output only; pickle for own cache only. Pages make no outside request.

## Earlier review (`docs/reviews/PR3_PR4.md`)
Still hold: size, sync deletion, social-ties defect (wider than reported), network in conftest, 76% / 29. Answered: code licence. Its consensus-map items concern the stacked pull request (#4), not judged here.

## Not checked
Friendship-index licence; river/lake/ridge values; 50-state social-ties maps; reel scripts; states sampler statistics; rebuild of any state larger than Rhode Island; other Python versions.
