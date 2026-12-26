/* Runs engine.js off the page's thread. In: {type:'load', us} | {type:'states', id, key, opt} | {type:'solve', id, key, opt} | {type:'stop'}.
 * Out: {type:'ready'} | {type:'step', id, labels, progress} | {type:'done', id, labels, stats, stopped} | {type:'error', id, message}
 *  | {type:'states', id, key, labels, states}. `key` names the states a map is drawn for: '' for today's, else those that were made.
 * The solver is a generator: it is stepped in short slices so that a stop or a new job gets in between. */
'use strict';
importScripts('engine.js' + self.location.search); // the version of the page, see scripts/stamp_play_files.js

var graph = null, job = null, base = null, graphs = {};

function fail(id, e) { job = null; postMessage({ type: 'error', id: id, message: String(e && e.message || e) }); }

function finish(j, stopped) {
  job = null;
  var labels = j.last.labels;
  var stats = stopped ? PlayEngine.stats(graph, labels, j.k, j.opt) : j.last.stats;
  if (stopped) stats.notes = ['You stopped the solver early, so this map may be uneven or unfinished.'];
  postMessage({ type: 'done', id: j.id, labels: labels, stats: stats, stopped: stopped });
}

// New states: the same country again, with other state lines in it.
function settle(j) {
  job = null;
  graphs[j.key] = PlayEngine.load(Object.assign({}, base, { state: j.last.labels, states: j.last.states }));
  postMessage({ type: 'states', id: j.id, key: j.key, labels: j.last.labels, states: j.last.states });
}

function slice(j) {
  if (job !== j) return;
  try {
    var t0 = Date.now(), s;
    do {
      s = j.run.next();
      if (s.done) return j.key !== undefined ? settle(j) : finish(j, false);
      j.last = s.value;
    } while (Date.now() - t0 < 60);
    if (j.last.progress < 1) postMessage({ type: 'step', id: j.id, labels: j.key === undefined ? j.last.labels : null, progress: j.last.progress });
    setTimeout(function () { slice(j); }, 0);
  } catch (e) { fail(j.id, e); }
}

onmessage = function (ev) {
  var m = ev.data;
  if (m.type === 'load') {
    try { base = m.us; graph = graphs[''] = PlayEngine.load(m.us); postMessage({ type: 'ready' }); } catch (e) { fail(0, e); }
  } else if (m.type === 'states') {
    var made = job = { id: m.id, key: m.key, last: null };
    made.run = PlayEngine.makeStates(graphs[''], m.opt);
    setTimeout(function () { slice(made); }, 0);
  } else if (m.type === 'solve') {
    graph = graphs[m.key || ''];
    var used = m.opt.stateOnly >= 0 ? graph.byState[m.opt.stateOnly].length : graph.n;
    var j = job = { id: m.id, opt: m.opt, k: Math.max(2, Math.min(1200, Math.round(m.opt.k), used)), last: null };
    try { j.run = PlayEngine.solve(graph, m.opt); } catch (e) { return fail(m.id, e); }
    setTimeout(function () { slice(j); }, 0);
  } else if (m.type === 'stop' && job && job.key !== undefined) job = null; // nobody waits for these states any more
  else if (m.type === 'stop' && job) {
    if (job.last) finish(job, true); else { var id = job.id; job = null; postMessage({ type: 'error', id: id, message: 'Stopped before there was a map.' }); }
  }
};
