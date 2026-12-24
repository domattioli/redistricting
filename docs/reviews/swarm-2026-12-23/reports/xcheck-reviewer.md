# Cross-check by `pipeline`: sync branches and pull request #3 review (base development d6d7249; nothing pushed)
## Part A. Command: `python -m pytest -q -p no:cacheprovider tests/<file>`
- **test/sync-script 2a189ab: APPROVE.** Tests only. 37 passed, exit 0. I planted 21 faults: 13 caught, 8 missed. Miss that matters: stale files in subfolders of `site/data/layers/` no longer deleted (`recursive=False` on that `mirror` call). Same deletion hits #3's 132 files; no test pins it. Other misses: 2 `__pycache__` filters, 2 print limits, final newline of SYNC.json, second `<meta charset>`, missing method file.
- **fix/sync-check-first ab5dea3: CHANGES (one line; no regression, development does the same).** 7 passed, exit 0. Development's script: 6 failed, 1 passed, exit 1, for stated reasons (files already written, or exit 0 where refusal expected). Commit message promises refusal when source commit cannot be read; two cases get through, `scripts/sync_from_research.py:160-161` (`git()` at :98 ignores exit code):
  - source is `git init` with no commit: exit 0, 13 files changed, SYNC.json `"commit": "HEAD"`.
  - plain export inside another git repo: exit 0, 13 files changed, SYNC.json holds other project's hash (dirty flag true).
  - Tried in scratch: `rev-parse --verify HEAD`, plus `--show-toplevel` must equal source. Both refused, 0 files changed, 52 of 52 sync tests pass.
  - Held: missing/empty data or package folder, empty layers/regions folder, destination file that is a folder, git missing: exit 1, 0 files changed (development wrote 4 to 13). Limit: write error mid-pass (file size limit) still leaves 7 files changed, SYNC.json old.
- **fix/sync-unknown-option 42dba23: APPROVE.** 8 passed, exit 0. Development's script: 8 failed, exit 1 (real sync ran). `--dryrun`, `--help`, `-n` before path; `--dryrun`, `--DRY-RUN`, `--`, `-h`, `-n` after path: exit 1, 0 files changed. `--dry-run` works before, after, twice.
- All three merged: no conflict, 52 passed, exit 0. Full suite with them: 71 passed, 1 failed (known missing Census file).
## Part B. pr3.md claims, own scripts, `pr/3` bdd43e6
1. CONFIRMED. `verify_site.py`: development exit 0, 25 ok. Development + #3 exit 1, 24 ok, `FAIL draw: ?region=PA`, 404 on `PA+.county20.json` and `sci/PA+.json`. One run each. CT and AK files are absent; their browser 404s NOT RECHECKED.
2. CONFIRMED. 45 over cap: 15 states x 3 files, label lists identical per state (OH 1,550 vs 1,137). New: 3 CA files store cap 3,965; shipped ensemble median is 3,956.
3. CONFIRMED. 616 index entries with agreement data, same 9 over gate, all 50,000 moves in file vs 100,000 or 200,000 in index. 4 honestly marked failed.
4. CONFIRMED. `removed: 132`, all `layers/geo/`; hook lines gone from 3 pages; control 0. Sync fixes above do not prevent it.
5. CONFIRMED. 54.2 vs 225.9 MiB, 2,026 files, 100,354,948 packed bytes (review: 100,358,518), `layers/geo` 89.2 MiB, largest file 8.9 MiB.
6. CONFIRMED. Network off, empty cache: exit 4 on #3 and on merge; development collects 20 tests, exit 0.
7. Quotes: all exist at cited lines. Pennsylvania shares CONFIRMED (Census graph 2024: 98.3 %). Massachusetts CONFIRMED against paper abstract ("several of the elections studied"). Three need correction:
   - Texas "median is 18": true in 3 of 4 graph/county variants; plain Census graph gives 19. North Carolina 6: true in all 4.
   - "Well below every neutral version": 221 vs 228 to 233 correct, no interval given, but direction holds: 221 or fewer in only 0.1 to 1.4 % of summed random draws, 14 variants, states drawn independently. Add interval; claim not refuted.
   - Voting Rights Act note: absent from panel and HIGHLIGHTS, but present at `README.md:37`, `docs/METHOD.md:149`. Constitution does not say where. Suggestion, not proven breach.
- Stored maps GA, MN, OR, SC: 140 maps, 0 bad, worst deviation 0.9997 %. All other pr3.md claims: NOT RECHECKED.
