# State legislatures

Neutral maps and a consensus map for every state senate and state house, the same way as for Congress.

## In short (for people)

- **State senates:** 48 states have neutral maps and a consensus map (320 runs). Only 183 runs passed the check that two independent runs agree; the rest get rerun with runs twice as long.
- **Missing:** Alaska and North Dakota have no senate maps yet (no balanced map at 1%; they move to 5%, the usual allowance for legislatures). Six at-large states (AK, DE, ND, SD, VT, WY) lack 4 of the 7 map types because their geographic layers were never built. All of this is queued.
- **State houses, three kinds:**
  - **Same as the senate:** AZ, ID, MD, NJ, ND, SD and WA elect house members from the senate districts. No separate house map. MD, SD and ND cut a few districts smaller, so this is close, not exact.
  - **Nested by law:** in AK, IL, IA, MN, MT, OR (2 per senate district) and OH, WI (3) the law puts house districts inside senate districts. Their house map is the senate consensus map cut into equal pieces. Nevada and Wyoming nest only by habit and are drawn freely (the owner: split only where the law requires it).
  - **Drawn freely:** the other 34 states. Running now on 2 cores; several days.
- **Rough spots:** Montana's block groups are too big to cut some senate districts into close halves (worst gap 11.6% before the 2026-12-10 fix). New Hampshire and Vermont elect several members from some house districts; we draw single-member districts there.
- **Order of work:** state houses, then the queue (layers and maps for the at-large states, AK and ND at 5%, longer reruns of every failed map, nested houses rebuilt). It resumes after a restart.

## For AI agents (detailed)

- Code: `redistricting_addons/legislative.py` (`SEATS`, `NESTED_HOUSE`, `NESTED_SPLIT`, `--free-nested`, `--failed --longer`), `redistricting_addons/nested_house.py`.
- Data: `site/data/legislative/<chamber>/ensembles/<ST><suffix>.json` + `ensembles/maps/` + `ensembles/index.json` (pass/fail per scheme; errored runs are absent and a run without `--redo` fills them); consensus `site/data/legislative/<chamber>/consensus/<ST>.staple.census.json`; nested houses `site/data/legislative/house/consensus/<ST>.nested.census.json`. Tolerances per state in `site/data/legislative/chambers.json` (AK and ND senate set to 0.05 by hand, with a `note`).
- `--chamber house --all` skips `NESTED_SPLIT` states. Legal sources in the comment above `NESTED_SPLIT`.
- `nested_house.py`: per senate district `ensemble.tree_seed` on its subgraph, tol 1%, then 5, 10, 20%; score (deviation rounded to 1 point only past 5%, county splits, cut edges); `split_tol` and `max_dev_pct` recorded.
- Runner (outside the repo, `~/.cache/redistricting/geo_runner/`): `legislative_all.sh` (senate then house, 2 workers), then `followup.sh` (geo layers for AK DE ND SD VT WY; senate for those states; house for DE VT WY; `--failed --longer 2` for both chambers; `nested_house --tries 200`). `autostart.sh` (Startup entry `redistricting_autostart.vbs`, approved by the owner 2026-12-05) resumes whichever is unfinished at logon, pinned to cores 14-15 at below-normal priority; done markers `legislative_all_done.txt`, `followup_done.txt`. Remove the Startup entry when both exist.
- Geo layers were built only for states with 2+ congressional districts (`geo_layers.main` default), which is why the at-large states lacked town/school/nature/huc variants.
- Idaho worked example (both chambers, 2026 results): `docs/idaho/README.md`.
