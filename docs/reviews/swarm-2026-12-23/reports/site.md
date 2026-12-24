# site agent: 13 branches pushed, none unfinished. Base origin/development d6d7249. No PR, no merge.
The hold arrived after fix/state-switch-race was finished; the later branches below were already pushed by then.
Command per branch: `heavy timeout 110 python -m pytest <test file> -q`. "Before" = same test with the development version of the changed file.
Synced = file copied from the research folder. Each synced fix is alone on its branch; the next sync removes it unless it is also made upstream.

## Tests of existing behaviour (pass on development as is)
- test/site-data-integrity 764169b, tests/test_site_data.py: 363 passed, exit 0. Mutation check: 6 of 7 damaged copies caught; the changed river pair in a layer file was not.
- test/site-page-loads 304592e (3 commits), tests/test_site_pages.py: 40 tests. The last commit closes the browser per file; before it, 25 tests of other files errored in a combined run.

## Fixes, not synced
- fix/verify-site-hidden-errors eab9e66, scripts/verify_site.py + tests/test_site_verifier.py. A site copy with a dead script host and a solver crash: old script "ALL OK" exit 0, new script 5 FAIL lines exit 1. Real site: ALL OK, exit 0. Test: before 5 errors (the old script cannot be imported, so this is weak proof; the broken copy is the real proof), after 5 passed.
- fix/embed-docs-match-site 8f9763f, embed/README.md, embed/manifest.json + tests/test_embed_docs.py. The documented CSP blocked skin.css, fonts and landing pictures; file count (51 with DC, really 50) and sizes were wrong. Before 8 failed, after 8 passed.
- fix/landing-slider-claim 91a646a, site/index.html + tests/test_site_landing_text.py. "How many people must move" contradicted the slider page. Before 1 failed, after 1 passed. Text check only.

## Fixes, synced (site/fair-lines/index.html unless named). Exit 1 before, 0 after, for each
- fix/fair-lines-phone-layout da8e348, test_site_phone_layout.py: phone width 980 instead of 390. 1 failed 3 passed -> 4 passed.
- fix/state-switch-race 8c005c0, test_site_state_switch.py: late Ohio file replaced Wyoming; an old solve drew on the new state. 2 failed -> 2 passed.
- fix/stop-keeps-scorecard 92a44a0, test_site_stop.py: after Stop the card said 0.09%, the map had 2.18%. 1 failed -> 1 passed.
- fix/fresh-start-empty-district ed6c752, test_site_fresh_start.py: random starts ended with an empty district (Nevada 4 of 60 bad, Utah 2 of 60). 3 failed 1 passed -> 4 passed.
- fix/slider-population-balance 8917774, test_site_slider_balance.py: Virginia slider gaps 19 to 27%, Texas 4 to 6%; moved centres too. 4 failed -> 4 passed.
- fix/official-gap-claim d9e24d7, test_site_official_gap_text.py: "within about 2%"; New York is 3.13%, California 2.43%. 1 failed -> 1 passed.
- fix/draw-region-district-number 8443866, site/draw/index.html, test_site_region_districts.py: New Jersey 5 shown as "official 22". 3 failed 1 passed -> 4 passed.
- fix/national-solve-restart c32b2b3, test_site_national_solve.py: Stop showed the earlier solve; two clicks started two solvers. 2 failed -> 2 passed.

## All 13 merged locally (no conflicts, not pushed)
- `pytest tests/test_site_*.py tests/test_embed_*.py -q`: 439 passed, 87 s, exit 0. That is over the 60 s target.
- `python scripts/verify_site.py`: 25 ok, ALL OK, exit 0 (run before the last test-only commit). `pytest tests/test_redistricting.py tests/test_staple.py -q`: 19 passed, 1 failed (test_default_population_is_2020, missing data file, same as baseline).

## Open findings, not fixed
- Fresh start: Alaska at 8 seats was still bad in 8 of 30 cases after 8 starts. With animation, a bad start can polish for about 35 s (500 steps at 70 ms, computed) before the retry.
- STATUS.md (not my file) repeats the 2% claim and says "50 states plus DC"; no DC file ships. Slider sentence says "about as few" links where the official map has fewer (IN, WV, MT).
- "X County" is wrong for Louisiana, Alaska and Virginia cities. Draw "at most" budget overshot in 1 Oregon run (10.4% of 10%).
- Wording for the operator: "fair map", "How far from fair?" and "Gerrymander brush" imply a judgement. No wording found that favours a party.
- Open: should the synced fixes land, and who makes them upstream? Should the landing page use the vendored fonts too?

## Not checked
- Firefox, Safari, real phones; a whole-country solve to its end; the jsDelivr recipe (its docs gave me both 50 MB and 150 MB as package limit; the repo is 56.9 MB). No other agent's work cross-checked.
