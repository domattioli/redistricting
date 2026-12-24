# reviewer: two pull request reviews, sync script tests, two sync fixes

Full reviews: `/tmp/claude-0/s/074746510438/scratchpad/swarm/reports/pr3.md` (49 lines), `/tmp/claude-0/s/074746510438/scratchpad/swarm/reports/pr5.md` (22 lines). Nothing posted. No contributor branch touched. Worktree detached, clean.

## Verdicts
**Neutral ensembles pull request (#3, bdd43e6): merge after named fixes, into `development`, not `main`.**
Sound: all 1,272 stored maps valid by my own recount (0 bad, worst deviation 1.0000%); 76% / 29 of 44 confirmed; Rhode Island rebuilt identical; merge clean; 310 tests pass on development + #3 (exit 0, cached Census file). Blockers:
1. Breaks `scripts/verify_site.py`: development ALL OK, with #3 exit 1 (`?region=PA` loads `PA+` files, HTTP 404). 3 runs same.
2. 45 social-ties maps (3 kinds x 15 states) are unoptimised random start, over own compactness cap, labelled as optimised. Summary totals rest on them.
3. 9 sampler runs marked passed in index; shipped files fail PR's own gate. Site shows no warning.
4. Our sync deletes 132 files (`site/data/layers/geo/`) and hook lines on 3 pages. Proved on scratch copy; control run on development deletes 0.
5. Size: 95.7 MiB new packed objects, tree 54 to 226 MiB.
6. Tests download at collection; offline: exit 4, nothing runs.
7. Wording beyond data or not neutral: Massachusetts, Pennsylvania "99%" (ties; fails on Census graph for 2024), "packs Democratic voters", "Long arms out of Chicago"; Voting Rights Act scope note missing.

**Paper plan pull request (#5, 3394506): merge after named fixes, with or after the consensus-map pull request (#4).**
Cites files absent from `main` and `development`; records owner decisions with no evidence here; "strongest finding" has no number (my recount: outlier verdict differs in 10 of 132 state-elections, 8 of 44 states).

## Branches pushed (each from development d6d7249)
| Branch | Commit | Files | What |
|---|---|---|---|
| `test/sync-script` | 2a189ab | `tests/test_sync_script.py` (new) | 37 tests, sync script unchanged |
| `fix/sync-check-first` | ab5dea3 | `scripts/sync_from_research.py`, `tests/test_sync_check_first.py` (new) | check everything before first write |
| `fix/sync-unknown-option` | 42dba23 | `scripts/sync_from_research.py`, `tests/test_sync_options.py` (new) | mistyped option no longer starts real sync |

- **Tests.** `python -m pytest tests/test_sync_script.py -q`: 37 passed, 3.5 s, exit 0, on development as is. Fake source checkout + script copy in tmp; real checkout never written. Covers file set, verbatim copies, second run no-op, dry run writes nothing and predicts real run, source only read, stale files removed, page rewriting (3 shipped pages reproduced byte for byte), abort on changed fetch strings, 50 MiB limit, `SYNC.json`. 10 deliberate defects put in script: each caught by at least 1 test.
- **Bug 1: half-written sync.** Changed fetch string in draw page, regions page without charset tag, or oversized layer: script stopped after writing new data, `SYNC.json` still old commit. Missing data or package folder in source: deleted all of `site/data/*.json` or `redistricting/*.py`, exit 0. Source without git: empty commit recorded. Fix: full dry pass before real pass; refuse empty managed folder; refuse unreadable commit. `python -m pytest tests/test_sync_check_first.py -q`: before 6 failed, 1 passed, exit 1; after 7 passed, exit 0.
- **Bug 2: `--dryrun` ran for real.** Unknown options ignored; `--help` plus path too. Fix: stop with usage text. `python -m pytest tests/test_sync_options.py -q`: before 8 failed, exit 1; after 8 passed, exit 0.
- **Together.** All 3 merged on development in scratch clone: no conflict. `python -m pytest tests -q`: 71 passed, 1 failed (`test_default_population_is_2020`, missing Census file, same as baseline), 7.8 s. No other fix/test/docs branch on origin at time of check touches sync script.

## Found, not fixed
- **Next sync drops local page edits.** Commits fa31109 and eddcf8a edited synced pages here (shared style sheet, theme script, back link, copy, draw pocket filling, regions simulator). Unless same edits exist upstream, sync overwrites them. Upstream private: not checked. Breaks Principle V as written.
- Sync removes any file under managed folders, also files never synced. Documented behaviour, so not changed.
- Guard checks known fetch strings only; new fetch added upstream goes unnoticed.

## Questions for operator
1. Neutral ensembles pull request adds about 96 MB to history for good. Ship all map data, or only what panel needs?
2. Paper plan says owner decided: measure race data only, owner is full co-author. True?
3. Are page edits in fa31109 and eddcf8a also in SegmentAnyMesh? If not, port before next sync.
4. Measuring race data next to "Voting Rights Act out of scope": amend constitution or drop from plan?

## Not checked
Friendship-index licence (site blocked by session network); river, lake, ridge values; 50-state social-ties maps; reel scripts; states sampler statistics; rebuild of states larger than Rhode Island; other Python versions; sync against real SegmentAnyMesh; `verify_site.py` on my branches (no site file changed). Consensus-map pull request (#4) not reviewed, only used to check plan's numbers.
