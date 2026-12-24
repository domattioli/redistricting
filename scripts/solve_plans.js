#!/usr/bin/env node
/* Solve states with the solver of the state page, without a browser:

     node scripts/solve_plans.js <out folder> [--starts 8] [--seed 1] [ST ...]

   Writes <out folder>/<ST>.json, a plain list with one district number per block group (numbered from 0, north to south),
   and prints one line per state. The solver is the script block "engineSrc" of site/fair-lines/index.html, so these are
   maps that a visitor can get too. For every state the best of --starts maps is kept: whole districts first, then equal
   people, then short borders and few split counties. The starts are fixed by --seed, so a second run gives the same files.
   The votes in the data files are dropped before the solver starts. */
"use strict";
const fs = require("fs"), path = require("path");
const site = path.join(__dirname, "..", "site"), args = process.argv.slice(2);
const option = (name, value) => { const i = args.indexOf(name); return i < 0 ? value : +args.splice(i, 2)[1]; };
const starts = option("--starts", 8), seed = option("--seed", 1), out = args.shift();
if (!out) { console.error("usage: node scripts/solve_plans.js <out folder> [--starts 8] [--seed 1] [ST ...]"); process.exit(2); }

const source = fs.readFileSync(path.join(site, "fair-lines", "index.html"), "utf8").split('<script id="engineSrc">')[1].split("</script>")[0];
const box = { exports: {} };
require("vm").runInThisContext("(function (module) {" + source + "\n})", { filename: "engineSrc" })(box);
const engine = box.exports, read = (...p) => JSON.parse(fs.readFileSync(path.join(site, "data", ...p), "utf8"));

fs.mkdirSync(out, { recursive: true });
const all = fs.readdirSync(path.join(site, "data", "graphs")).map(f => f.slice(0, 2)).sort();
for (const st of args.length ? args : all) {
  const { elections, ...data } = read(st + ".json");
  const prep = engine.prepare(data, read("graphs", st + ".json"), read("shapes", st + ".json")), k = data.seats, t0 = Date.now();
  let step, map; const it = engine.solve(prep, k, { seed, starts, budgetMs: 1e9 });
  while (!(step = it.next()).done) map = step.value;
  const labels = engine.numberDistricts(map.labels, map.centers).labels, s = engine.stats(prep, labels, k);
  fs.writeFileSync(path.join(out, st + ".json"), JSON.stringify(Array.from(labels)) + "\n");
  console.log(`${st} ${k} districts, whole ${Array.from(s.piecesPerDistrict).filter(p => p === 1).length}, gap ${s.maxAbsDevPct.toFixed(2)}%, counties split ${s.countiesSplit}, borders ${Math.round(s.cutKm)} km, shape ${s.compactness.toFixed(2)}, ${((Date.now() - t0) / 1000).toFixed(0)} s`);
}
