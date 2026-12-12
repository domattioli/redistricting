# Race measurement: majority-minority districts

## In short (for people)

- Every map can now report how many of its districts have a majority of adults who are Black, Hispanic, or from any minority group (anyone other than non-Hispanic White). The numbers come from the 2020 Census redistricting files.
- This measures only. Race never steers how a neutral map is drawn (the owner's decision, 2026-12-11).
- First result, for Congress: enacted maps have **12 Black-majority** districts across the states, the neutral consensus maps **6**. For Hispanic-majority districts it is 38 vs 29. For districts where minorities together are a majority it is 117 vs 125. So race-blind neutral maps make fewer single-group majority districts but slightly more mixed-minority ones. The consensus is one map per state, so this is a first look. The fair comparison is against the full range of neutral maps, which the next runs will record.
- Majority-minority is not the same as an "opportunity district" (one where minority voters can elect their preferred candidate). That needs election-by-race analysis and is a later step.

### Congress (enacted vs consensus) and the state senate consensus

Counts are Black / Hispanic / any minority majority districts. States with none in either congressional map are left out.

| State | Districts | Enacted | Consensus | Senate districts | Senate consensus |
| --- | --: | --: | --: | --: | --: |
| AL | 7 | 1 / 0 / 1 | 0 / 0 / 0 | 35 | 4 / 0 / 6 |
| AZ | 9 | 0 / 2 / 2 | 0 / 1 / 2 | 30 | 0 / 5 / 8 |
| CA | 52 | 0 / 18 / 35 | 0 / 13 / 41 | 40 | 0 / 7 / 32 |
| FL | 28 | 0 / 3 / 9 | 0 / 3 / 10 | 40 | 0 / 5 / 12 |
| GA | 14 | 4 / 0 / 5 | 2 / 0 / 6 | 56 | 10 / 0 / 22 |
| HI | 2 | 0 / 0 / 2 | 0 / 0 / 2 | 25 | 0 / 0 / 25 |
| IL | 17 | 1 / 1 / 5 | 1 / 0 / 5 | 59 | 5 / 4 / 15 |
| LA | 6 | 1 / 0 / 1 | 0 / 0 / 0 | 39 | 5 / 0 / 9 |
| MA | 9 | 0 / 0 / 1 | 0 / 0 / 0 | 40 | 0 / 0 / 3 |
| MD | 8 | 2 / 0 / 4 | 1 / 0 / 5 | 47 | 10 / 0 / 25 |
| MI | 13 | 0 / 0 / 2 | 1 / 0 / 1 | 38 | 2 / 0 / 3 |
| MO | 8 | 0 / 0 / 1 | 0 / 0 / 1 | 34 | 2 / 0 / 3 |
| MS | 4 | 1 / 0 / 1 | 0 / 0 / 2 | 52 | 9 / 0 / 12 |
| NC | 14 | 0 / 0 / 1 | 0 / 0 / 1 | 50 | 0 / 0 / 9 |
| NJ | 12 | 1 / 0 / 5 | 0 / 0 / 4 | 40 | 1 / 2 / 16 |
| NM | 3 | 0 / 1 / 3 | 0 / 1 / 3 | 42 | 0 / 17 / 32 |
| NV | 4 | 0 / 0 / 3 | 0 / 0 / 3 | 21 | 0 / 2 / 10 |
| NY | 26 | 0 / 3 / 10 | 0 / 2 / 11 | 63 | 2 / 4 / 26 |
| OH | 15 | 0 / 0 / 1 | 0 / 0 / 0 | 33 | 1 / 0 / 1 |
| PA | 17 | 1 / 0 / 2 | 0 / 0 / 2 | 50 | 2 / 0 / 4 |
| SC | 7 | 0 / 0 / 1 | 0 / 0 / 0 | 46 | 2 / 0 / 5 |
| TN | 9 | 0 / 0 / 0 | 1 / 0 / 1 | 33 | 2 / 0 / 3 |
| TX | 38 | 0 / 10 / 18 | 0 / 9 / 24 | 31 | 0 / 7 / 18 |
| VA | 11 | 0 / 0 / 2 | 0 / 0 / 1 | 40 | 0 / 0 / 10 |
| WA | 10 | 0 / 0 / 1 | 0 / 0 / 0 | 49 | 0 / 0 / 4 |
| WI | 8 | 0 / 0 / 1 | 0 / 0 / 0 | 33 | 1 / 0 / 2 |

Totals: senate consensus maps have 61 Black-majority, 59 Hispanic-majority and 360 minority-majority districts across 48 states.

---

## For AI agents (detailed)

- Code: `redistricting_addons/race.py` (`fetch` builds `site/data/race/<ST>.json` from the P.L. 94-171 legacy files, `report` writes `site/data/race/report.json`). Fields and definitions are in its docstring. Black, Asian and AIAN are "any part" counts (alone or with other races, Hispanic included); `minority` = VAP minus non-Hispanic White alone; "majority" = share of VAP > 0.5.
- Sampler: `ensemble.plan_stats` adds `race` when `g.race` is set; `batch.job` and `legislative.job` attach it whenever the file exists. `summarize` writes `race.<group>.majority_districts_histogram` and `sorted_share_quantiles` only when every sample has it; `reference` adds `race.mm_<group>.pct_at_or_below`. Tests: `tests/test_race.py` (includes a check that measuring never changes the sampled maps).
- Coverage: ensembles finished before 2026-12-11 have no race statistics (they store per-district stats, not assignments). Runs started after this commit get them: the state-house runs still to start, the follow-up reruns, and any congressional rerun. The house runs already in progress were loaded before this code and will not have it.
- Enacted maps are approximated by block-group centres (`current` in `site/data/<ST>.json`), as elsewhere in the repo; plan labels are in each state's `current_meta`.
- Not done: opportunity districts (racially polarised voting / ecological inference), and Black alone vs any part sensitivity.
