#!/usr/bin/env node
/* The solver of the state page (site/fair-lines/index.html, script block "engineSrc"), used without a browser by the
   mesh size study. It reads one JSON object from standard input and writes one to standard output:

     { "state": "WI", "jobs": [ { "kind": "polish", "labels": [...], "seed": 1 }, { "kind": "start", "seed": 1, "nth": 0 } ] }
     -> [ { "labels": [...], "cost": 812.3, "seconds": 2.1, "county_km": 27.0 }, ... ]

   polish  the last stage of the page's solver, "tidy", on a map that is given: shorter borders and fewer split counties.
           The page's own settings are used, unless the job names other ones: "rounds" (30), "county" (1: how many times the page's
           price of a split county is paid) and "heat" (0.1; with 0 no
           step may make the map worse). A map with a district in several pieces is an error.
   start   one full run of the page's solver from random centres: start number `nth` (from 0) of
           scripts/solve_plans.js --seed `seed`. That script keeps the run with the lowest cost.

   The page does not offer its tidy stage by name, so this script adds names to the export list of the text it has read.
   Votes, the stored plan and the present districts are dropped before the solver sees the data. */
"use strict";
const fs = require("fs"), path = require("path");
const site = path.join(__dirname, "..", "..", "site");
const page = fs.readFileSync(path.join(site, "fair-lines", "index.html"), "utf8").split('<script id="engineSrc">')[1].split("</script>")[0];
const source = page.replace("    repair: repair,\n", "    repair: repair, _study: { tidyGen: tidyGen, drain: drain, Workspace: Workspace, noBudget: NO_BUDGET },\n");
if (source === page) throw new Error("the export list of the page's solver has changed; engine.js cannot reach the tidy stage");
const box = { exports: {} };
require("vm").runInThisContext("(function (module) {" + source + "\n})", { filename: "engineSrc" })(box);
const engine = box.exports, study = engine._study;
const read = (...p) => JSON.parse(fs.readFileSync(path.join(site, "data", ...p), "utf8"));

const ask = JSON.parse(fs.readFileSync(0, "utf8")), st = ask.state;
const { elections, plan, current, current_meta, ...data } = read(st + ".json");
const prep = engine.prepare(data, read("graphs", st + ".json"), read("shapes", st + ".json")), k = data.seats;

function polish(labels, seed, rounds = 30, heat = 0.1, county = 1) {
  if (!engine.stats(prep, Int32Array.from(labels), k).allContiguous) throw new Error(st + ": polish needs whole districts");
  // the settings of run() in the page
  const opts = { tol: 0.001, countyKm: county * engine.countyKm(prep, k), rounds, pairs: 10 * k, heat };
  return study.drain(study.tidyGen(prep, new study.Workspace(), labels, k, opts, study.noBudget, engine.makeRng(seed)));
}
function start(seed, nth) {
  const rng = engine.makeRng((seed + Math.imul(nth, 0x9E3779B1)) >>> 0), it = engine.run(prep, k, { initialCenters: engine.randomCenters(prep, k, rng), rng, budgetMs: 1e9 });
  let r, last;
  while (!(r = it.next()).done) last = r.value;
  return { labels: last.labels, cost: last.extra.cost };
}

process.stdout.write(JSON.stringify(ask.jobs.map(job => {
  const t0 = process.cpuUsage(), map = job.kind === "polish" ? polish(job.labels, job.seed, job.rounds, job.heat, job.county) : start(job.seed, job.nth || 0), t = process.cpuUsage(t0);
  return { labels: Array.from(map.labels), cost: map.cost, seconds: (t.user + t.system) / 1e6, county_km: engine.countyKm(prep, k) };
})));
