#!/usr/bin/env node
/* Runs the script block "combineSrc" of site/state/index.html and the solver of site/fair-lines/index.html without a browser.
   Reads { "state": "PA", "jobs": [ ... ] } from standard input and writes one answer per job:
     { "kind": "cuts", "seed": 1 }              one map by straight cuts      -> { "labels": [...] }
     { "kind": "mix", "maps": [[...], ...] }    STAPLE, then the repair       -> { "guess": [...], "labels": [...] }  */
"use strict";
const fs = require("fs"), path = require("path"), vm = require("vm"), site = path.join(__dirname, "..", "site");
const block = (page, id) => fs.readFileSync(path.join(site, page, "index.html"), "utf8").split(`<script id="${id}">`)[1].split("</script>")[0];
const box = { exports: {} };
vm.runInThisContext("(function (module) {" + block("fair-lines", "engineSrc") + "\n})", { filename: "engineSrc" })(box);
const engine = box.exports, Combine = vm.runInThisContext("(() => {" + block("state", "combineSrc") + "\nreturn Combine; })()", { filename: "combineSrc" });
const read = (...p) => JSON.parse(fs.readFileSync(path.join(site, "data", ...p), "utf8"));
const ask = JSON.parse(fs.readFileSync(0, "utf8")), { elections, plan, current, current_meta, ...data } = read(ask.state + ".json"), k = data.seats;
const prep = engine.prepare(data, read("graphs", ask.state + ".json"));
process.stdout.write(JSON.stringify(ask.jobs.map(job => {
  if (job.kind === "mix") { const f = Combine.fuse(job.maps.map(m => Uint8Array.from(m)), k, prep.w); return { guess: Array.from(f.labels), labels: Array.from(Combine.finish(engine, prep, k, f)) }; }
  const it = Combine.search(engine, prep, k, job.kind, job.seed); let r; while (!(r = it.next()).done); return { labels: Array.from(r.value) };
})));
