# The whole US playground: plan and interface

## Goal

One page where a visitor switches constraints on and off and watches the map answer. Every mix gives a real map,
or the page says why it cannot.

## Plan

1. Build a coarse graph: about 25,000 units. A unit is a connected group of 2020 block groups that share a state, a
   county and a city or town. Constraints are weights on the edges between units, so one solver handles every mix.
2. Solve in a Web Worker: seed (the chosen algorithm), balance people, keep every piece connected, move border units.
3. Page: control panel, map on a canvas, every rule compared with today's map, share link.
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
  `today` (district 0..434 of the 2026 map), `votes_d`, `votes_r` (2024; measuring only),
  `house26` (435 Democratic shares of the 2026 House vote, null where one party had no candidate; measuring only).
- `m`, `a`, `b` (unit indices), `km` (length of the shared border; 0 for a water link),
  `water` (1 if the edge crosses a river or lake), `ridge` (1 if it crosses a watershed boundary inside a mountain range),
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

`opt = { k, algorithm, weights: {state, county, city, water, ridge, social, flow, compact, today}, size, tolerance, seed, stateOnly, tries }`

- `k`: number of pieces, 2..1200. `seed`: integer; the same `opt` gives the same map.
- every weight 0..1; 0 = no effect. `state` = 1 means no piece crosses a state line (seats are shared out by
  Huntington-Hill); if `k` < 50 whole states are grouped instead.
- `size`: 0 = equal people, 1 = equal land area, between = blend of the two.
- `tolerance`: largest allowed difference from the equal share, default 0.02.
- `stateOnly`: state index, or -1 for the whole country.
- `tries`: 1..20 maps from different seeds, the one that serves the rules best is kept. Only for one state; default 1.
- `water`: a border on water earns its length back, may bend, and a border off water costs more. The state solver also makes
  three times as many cuts. Before, rivers were only cheaper: in Pennsylvania 32% of the river length was a border, now about 60%.
- `algorithm`: `bisect` (recursive bisection), `power` (power diagram), `short` (short borders), `counties`
  (counties first), `straight` (straight cuts), `mesh` (from a mesh), `anneal` (state solver: join two neighbours and
  cut them again, many times).

`stats = { people_min, people_max, max_dev, pieces_ok, counties_split, metros, metros_split, metros_over, states_crossed, border_km,
compactness, moved_share, seats_d, seats_r, notes: [string] }`

- `moved_share`: share of people whose piece differs from today's district, after the best match of numbers.
- `notes`: plain sentences about a constraint that had no effect or contradicts another. The page prints them.

Every returned final map has: exactly `k` non-empty pieces, each connected over the edges, people within
`tolerance` of the share (or a note that says by how much it could not).

- `state_dev`: when no piece crosses a state line, the largest gap from the equal share of the piece's own state; otherwise
  null.
- `outlines()` puts Alaska and Hawaii back at their true size and place. Without it a piece of one unit is rated as a circle.
- `compact` makes every border longer in the solver's sum, so it pulls toward short borders.

## States of your own

`PlayEngine.makeStates(g, { way, n, seed })` is a generator like `solve`. Its last value has `labels` and `states`
(`[code, name, seats of 435]`, the form of `us.json`). Load the data again with these two fields in place of `state` and
`states`, and every rule, figure and seat count works inside the new states. The page and the worker keep one such graph
per set of states. `n` is 2..100.

- `city`: the biggest city of each of today's states is a center; every county joins the center that is nearest by land.
  Above 50 the next biggest cities follow, below 50 the biggest come first.
- `capital`: the same with today's capitals. Below 50 the capitals of the states with the most people come first.
- `ties`: counties join the neighbours they share the most Facebook friends and commuters with. The smallest group joins first.
- `even`: the usual solver, with equal people in each state.
- `mine`: the map on screen. "Make these my states" turns any whole-country map of up to 100 pieces into states; the address then
  also holds the rules, land or people, and the way of drawing that made it.

Names of new states, in this order:

1. The old name, if the state keeps at least half of an old state's people and little else.
2. The city, if one metro has at least 45 % of the people (Los Angeles, Houston).
3. A name in use for the two old states it joins (Cascadia, Dakota, Absaroka).
4. A name from the list `HEARTS` in `engine.js`: about 390 names, each with its home county. They are states once proposed, old
   colonies and provinces, regions, rivers and mountains, Native nations, and presidents and founders. The home county must lie near
   the middle of the new state, in an old state with at least a fifth of its people.
5. A blend of the old names (Missonois), or the old name with a direction (Southern Florida).

