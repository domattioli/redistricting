# The whole US playground: plan and interface

## Goal

One page where a visitor switches constraints on and off and watches the map answer. Every mix gives a real map,
or the page says why it cannot.

## Plan

1. Build a coarse graph: about 25,000 units. A unit is a connected group of 2020 block groups that share a state, a
   county and a city or town. Constraints are weights on the edges between units, so one solver handles every mix.
2. Solve in a Web Worker: seed (the chosen algorithm), balance people, keep every piece connected, move border units.
3. Page: control panel, map on a canvas, score with a goal, comparison with today's map, share link.
4. Click a state: same controls, on that state's units (later its block groups).
5. Tests: every single constraint and a pairwise cover of all mixes; link round trip; page on desktop and phone.

## Files

| File | Holds |
| --- | --- |
| `scripts/build_play_graph.py` | builds `site/data/play/` |
| `site/data/play/us.json` | the unit graph |
| `site/data/play/shapes.json` | unit outlines, quantised |
| `site/data/play/SOURCES.md` | source, date and licence of every input |
| `site/play/engine.js` | the solver, plain script, no DOM; runs in a Worker and in Node |
| `site/play/view.js` | colors, ragged districts and the reasons for a shape, plain script, no DOM |
| `site/play/index.html` | the page |

## Unit graph (`us.json`)

Numbers are JSON arrays. All per-unit arrays have length `n`, all per-edge arrays length `m`.

- `states`: list of `[abbr, name, seats]`, 50 entries, the order of `national.json`.
- `n`, `x`, `y` (kilometres, the frame of `national.json`), `pop`, `area` (km²), `state`, `county` (index into
  `counties`, list of `[fips, name]`), `place` (index into `places`, list of names; -1 outside any city or town),
  `today` (district 0..434 of the 2026 map), `votes_d`, `votes_r` (2024; measuring only).
- `m`, `a`, `b` (unit indices), `km` (length of the shared border; 0 for a water link),
  `water` (1 if the edge crosses a river or lake), `ridge` (1 if it crosses a watershed boundary),
  `sci` (Facebook friendship strength of the two
  counties, 0..1), `flow` (commuting between the two counties, 0..1). A field whose data could not be had is left out, and the
  page then does not offer that constraint.

## Engine interface (`engine.js`)

Global `PlayEngine` (also `module.exports`).

```js
Object.assign(usJson, PlayEngine.outlines(usJson, shapesJson)); // optional: true area, centre and spread of each unit
const g = PlayEngine.load(usJson);                    // once
const run = PlayEngine.solve(g, opt);                 // a generator
for (const s of run) { s.labels /* Int16Array(n) */; s.progress /* 0..1 */; s.stats; }
PlayEngine.stats(g, labels, k);
```

`opt = { k, algorithm, weights: {state, county, city, water, ridge, social, flow, compact, today}, size, tolerance, seed, stateOnly }`

- `k`: number of pieces, 2..1000. `seed`: integer; the same `opt` gives the same map.
- every weight 0..1; 0 = no effect. `state` = 1 means no piece crosses a state line (seats are shared out by
  Huntington-Hill); if `k` < 50 whole states are grouped instead.
- `size`: 0 = equal people, 1 = equal land area, between = blend of the two.
- `tolerance`: largest allowed difference from the equal share, default 0.02.
- `stateOnly`: state index, or -1 for the whole country.
- `algorithm`: `bisect` (recursive bisection), `power` (power diagram), `short` (short borders), `counties`
  (counties first), `straight` (straight cuts), `mesh` (from a mesh), `anneal` (state solver: join two neighbours and
  cut them again, many times).

`stats = { people_min, people_max, max_dev, pieces_ok, counties_split, cities_split, states_crossed, border_km,
compactness, moved_share, seats_d, seats_r, notes: [string] }`

- `moved_share`: share of people whose piece differs from today's district, after the best match of numbers.
- `notes`: plain sentences about a constraint that had no effect or contradicts another. The page prints them.

Every returned final map has: exactly `k` non-empty pieces, each connected over the edges, people within
`tolerance` of the share (or a note that says by how much it could not).

- `state_dev`: when no piece crosses a state line, the largest gap from the equal share of the piece's own state; otherwise
  null.
- `outlines()` puts Alaska and Hawaii back at their true size and place. Without it a piece of one unit is rated as a circle.
- `compact` makes every border longer in the solver's sum, so it pulls toward short borders.

## Colors that stay

The page used to choose all colors again for every half-made map, so the whole map flashed while the solver worked.
`PlayView.colors()` starts from what is on screen: a district keeps the color that covers most of it, and only gives way
when a neighbour has the better claim. Half-made maps are drawn at most every 0.4 seconds, and not at all with
`prefers-reduced-motion`. `tests/test_play_view.js` counts the color changes during a run.

## Games and scores

Each game but Free play switches on its own rules (`CHALLENGES` in the page). The daily puzzle always starts from seed 0 with
"Join and re-cut", so everyone sees the same map on a given day. "Equal" is measured inside each state when there are 435
districts and none crosses a state line. Best scores from before December 25, 2026 came from another solver; the page keeps
new ones under `play-best2-` and leaves the old ones alone. Links from before that date open with the same settings, but the
solver draws a different map for them.

## Script versions

Browsers keep a script for hours. The page asks for `engine.js?v=...` so that nobody runs a new page with an old solver. After
a change to `engine.js`, `view.js` or `worker.js` run `node scripts/stamp_play_files.js`; a test fails until you do.

## Rules

No party, race or incumbent data in the solver. `votes_*` are read only by `stats`. No map is called fair.
