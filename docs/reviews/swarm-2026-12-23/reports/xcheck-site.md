# Cross-check of `site` by `solver`. 13 branches: 10 APPROVE, 3 CHANGES, 0 not reviewed. Base d6d7249, last fetch: no sha moved. Nothing pushed.
Every diff read. Tests: `heavy python -m pytest -q <file>`. "Before" = new test on development's version of changed files. After = exit 0, before = exit 1, always.
| Branch | sha | After | Before (reason seen) | Verdict |
|---|---|---|---|---|
| test/site-data-integrity | 764169b | 363 passed, 5.6 s | test only | APPROVE |
| test/site-page-loads | 304592e | 40 passed, 33.5 s | test only | APPROVE |
| fix/embed-docs-match-site | 8f9763f | 8 passed | 8 failed (CSP, sizes, counts) | CHANGES 3 |
| fix/fair-lines-phone-layout | da8e348 | 4 passed | 1 failed, 3 passed (980 == 390) | APPROVE |
| fix/landing-slider-claim | 91a646a | 1 passed | 1 failed ("people must move" found) | APPROVE |
| fix/verify-site-hidden-errors | eab9e66 | 5 passed | 5 errors, WRONG reason: old script exits at import | APPROVE, see proof |
| fix/state-switch-race | 8c005c0 | 2 passed | 2 failed (Ohio data under Wyoming) | APPROVE |
| fix/stop-keeps-scorecard | 92a44a0 | 1 passed | 1 failed (0.09 shown, 0.986 real) | CHANGES 2 |
| fix/fresh-start-empty-district | ed6c752 | 4 passed | 3 failed, 1 passed (empty district, 11% gap) | CHANGES 1 |
| fix/slider-population-balance | 8917774 | 4 passed | 4 failed (gaps 21.8 to 26.9%) | APPROVE |
| fix/official-gap-claim | d9e24d7 | 1 passed | 1 failed (3 == 2, NY) | APPROVE |
| fix/draw-region-district-number | 8443866 | 4 passed | 3 failed, 1 passed (NM shown as "official 56") | APPROVE |
| fix/national-solve-restart | c32b2b3 | 2 passed | 2 failed (old map shown; 2 solvers) | APPROVE |
**CHANGES 1**, site/fair-lines/index.html:2291: after 8 bad starts LAST map kept, not best. Alaska, 8 seats, `Date.now()` = 1003: gaps 5.9, 100, 224, 21, 100, 100, 164, 100%; page keeps 100% with an empty district. Worse than an earlier start in 4 of 25 runs (8 seats), 7 of 25 (10 seats). Still far better than development (empty district 16 and 17 of 25; now 4 and 7). NV, UT, HI, AZ, AK 5 seats: 0 of 25 bad each. Keep best of 8; test docstring says "must never".
**CHANGES 2** (low severity), index.html:2272: Stop before first frame of a seat change scores old labels with new seat count. Nevada, one JS tick: `kMinus.click(); btnGen.click()` gives pageerror "reading 'add'"; `kPlus` gives "100.00% unequal". Development: no error. Script clicks only; NOT shown that a person can hit it. Otherwise good: 21 stops (NM, HI, NV) match my recount.
**CHANGES 3** (one phrase), embed/README.md:113: DC "has no House district" is untrue; DC elects a non-voting delegate. Say "no voting House seat".
**Verifier proof**: dead script host plus `console.error("ERR_ planted")` in fair-lines: development's script "ALL OK" exit 0, fixed script exit 1 naming both. Clean site: "ALL OK" exit 0.
**Own checks**: state-switch, 10 other sequences: fix right in 9, development in 6; the one wrong on both is the failed download below. Census file: 50 of 50 state totals match. Official gaps recounted: NY 3.13, CA 2.43, TX 1.95%. Solved plans NM 0.094, HI 0.017, NV 0.043%, all contiguous. Wording changes neutral.
**Left over, not blocking**: README.md:23 still says slider "shows how many people must move". Failed state download leaves old map and numbers under new state name (development too). Phone test loads Google Fonts; switch, stop and slider tests use fixed sleeps.
**Not done** (budget hold): my planted-fault sweep, so fault detection of both test branches unproven by me; merged run of all 13 (`site` reports 439 passed, verify_site exit 0; not reproduced); extra phone widths; slider speed with 2000 passes on large states.
