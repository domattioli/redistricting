#!/usr/bin/env node
/* Stores the maps that the page site/play/ opens with, so that one is on screen before the solver has its data.
 *
 *     node scripts/build_play_presets.js     # writes site/data/play/presets.json
 *
 * Run it again after us.json or shapes.json in site/data/play/ or site/play/engine.js changes.
 * A map is keyed like mapKey() in the page: pieces, algorithm, weights, size, seed, state.
 */
'use strict';
const fs = require('fs'), path = require('path');
const site = path.join(__dirname, '..', 'site');
const Engine = require(path.join(site, 'play', 'engine.js'));
const us = JSON.parse(fs.readFileSync(path.join(site, 'data', 'play', 'us.json'), 'utf8'));
const shapes = JSON.parse(fs.readFileSync(path.join(site, 'data', 'play', 'shapes.json'), 'utf8'));
Object.assign(us, Engine.outlines(us, shapes)); // the page does this too
const WKEYS = ['state', 'county', 'city', 'water', 'ridge', 'social', 'flow', 'compact', 'today'];

// As DEFAULTS in the page.
const STARTS = [50, 435].map(k => ({ k, algorithm: 'anneal', weights: { compact: 0.5, state: 1, county: 1 }, size: 0, tolerance: 0.02, seed: 0, stateOnly: -1 }));

const g = Engine.load(us), maps = {};
for (const opt of STARTS) {
  let last;
  for (const s of Engine.solve(g, opt)) last = s;
  const runs = [];
  for (const label of last.labels) {
    if (runs.length && runs[runs.length - 1] === label) runs[runs.length - 2]++;
    else runs.push(1, label);
  }
  const key = [opt.k, opt.algorithm, WKEYS.map(n => opt.weights[n] || 0).join(), opt.size, opt.seed, ''].join('|');
  maps[key] = { k: opt.k, labels: runs, stats: last.stats };
}
const out = path.join(site, 'data', 'play', 'presets.json');
fs.writeFileSync(out, JSON.stringify({ n: us.n, m: us.m, maps }));
console.log(out, fs.statSync(out).size, 'bytes');
