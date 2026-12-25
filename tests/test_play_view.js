'use strict';
// node --test tests/test_play_view.js
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const E = require('../site/play/engine.js');
const V = require('../site/play/view.js');

const MANY = 7; // colors on the page
const D = path.join(__dirname, '..', 'site', 'data', 'play');
const us = JSON.parse(fs.readFileSync(path.join(D, 'us.json')));
Object.assign(us, E.outlines(us, JSON.parse(fs.readFileSync(path.join(D, 'shapes.json')))));
const g = E.load(us), land = us.ga.reduce((a, b) => a + b, 0);

function near(labels, k) {
  const sets = Array.from({ length: k }, () => new Set());
  for (let i = 0; i < us.m; i++) {
    const a = labels[us.a[i]], b = labels[us.b[i]];
    if (a !== b && a >= 0 && b >= 0) { sets[a].add(b); sets[b].add(a); }
  }
  return sets;
}
function paint(labels, k, before) {
  const by = near(labels, k), color = V.colors(by, labels, us.ga, before, k, MANY);
  by.forEach((set, i) => set.forEach(j => assert.notStrictEqual(color[i], color[j], 'neighbours ' + i + ' and ' + j)));
  return Int8Array.from(labels, l => l < 0 ? -1 : color[l]);
}
// Share of the land whose color differs between two pictures.
const moved = (a, b) => a.reduce((t, c, i) => t + (c === b[i] ? 0 : us.ga[i]), 0) / land;

function drawn(opt) {
  const all = [];
  for (const s of E.solve(g, Object.assign({ size: 0, tolerance: .02, seed: 0, stateOnly: -1 }, opt))) all.push(Int16Array.from(s.labels));
  // Ten pictures, evenly spread, the last one included.
  return Array.from({ length: 10 }, (_, i) => all[Math.round((i + 1) * all.length / 10) - 1]);
}
function flashes(maps, k, keep) {
  let screen = paint(maps[0], k, null), sum = 0;
  for (const labels of maps.slice(1)) { const next = paint(labels, k, keep ? screen : null); sum += moved(screen, next); screen = next; }
  return { sum, screen };
}

test('colors stay while a map is drawn, and neighbours never share one', () => {
  const opt = { k: 435, algorithm: 'anneal', weights: { state: 1, county: 1, compact: .5 } }, maps = drawn(opt);
  const old = flashes(maps, 435, false), now = flashes(maps, 435, true);
  assert.ok(old.sum > 3, 'colors picked afresh repaint the country over and over: ' + old.sum);
  assert.ok(now.sum < .1 * old.sum, now.sum + ' against ' + old.sum);
  // The same map again: nothing changes.
  assert.strictEqual(moved(now.screen, paint(maps[9], 435, now.screen)), 0);
  // One more rule: most of the land keeps its color.
  const next = drawn(Object.assign({}, opt, { weights: { state: 1, county: 1, city: 1, compact: .5 } }))[9];
  assert.ok(moved(now.screen, paint(next, 435, now.screen)) < .4);
});

test('new numbers for the same districts change no color', () => {
  const labels = Int16Array.from(us.today), k = 435, before = paint(labels, k, null);
  assert.strictEqual(moved(before, paint(labels.map(l => l < 0 ? l : (l + 100) % k), k, before)), 0);
});

test('a district with every color around it still gets its own when a neighbour can swap', () => {
  // District 7 touches 0..6, which hold all seven colors and touch nothing else.
  const k = 8, sets = Array.from({ length: k }, (_, i) => new Set(i < 7 ? [7] : [0, 1, 2, 3, 4, 5, 6]));
  const labels = Int16Array.from({ length: k }, (_, i) => i);
  const color = V.colors(sets, labels, new Float64Array(k).fill(1), Int8Array.from([0, 1, 2, 3, 4, 5, 6, -1]), k, MANY);
  for (let i = 0; i < 7; i++) assert.notStrictEqual(color[i], color[7]);
  assert.ok(color.slice(0, 7).filter((c, i) => c !== i).length <= 1);
});

test('the outline is added up by what it follows, and the reasons name it', () => {
  // Two unit squares side by side: 0 has coast on three sides, and they share a county line.
  const segs = [[0, 0, 0, -1, 1, 0], [0, 0, 0, -1, 1, 0], [0, 0, 0, -1, 1, 0], [0, 0, 0, 1, 1, 3], [0, 0, 1, -1, 1, 0], [0, 0, 1, -1, 1, 0], [0, 0, 1, -1, 1, 0]];
  const out = V.outline(segs, [0, 1], [1, 1], 2);
  assert.deepStrictEqual(out.by[0], [3, 0, 0, 1, 0]);
  assert.strictEqual(out.length[0], 4);
  assert.ok(Math.abs(out.smooth[0] - Math.PI / 4) < 1e-12);
  assert.strictEqual(out.near[0].get(1), 1);
  const why = V.reasons(out, 0, {}, '');
  assert.match(why.say[0], /^Coast or national border makes 75%/);
  assert.strictEqual(V.reasons({ by: [[1, 1, 1, 1, 1]], length: [5] }, 0, {}, '').say.length, 1);
});

test('odd means the most ragged tenth, one at least', () => {
  const smooth = Array.from({ length: 50 }, (_, i) => i / 50);
  assert.strictEqual(smooth.filter(v => v <= V.oddLine(smooth)).length, 5);
  assert.strictEqual([.3, .2].filter(v => v <= V.oddLine([.3, .2])).length, 1);
});

test('the page asks for its scripts by version, so a browser never mixes old and new files', () => {
  const { page, stamped } = require('../scripts/stamp_play_files.js');
  const html = fs.readFileSync(page, 'utf8');
  assert.strictEqual(html.match(/<script src="(engine|view)\.js\?v=[0-9a-f]{10}"/g).length, 2);
  assert.strictEqual(html, stamped(html), 'a script changed: run node scripts/stamp_play_files.js');
});
