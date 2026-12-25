# Review of the demos before the playground

Three reviewers who did not see each other's notes; a fourth checked every item. Pictures: `docs/img/review/`.

| # | Verdict | Decisive proof | Corrected wording |
|---|---|---|---|
|1|C|draw scorecard after "Draw me a map" shows numbers only, no win/lose; localStorage `{}` |No goal, score, challenge or best score. (A solver-vs-official comparison exists, with no verdict.)|
|2|O|: first tap paints a district red at once. Accept/Cancel top = 856 of 844. "Finish my map" is at y=1321, also off screen|Phone draw: the first tap paints a district, but "Accept district" is below the fold (856/844). Until one is accepted, "Finish my map" is grey; its tooltip does not say why.|
|3|C|Accept one, reload: "17 districts left" again, no dialog; no share/save button in DOM|As drafted. Leave-and-Back was not re-run; reload was.|
|4|C (narrow)|calc.py rerun: NY 3.13%, 88 districts in 22 states in pieces, split counties 401 vs 257; rendered Method list on regions/ has no caveat|Whole-US page compares block-group rebuilds of official maps with solver maps and never says so. State, draw and fair-lines pages do say it.|
|5|O / part W|site/data/play/SOURCES.md EXISTS and lists sources and licences (incl. official maps), but for the playground data only. README.md:45 promises a per-toy SOURCES.md. draw/ page text has no source line and only one link (home)|Draw page shows no source or licence. State and regions pages do not credit or license the official maps. The one SOURCES.md (data/play/) is not linked from any tool page checked; the official-map source states no licence (STATUS.md).|
|6|O|: fair-lines tap gives district, people, county. Regions "Across states" tap gives district people and cities. "New districts" tap gives state only; state/ phone tap: #tip display none; draw Official tap jumps to "Your map"|No district facts on tap in regions "New districts", state/ (phone) and draw/. Works on fair-lines and "Across states".|
|7|O|: about 16 controls before the map (not 30); about 35 on the whole page. "loaded PA: n=10173, k=17, ideal=764,865" is visible|Draw is a cockpit: about 16 controls before the map, about 35 in all, jargon (λ, PP, carve, seeds), debug log shown.|
|8|C|state/ table headers: borders, counties split, people who change. No gap, no compactness; no page counts cities split|As drafted. Compactness does exist on draw and fair-lines.|
|9|O|: draw trails have only a checkbox label "show centres & trails"; state "One map" has black district borders and no numbers; star legend is `<caption hidden>` (state/index.html:102). The colour rule is stated in text|No visual legend for trails/rings, sea-link dots or the red star (star has no visible explanation at all). State maps have no district numbers.|
|10|C (reword)|"State College", "State College, PA", "Hoboken", "19104" give "Not found"; Chicago, Ithaca, Ann Arbor, Boulder work. 3,702 options include 3,143-odd counties and 50 states, so only a few hundred cities|Find my place knows states, counties and a few hundred cities; no ZIPs. Answer names the (new) state, with no pin for the place .|
|11|O|Recomputed: official 223-212, solver 231-204 (2020); 2024 202-233 vs 203-232. fair-lines shows the official split per state ("9 D · 8 R") but not nationally. Labels say "DISTRICTS WON · 2020 VOTES"; "Projected seats" is draw only|National House line is for solver maps only, no official figure beside it (223-212). Draw calls presidential votes "Projected seats".|
|12|O|numbers.json, 44 states: county splits mix 348 vs solver 257, county 168, mesh 292, short 569, cuts 838 (worse than 3 of 5 in total, median state only 2 of 5). 4 of 5 share one search (state/index.html search()). Method already says "A combined map is a middle, not a better map"|STAPLE inputs are not independent (4 of 5 share one search) and the page does not say this plainly; in Pennsylvania the Combined map splits 21 counties vs 8-14 for several inputs. The page does explain what Combined is.|
|13|O / part W|Keep seats: after tap scrollY=1193, map bottom at -589 : confirmed. Rows are NOT identical: state-size column 1.14× vs 68.5× after a draw ; the other three columns match, unexplained|"Keep today's House seats" redraws off screen. "New states" and "Across states" share district, border and county figures (same 435 districts); Method says so, the table does not.|
|14|C|history.length 3 before and after two view changes; Back goes to index. No reset/start-over button on regions/|As drafted (checked on regions/).|
|15|C|, ;  shows tab "No states", live page says "Across states"|As drafted. Desktop fits all three cards; "unreadable" refers to the UI text inside thumbnails.|

## Suggested ranking
1. 3 (work lost)
2. 2 (phone Accept off screen)
3. 4 (unlabelled official comparison)
4. 5 (attribution/licence; CC BY-SA data on draw page with no credit)
5. 1 (no goal)
6. 10 (find my place)
7. 13 (keep-seats off screen; drop the "identical rows" bug)
8. 15 (front page)
9. 7 (cockpit)
10. 6 (tap facts)
11. 11 (vote labels)
12. 14 (Back)
13. 9 (legend)
14. 8 (metrics)
15. 12 (STAPLE wording)

## Limits
- "Cities split nowhere" checked from page text and tables, not every code path.
- Back and Start over were tested on regions/ only.