No name is used twice. The fifth item of each state says what a name from the list stands for, and the page shows it when the state is
open. A home county is a point for the toy, not the border of a region or of a nation's land. Main sources of the names: Wikipedia's
[List of state partition proposals in the United States](https://en.wikipedia.org/wiki/List_of_state_partition_proposals_in_the_United_States),
and its articles on the colonies, regions and nations.

Only `even` makes states of equal size. The others are as unequal as the country is. No votes are read.

Three sizes of the House: 435; the Wyoming rule (people of the country divided by the people of the smallest of today's
states, 573 seats); and one seat for every 280,675 people, the average of the 1930 count, the first after the Reapportionment
Act of 1929 kept the House at 435 (1,178 seats). Source of the average: U.S. Census Bureau, Average Population Per Seat, 1910 to
2020. The 1910 average, 210,328, would give 1,573 seats. Seats go to states by the formula in use since 1941 (Huntington-Hill), at
least one each. With 1,178 districts some have only about 20 units, and the worst one is 2.4% off its share instead of 2%.

In the address, `own=city:50:0` is way, number and seed, and `only=1` shows the states without districts.

## What the solver sees

`PlayEngine.sizes(g, opt)` gives, before any district is drawn, `width` (per unit: how wide a round district around it must be to
hold one share, in km) and `price` (per edge: how many times more a border costs there under the rules). The button "Show what the
solver sees" opens six layers, one for each thing that shapes a district. It follows the number of districts, people or land, the
state and every rule.

- **People**: the width.
- **Rivers and ridges**: the major rivers and the mountain ridges. The data has only a yes or no for each border, so the solver counts
  every major river the same and the layer draws them the same.
- **Lines**: state lines, county lines, metros that fit in one district (`whole`), and metros that are too big for one.
- **Ties**: commuting across county lines, or friendships when only that rule is on.
- **All rules**: `price`, the borders that all rules together make cheap.
- **Result**: the finished borders, colored by the first rule that is on and that the border keeps. A tap on a border gives the shares
  for that pair of districts. The page compares the border with the lines; it does not know which rule decided in the solver.

What belongs to a rule that is off is drawn faint, and the legend says so.

With few districts the width is measured at some units and filled in from neighbours for the rest.

The river rule is shown as the share of the river length that is a border, not as the share of the borders that is on a river: the data
has only the larger rivers, in Ohio 2% of all possible borders, so the second figure stays near 0 whatever the solver does.

## DomI

`domi.js` is the guide in the corner: a tour of five steps, four questions, and one text for every control, shown when a visitor uses
it while the bubble is open. The texts are written by hand and read the figures on screen. There is no AI model behind it and nothing leaves the
page. It greets once (`localStorage`, key `domi`). A new control needs a line in `TOPICS`; a test fails for a rule without one.

## Colors that stay

The page used to choose all colors again for every half-made map, so the whole map flashed while the solver worked.
`PlayView.colors()` starts from what is on screen: a district keeps the color that covers most of it, and only gives way
when a neighbour has the better claim. Half-made maps are drawn at most every 0.4 seconds, and not at all with
`prefers-reduced-motion`. `tests/test_play_view.js` counts the color changes during a run.

## What the page shows

A visitor picks a state (a tap on the map, the list, or a town) and that state is drawn alone, in about a second. Every rule has a
switch and a bar that compares the map with the real one; the line under the map says what the last change gave and what it cost.
The rule that was pressed last draws its lines on the map (`lens`), and dotted lines are the borders from before the change (`ghost`).
There is no score, no game and no daily puzzle: they hid what the rules do. Old links still open; the game in them is ignored.
"Equal" is measured inside each state when there are 435 districts or more and none crosses a state line.

## Script versions

Browsers keep a script for hours. The page asks for `engine.js?v=...` so that nobody runs a new page with an old solver. After
a change to `engine.js`, `view.js`, `worker.js` or `domi.js` run `node scripts/stamp_play_files.js`; a test fails until you do.

## Rules

No party, race or incumbent data in the solver. `votes_*` and `house26` are read only by `stats`, `pieceStats`, `congress` and `leads`.

### Who would win

`congress(g)` spreads the 2026 result of each district over its units: a unit keeps its lean of 2024, and all units of a district
move by the same step in log odds until the district has its real result. `leads(g, labels, k, 2024 | 2026)` counts who is ahead
in each piece. On today's lines this gives the official results: 260 to 175 in the House and 312 to 226 electors. The page counts
electors as seats plus 2 for each state, winner takes all, plus 3 Democratic ones for Washington, DC; and two senators for the party
with more House votes in a state.

 No map is called fair.
