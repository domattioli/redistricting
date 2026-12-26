/* The whole US playground solver. See docs/PLAYGROUND.md, "Engine interface".
 * Plain script, no dependencies: importScripts() in a Web Worker, require() in Node.
 * Every map is deterministic for one opt (no clocks, one seeded generator).
 * votes_d, votes_r and house26 are read only by stats(), pieceStats(), congress() and leads(), never by the solver.
 */
(function (root) {
  'use strict';

  var WEIGHTS = ['state', 'county', 'city', 'water', 'ridge', 'social', 'flow', 'compact', 'today'];
  var ALGORITHMS = ['bisect', 'power', 'short', 'counties', 'straight', 'mesh', 'anneal'];

  function makeRng(seed) {
    var a = (Math.imul(seed | 0, 0x9E3779B1) + 0x6D2B79F5) >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      var t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  // Binary min-heap of (key, value) pairs.
  function Heap() { this.k = []; this.v = []; }
  Heap.prototype.push = function (key, val) {
    var k = this.k, v = this.v, i = k.length;
    k.push(key); v.push(val);
    while (i > 0) {
      var p = (i - 1) >> 1;
      if (k[p] <= key) break;
      k[i] = k[p]; v[i] = v[p]; i = p;
    }
    k[i] = key; v[i] = val;
  };
  Heap.prototype.pop = function () {
    var k = this.k, v = this.v, top = v[0], key = k.pop(), val = v.pop(), n = k.length, i = 0;
    if (n) {
      for (;;) {
        var c = 2 * i + 1;
        if (c >= n) break;
        if (c + 1 < n && k[c + 1] < k[c]) c++;
        if (k[c] >= key) break;
        k[i] = k[c]; v[i] = v[c]; i = c;
      }
      k[i] = key; v[i] = val;
    }
    return top;
  };

  /* ---------------- loading ---------------- */

  function csr(n, a, b) {
    var xadj = new Int32Array(n + 1), m = a.length, i;
    for (i = 0; i < m; i++) { xadj[a[i] + 1]++; xadj[b[i] + 1]++; }
    for (i = 0; i < n; i++) xadj[i + 1] += xadj[i];
    var at = xadj.slice(0, n), adj = new Int32Array(2 * m), eid = new Int32Array(2 * m);
    for (i = 0; i < m; i++) {
      adj[at[a[i]]] = b[i]; eid[at[a[i]]++] = i;
      adj[at[b[i]]] = a[i]; eid[at[b[i]]++] = i;
    }
    return { xadj: xadj, adj: adj, eid: eid };
  }

  // Links that make the listed units one connected set: each smaller part is tied to the nearest unit already joined.
  function missingLinks(ids, xadj, adj, x, y, inside) {
    var seen = new Uint8Array(x.length), parts = [], i, j;
    for (i = 0; i < ids.length; i++) {
      if (seen[ids[i]]) continue;
      var part = [ids[i]];
      seen[ids[i]] = 1;
      for (j = 0; j < part.length; j++) {
        var u = part[j];
        for (var e = xadj[u]; e < xadj[u + 1]; e++) {
          var v = adj[e];
          if (!seen[v] && inside(v)) { seen[v] = 1; part.push(v); }
        }
      }
      parts.push(part);
    }
    if (parts.length < 2) return [];
    parts.sort(function (p, q) { return q.length - p.length; });
    var joined = parts[0].slice(), links = [];
    var rest = parts.slice(1);
    while (rest.length) {
      var best = Infinity, from = -1, to = -1, which = 0;
      for (var r = 0; r < rest.length; r++) {
        var step = Math.max(1, Math.floor(rest[r].length / 200));
        var jstep = Math.max(1, Math.floor(joined.length / 3000));
        for (i = 0; i < rest[r].length; i += step) {
          var p = rest[r][i];
          for (j = 0; j < joined.length; j += jstep) {
            var q = joined[j], d = (x[p] - x[q]) * (x[p] - x[q]) + (y[p] - y[q]) * (y[p] - y[q]);
            if (d < best) { best = d; from = p; to = q; which = r; }
          }
        }
      }
      links.push([from, to]);
      Array.prototype.push.apply(joined, rest[which]);
      rest.splice(which, 1);
    }
    return links;
  }

  function load(data) {
    var n = data.n, g = { n: n, states: data.states || [] };
    var ints = function (a) { return a && a.length === n ? Int32Array.from(a) : null; };
    var nums = function (a) { return a && a.length === n ? Float64Array.from(a) : null; };
    g.x = nums(data.x); g.y = nums(data.y); g.pop = nums(data.pop);
    g.area = data.area ? nums(data.area) : new Float64Array(n).fill(1);
    g.state = data.state ? ints(data.state) : new Int32Array(n);
    g.county = ints(data.county); g.place = ints(data.place); g.today = ints(data.today);
    g.votes_d = nums(data.votes_d); g.votes_r = nums(data.votes_r); g.house26 = data.house26 || null;
    g.counties = data.counties || []; g.places = data.places || [];
    // Real shape of each unit (see outlines()); without it a unit counts as a disc at its middle.
    g.ga = nums(data.ga); g.gx = nums(data.gx); g.gy = nums(data.gy); g.gi = nums(data.gi);
    var a = Array.from(data.a), b = Array.from(data.b);
    var km = data.km ? Array.from(data.km) : a.map(function () { return 1; });
    var water = data.water ? Array.from(data.water) : null;
    var ridge = data.ridge ? Array.from(data.ridge) : null;
    // Social ties: the friendship index where the data has it, else commuting flows between counties.
    var ties = data.sci || data.flow, sci = null;
    g.tieSource = data.sci ? 'sci' : data.flow ? 'flow' : null;
    if (ties) {
      // null means no data for that pair; it counts as an average tie, so it is neither kept nor cut first.
      var known = 0, total = 0;
      for (var t = 0; t < ties.length; t++) if (ties[t] !== null) { known++; total += ties[t]; }
      sci = Array.from(ties, function (v) { return v === null ? total / known : v; });
    }
    var flow = null;
    if (data.flow) {
      var fk = 0, ft = 0;
      data.flow.forEach(function (v) { if (v !== null) { fk++; ft += v; } });
      flow = Array.from(data.flow, function (v) { return v === null ? ft / fk : v; });
    }
    function addLink(u, v) {
      if (flow) flow.push(0);
      a.push(u); b.push(v); km.push(0);
      if (water) water.push(1);
      if (ridge) ridge.push(0);
      if (sci) sci.push(0);
    }
    // Each state must hang together (for "no piece crosses a state line"), then the whole country.
    var byState = [], i;
    for (i = 0; i < n; i++) (byState[g.state[i]] || (byState[g.state[i]] = [])).push(i);
    var c = csr(n, a, b);
    byState.forEach(function (ids, s) {
      if (!ids) return;
      missingLinks(ids, c.xadj, c.adj, g.x, g.y, function (v) { return g.state[v] === s; })
        .forEach(function (l) { addLink(l[0], l[1]); });
    });
    c = csr(n, a, b);
    var all = [];
    for (i = 0; i < n; i++) all.push(i);
    missingLinks(all, c.xadj, c.adj, g.x, g.y, function () { return true; }).forEach(function (l) { addLink(l[0], l[1]); });
    c = csr(n, a, b);
    g.m = a.length; g.a = Int32Array.from(a); g.b = Int32Array.from(b); g.km = Float64Array.from(km);
    g.water = water && Uint8Array.from(water); g.ridge = ridge && Uint8Array.from(ridge); g.sci = sci && Float64Array.from(sci); g.flow = flow && Float64Array.from(flow);
    g.xadj = c.xadj; g.adj = c.adj; g.eid = c.eid;
    g.byState = byState;
    g.metro = data.metro ? ints(data.metro) : g.place ? builtUp(g) : null;
    return g;
  }

  /* Area, middle and second moment of every unit from its outline, in real kilometres: { ga, gx, gy, gi }.
   * The map draws Alaska at 0.35 of its size and moves Alaska and Hawaii under California. Here they go back to
   * their true size and place, so that a piece that joins them to the mainland is seen for what it is. */
  var INSETS = { AK: { scale: 0.35, from: [-1822, -1158], to: [-2965, 3314] }, HI: { scale: 1, from: [-1042, -1218], to: [-6047, 99] } };
  function outlines(data, shapes) {
    var n = data.n, q = shapes.q, out = { ga: new Array(n), gx: new Array(n), gy: new Array(n), gi: new Array(n) };
    for (var u = 0; u < n; u++) {
      var inset = INSETS[data.states[data.state[u]][0]], z = inset ? 1 / inset.scale : 1;
      var ox = inset ? inset.to[0] - inset.from[0] * z : 0, oy = inset ? inset.to[1] - inset.from[1] * z : 0;
      var A = 0, X = 0, Y = 0, I = 0;
      shapes.units[u].forEach(function (r) {
        var x0 = r[0], y0 = r[1], x = x0, y = y0;
        for (var i = 2; i <= r.length; i += 2) {
          var nx = i < r.length ? x + r[i] : x0, ny = i < r.length ? y + r[i + 1] : y0;
          var ax = x * q * z + ox, ay = y * q * z + oy, bx = nx * q * z + ox, by = ny * q * z + oy, c = ax * by - bx * ay;
          A += c / 2; X += (ax + bx) * c / 6; Y += (ay + by) * c / 6;
          I += (ax * ax + ax * bx + bx * bx + ay * ay + ay * by + by * by) * c / 12;
          x = nx; y = ny;
        }
      });
      var sign = A < 0 ? -1 : 1;
      out.ga[u] = sign * A; out.gx[u] = A ? X / A : data.x[u]; out.gy[u] = A ? Y / A : data.y[u];
      // The moment about the unit's own middle.
      out.gi[u] = Math.max(0, sign * I - out.ga[u] * (out.gx[u] * out.gx[u] + out.gy[u] * out.gy[u]));
    }
    return out;
  }

  /* ---------------- statistics ---------------- */

  // Number the pieces as today's districts so that as many people as possible stay. Greedy on the overlap.
  function matchToday(labels, today, mass, k, n) {
    var over = new Map(), i;
    for (i = 0; i < n; i++) {
      var l = labels[i];
      if (l < 0) continue;
      var key = l * 4096 + today[i];
      over.set(key, (over.get(key) || 0) + mass[i]);
    }
    var list = Array.from(over).sort(function (p, q) { return q[1] - p[1] || p[0] - q[0]; });
    var of = new Int32Array(k).fill(-1), used = new Set(), kept = 0;
    for (i = 0; i < list.length; i++) {
      var piece = Math.floor(list[i][0] / 4096), d = list[i][0] % 4096;
      if (of[piece] >= 0 || used.has(d)) continue;
      of[piece] = d; used.add(d); kept += list[i][1];
    }
    return { of: of, kept: kept };
  }

  // The same match, exact: the most people any one-to-one numbering can keep (successive shortest paths).
  function bestKept(labels, today, mass, k, n) {
    var over = [], i, top = 0;
    for (i = 0; i < k; i++) over.push(new Map());
    for (i = 0; i < n; i++) if (labels[i] >= 0) {
      var m = over[labels[i]];
      m.set(today[i], (m.get(today[i]) || 0) + mass[i]);
    }
    var ids = new Map();
    var edges = over.map(function (m) {
      return Array.from(m, function (e) {
        if (!ids.has(e[0])) ids.set(e[0], ids.size);
        if (e[1] > top) top = e[1];
        return [ids.get(e[0]), e[1]];
      });
    });
    // Right nodes: the districts seen, then one "keep nobody" node for each piece. Cost = top - people kept.
    var D = ids.size, N = D + k, pl = new Float64Array(k), pr = new Float64Array(N), owner = new Int32Array(N).fill(-1);
    var weight = [];
    for (i = 0; i < k; i++) { edges[i].push([D + i, 0]); weight.push(new Map(edges[i])); }
    var dist = new Float64Array(N), from = new Int32Array(N), done = new Uint8Array(N);
    var match = new Int32Array(k).fill(-1);
    for (var start = 0; start < k; start++) {
      var low = Infinity;
      edges[start].forEach(function (e) { low = Math.min(low, top - e[1] - pr[e[0]]); });
      pl[start] = low;
      dist.fill(Infinity); done.fill(0);
      var heap = new Heap(), seen = [], end = -1, far = 0;
      var relax = function (u, base) {
        for (var j = 0; j < edges[u].length; j++) {
          var v = edges[u][j][0], d = base + Math.max(0, top - edges[u][j][1] - pl[u] - pr[v]);
          if (!done[v] && d < dist[v]) { dist[v] = d; from[v] = u; heap.push(d, v); }
        }
      };
      relax(start, 0);
      while (heap.k.length) {
        var v = heap.pop();
        if (done[v]) continue;
        done[v] = 1;
        if (owner[v] < 0) { end = v; far = dist[v]; break; }
        seen.push(v); relax(owner[v], dist[v]);
      }
      pl[start] += far;
      for (i = 0; i < seen.length; i++) { pr[seen[i]] -= far - dist[seen[i]]; pl[owner[seen[i]]] += far - dist[seen[i]]; }
      while (end >= 0) {
        var u = from[end], next = match[u];
        owner[end] = u; match[u] = end;
        end = u === start ? -1 : next;
      }
    }
    var kept = 0;
    for (i = 0; i < k; i++) kept += weight[i].get(match[i]);
    return kept;
  }

  function splitCount(labels, group) {
    var first = new Map(), split = new Set();
    for (var i = 0; i < labels.length; i++) {
      var l = labels[i], c = group[i];
      if (l < 0 || c < 0) continue;
      var f = first.get(c);
      if (f === undefined) first.set(c, l);
      else if (f !== l) split.add(c);
    }
    return split.size;
  }

  /* The big metros: connected built-up land (400 people per km2 or more), the 100 with the most people. City limits do not count. */
  function builtUp(g) {
    var n = g.n, of = new Int32Array(n).fill(-1), list = [], i, e;
    for (var s = 0; s < n; s++) {
      if (of[s] >= 0 || !(g.pop[s] >= 400 * g.area[s])) continue;
      var stack = [s], people = 0;
      of[s] = list.length;
      while (stack.length) {
        var u = stack.pop();
        people += g.pop[u];
        for (e = g.xadj[u]; e < g.xadj[u + 1]; e++) { var v = g.adj[e]; if (of[v] < 0 && g.pop[v] >= 400 * g.area[v]) { of[v] = of[s]; stack.push(v); } }
      }
      list.push([people, list.length]);
    }
    list.sort(function (p, q) { return q[0] - p[0] || p[1] - q[1]; });
    var rank = new Int32Array(list.length).fill(-1);
    list.slice(0, 100).forEach(function (m, r) { rank[m[1]] = r; });
    for (i = 0; i < n; i++) if (of[i] >= 0) of[i] = rank[of[i]];
    return of;
  }

  /* Metros that would fit in one piece but are cut. A metro with more people than a piece holds has to be cut, so it never counts.
   * When no piece crosses a state line, the part of a metro in each state counts for itself. mass: what the pieces share equally. */
  function cutMetros(metro, labels, mass, target, state) {
    var parts = new Map(), over = new Set(), all = new Set(), i;
    for (i = 0; i < labels.length; i++) {
      if (labels[i] < 0 || metro[i] < 0) continue;
      var key = metro[i] * 1024 + (state ? state[i] : 0), m = parts.get(key);
      if (!m) parts.set(key, m = { of: metro[i], pieces: new Set(), sum: 0 });
      m.pieces.add(labels[i]); m.sum += mass[i];
    }
    parts.forEach(function (m) { if (m.sum <= target) { all.add(m.of); if (m.pieces.size > 1) over.add(m.of); } });
    return { over: over, all: all.size };
  }

  // The metros that fit in one piece; -1 for all other land.
  function fitting(metro, mass, target) {
    if (!metro) return null;
    var sum = new Map(), i;
    for (i = 0; i < metro.length; i++) if (metro[i] >= 0) sum.set(metro[i], (sum.get(metro[i]) || 0) + mass[i]);
    return Int32Array.from(metro, function (m) { return m >= 0 && sum.get(m) <= target ? m : -1; });
  }

  // Area, and compactness from the moment of inertia (a disc is 1), of every piece.
  function shapes(g, labels, k) {
    var A = new Float64Array(k), sx = new Float64Array(k), sy = new Float64Array(k), sr = new Float64Array(k), own = new Float64Array(k);
    var real = g.ga && g.gx && g.gy && g.gi, land = new Float64Array(k);
    for (var i = 0; i < g.n; i++) {
      var l = labels[i];
      if (l < 0) continue;
      var a = real ? g.ga[i] : g.area[i], x = real ? g.gx[i] : g.x[i], y = real ? g.gy[i] : g.y[i];
      land[l] += g.area[i];
      A[l] += a; sx[l] += a * x; sy[l] += a * y;
      sr[l] += a * (x * x + y * y); own[l] += real ? g.gi[i] : a * a / (2 * Math.PI);
    }
    var compact = new Float64Array(k);
    for (var q = 0; q < k; q++) {
      if (!(A[q] > 0)) continue;
      var inertia = sr[q] - (sx[q] * sx[q] + sy[q] * sy[q]) / A[q] + own[q];
      if (inertia > 0) compact[q] = Math.min(1, A[q] * A[q] / (2 * Math.PI * inertia));
    }
    return { area: land, compactness: compact };
  }

  // Facts about each piece. counties, states (abbreviations) and place are names; the most people come first.
  function pieceStats(g, labels, k) {
    var shape = shapes(g, labels, k), out = [], tally = [], i;
    for (i = 0; i < k; i++) {
      out.push({
        people: 0, area: shape.area[i], compactness: shape.compactness[i], counties: [], states: [], place: null,
        votes_d: g.votes_d ? 0 : null, votes_r: g.votes_r ? 0 : null
      });
      tally.push({ county: new Map(), state: new Map(), place: new Map() });
    }
    var add = function (map, key, people) { map.set(key, (map.get(key) || 0) + people); };
    for (i = 0; i < g.n; i++) {
      var l = labels[i];
      if (l < 0) continue;
      var piece = out[l], t = tally[l], people = g.pop[i];
      piece.people += people;
      if (g.votes_d) piece.votes_d += g.votes_d[i];
      if (g.votes_r) piece.votes_r += g.votes_r[i];
      add(t.state, g.state[i], people);
      if (g.county) add(t.county, g.county[i], people);
      if (g.place && g.place[i] >= 0) add(t.place, g.place[i], people);
    }
    var ranked = function (map) {
      return Array.from(map).sort(function (a, b) { return b[1] - a[1] || a[0] - b[0]; }).map(function (e) { return e[0]; });
    };
    var nameOf = function (list, i) {
      var e = list[i];
      return e === undefined ? String(i) : Array.isArray(e) ? e[1] : e;
    };
    out.forEach(function (piece, q) {
      piece.counties = ranked(tally[q].county).map(function (c) { return nameOf(g.counties, c); });
      piece.states = ranked(tally[q].state).map(function (s) { return g.states[s] ? g.states[s][0] : String(s); });
      var places = ranked(tally[q].place);
      if (places.length) piece.place = nameOf(g.places, places[0]);
    });
    return out;
  }

  function stats(g, labels, k, opt) {
    var n = g.n, size = opt && opt.size ? opt.size : 0, i;
    var people = new Float64Array(k), measure = new Float64Array(k), shape = shapes(g, labels, k);
    var P = 0, AA = 0;
    for (i = 0; i < n; i++) if (labels[i] >= 0) { P += g.pop[i]; AA += g.area[i]; }
    for (i = 0; i < n; i++) {
      var l = labels[i];
      if (l < 0) continue;
      people[l] += g.pop[i];
      measure[l] += (1 - size) * g.pop[i] + size * g.area[i] * (P / (AA || 1));
    }
    var seen = new Uint8Array(n), comps = new Int32Array(k), stack = [];
    for (i = 0; i < n; i++) {
      if (labels[i] < 0 || seen[i]) continue;
      var lab = labels[i];
      comps[lab]++; seen[i] = 1; stack.push(i);
      while (stack.length) {
        var u = stack.pop();
        for (var e = g.xadj[u]; e < g.xadj[u + 1]; e++) {
          var v = g.adj[e];
          if (!seen[v] && labels[v] === lab) { seen[v] = 1; stack.push(v); }
        }
      }
    }
    var lo = Infinity, hi = 0, dev = 0, ok = true, compact = 0, T = 0;
    for (i = 0; i < k; i++) T += measure[i];
    var target = T / k;
    for (i = 0; i < k; i++) {
      lo = Math.min(lo, people[i]); hi = Math.max(hi, people[i]);
      dev = Math.max(dev, target ? Math.abs(measure[i] / target - 1) : 0);
      if (comps[i] !== 1) ok = false;
      compact += shape.compactness[i];
    }
    var border = 0;
    for (i = 0; i < g.m; i++) if (labels[g.a[i]] !== labels[g.b[i]] && labels[g.a[i]] >= 0 && labels[g.b[i]] >= 0) border += g.km[i];
    var crossed = 0, st = new Int32Array(k).fill(-1), mixed = new Uint8Array(k);
    for (i = 0; i < n; i++) {
      var q = labels[i];
      if (q < 0) continue;
      if (st[q] < 0) st[q] = g.state[i]; else if (st[q] !== g.state[i]) mixed[q] = 1;
    }
    for (i = 0; i < k; i++) crossed += mixed[i];
    // When no piece crosses a state line: the largest gap from the equal share of the piece's own state.
    var stateDev = null;
    if (!crossed) {
      var sum = new Map(), many = new Map();
      for (i = 0; i < k; i++) { sum.set(st[i], (sum.get(st[i]) || 0) + measure[i]); many.set(st[i], (many.get(st[i]) || 0) + 1); }
      stateDev = 0;
      for (i = 0; i < k; i++) if (sum.get(st[i]) > 0) stateDev = Math.max(stateDev, Math.abs(measure[i] * many.get(st[i]) / sum.get(st[i]) - 1));
    }
    var share = g.pop;
    if (size) { share = new Float64Array(n); for (i = 0; i < n; i++) share[i] = (1 - size) * g.pop[i] + size * g.area[i] * (P / (AA || 1)); }
    var metros = g.metro ? cutMetros(g.metro, labels, share, target, crossed ? null : g.state) : { over: new Set(), all: 0 };
    var moved = null;
    if (g.today && P > 0) moved = Math.max(0, 1 - bestKept(labels, g.today, g.pop, k, n) / P);
    var seatsD = null, seatsR = null;
    if (g.votes_d && g.votes_r) {
      var vd = new Float64Array(k), vr = new Float64Array(k);
      for (i = 0; i < n; i++) if (labels[i] >= 0) { vd[labels[i]] += g.votes_d[i]; vr[labels[i]] += g.votes_r[i]; }
      seatsD = 0; seatsR = 0;
      for (i = 0; i < k; i++) { if (vd[i] > vr[i]) seatsD++; else if (vr[i] > vd[i]) seatsR++; }
    }
    return {
      people_min: lo === Infinity ? 0 : lo, people_max: hi, max_dev: dev, state_dev: stateDev, pieces_ok: ok,
      counties_split: g.county ? splitCount(labels, g.county) : 0,
      metros: metros.all, metros_split: metros.over.size, metros_over: Array.from(metros.over),
      states_crossed: crossed, border_km: border, compactness: compact / k,
      moved_share: moved, seats_d: seatsD, seats_r: seatsR, notes: []
    };
  }

  /* ---------------- one problem: a set of units cut into k pieces ---------------- */

  // place holds the big metros, -1 elsewhere.
  // raw = {n, a, b, base, len, wat, rid, sci, x, y, mass, area, county, state, place, today}
  /* What it costs to put border i between two pieces, never below 0. */
  function borderCost(raw, W, county, i) {
    var u = raw.a[i], v = raw.b[i], t = 0, wet = W.water && raw.wat && raw.wat[i] ? W.water : 0, high = W.ridge && raw.rid && raw.rid[i] ? W.ridge : 0;
    if (county && raw.county && raw.county[u] === raw.county[v]) t += 8 * county;
    if (W.state && raw.state && raw.state[u] === raw.state[v]) t += 10 * W.state;
    if (W.city && raw.place && raw.place[u] >= 0 && raw.place[u] === raw.place[v]) t += 10 * W.city;
    // Rivers: a border on water costs next to nothing, even where it cuts a county or a metro; any other costs more.
    if (wet) t *= 1 - 0.9 * wet; else if (W.water && raw.wat) t += 10 * W.water;
    if (high) t *= 1 - 0.9 * high; else if (W.ridge && raw.rid) t += 10 * W.ridge;
    if (W.social && raw.sci) t += 12 * W.social * raw.sci[i];
    if (W.flow && raw.flow) t += 12 * W.flow * raw.flow[i];
    if (W.today && raw.today && raw.today[u] === raw.today[v]) t += 8 * W.today;
    // Round shapes: a long border costs more, whatever it runs along. A river or a ridge may bend.
    var off = (W.water && raw.wat && !wet ? 10 * W.water : 0) + (W.ridge && raw.rid && !high ? 10 * W.ridge : 0);
    return raw.base[i] * (1 + t) + raw.len[i] * (3 * W.compact * (1 - Math.max(wet, high)) + (wet || high ? off / 2 : off));
  }

  function Problem(raw, k, o, rng) {
    var n = raw.n, i, e;
    this.n = n; this.k = k; this.o = o; this.rng = rng;
    raw = Object.assign({}, raw, { place: fitting(raw.place, raw.mass, raw.mass.reduce(function (t, m) { return t + m; }, 0) / k) });
    this.raw = raw;
    this.x = raw.x; this.y = raw.y; this.mass = raw.mass; this.area = raw.area;
    this.county = raw.county; this.state = raw.state; this.place = raw.place; this.today = raw.today;
    var c = csr(n, raw.a, raw.b);
    this.xadj = c.xadj; this.adj = c.adj;
    var W = o.weights, county = o.algorithm === 'counties' ? 0.4 + 0.6 * W.county : W.county;
    this.countyW = county;
    var ew = new Float64Array(raw.a.length), pay = new Float64Array(raw.a.length), sum = 0;
    for (i = 0; i < raw.a.length; i++) {
      ew[i] = borderCost(raw, W, county, i);
      // A stretch of border on a river or ridge earns its length back, so the solver looks for them and not only away from the rest.
      pay[i] = ew[i] - 30 * raw.len[i] * ((W.water && raw.wat && raw.wat[i] ? W.water : 0) + (W.ridge && raw.rid && raw.rid[i] ? W.ridge : 0));
      sum += ew[i];
    }
    this.meanW = raw.a.length ? sum / raw.a.length : 1;
    this.w = new Float64Array(c.adj.length);
    this.pay = new Float64Array(c.adj.length);
    for (e = 0; e < c.adj.length; e++) { this.w[e] = ew[c.eid[e]]; this.pay[e] = pay[c.eid[e]]; }
    var total = 0, maxMass = 0;
    for (i = 0; i < n; i++) { total += raw.mass[i]; if (raw.mass[i] > maxMass) maxMass = raw.mass[i]; }
    this.total = total; this.target = total / k; this.meanMass = total / n || 1; this.maxMass = maxMass;
    this.lab = new Int32Array(n);
    this.pops = new Float64Array(k);
    this.cnt = new Int32Array(k);
    this.stamp = new Int32Array(n); this.tick = 0;
    this.side = new Int32Array(n);
    // Terms used when a single unit moves: whole groups, today's map.
    this.groups = [];
    var add = function (self, arr, wt) { if (arr && wt > 0) self.groups.push({ of: arr, lambda: 6 * wt * self.meanW, count: new Map() }); };
    add(this, raw.county, county); add(this, raw.state, W.state); add(this, raw.place, W.city);
    this.todayOf = null;
  }

  Problem.prototype.tally = function () {
    var i, lab = this.lab, pops = this.pops, cnt = this.cnt;
    pops.fill(0); cnt.fill(0);
    for (i = 0; i < this.n; i++) { pops[lab[i]] += this.mass[i]; cnt[lab[i]]++; }
  };

  // What a finished map costs under the settings: its borders, and each county, and each metro that fits in one piece, that is cut. Uneven maps come last.
  Problem.prototype.cost = function () {
    var sum = 0, u, e, W = this.o.weights, lab = this.lab, mean = this.meanW;
    for (u = 0; u < this.n; u++) for (e = this.xadj[u]; e < this.xadj[u + 1]; e++) if (this.adj[e] > u && lab[u] !== lab[this.adj[e]]) sum += this.pay[e];
    var cut = function (field) {
      var first = new Map(), many = new Set();
      for (var i = 0; i < field.length; i++) if (field[i] >= 0) { if (!first.has(field[i])) first.set(field[i], lab[i]); else if (first.get(field[i]) !== lab[i]) many.add(field[i]); }
      return many.size;
    };
    if (W.county && this.county) sum += 8 * mean * W.county * cut(this.county);
    if (W.city && this.place) sum += 8 * mean * W.city * cut(this.place);
    return sum + 1e6 * mean * Math.max(0, this.dev() - this.o.tolerance);
  };
  Problem.prototype.dev = function () {
    var d = 0;
    for (var q = 0; q < this.k; q++) d = Math.max(d, Math.abs(this.pops[q] / this.target - 1));
    return d;
  };

  // True when piece lab[u] stays connected (and non-empty) without u.
  Problem.prototype.removable = function (u) {
    var lab = this.lab, xadj = this.xadj, adj = this.adj, stamp = this.stamp, A = lab[u];
    if (this.cnt[A] < 2) return false;
    var need = 0, start = -1, e, mark = ++this.tick * 2;
    for (e = xadj[u]; e < xadj[u + 1]; e++) {
      var v = adj[e];
      if (lab[v] === A && stamp[v] !== mark) { stamp[v] = mark; need++; start = v; }
    }
    if (need < 2) return need === 1;
    var seen = mark + 1, queue = [start];
    stamp[start] = seen; stamp[u] = seen; need--;
    for (var h = 0; h < queue.length; h++) {
      var p = queue[h];
      for (e = xadj[p]; e < xadj[p + 1]; e++) {
        var q = adj[e];
        if (lab[q] !== A || stamp[q] === seen) continue;
        if (stamp[q] === mark && --need === 0) return true;
        stamp[q] = seen; queue.push(q);
      }
    }
    return false;
  };

  Problem.prototype.move = function (u, B) {
    var A = this.lab[u], m = this.mass[u];
    this.pops[A] -= m; this.pops[B] += m; this.cnt[A]--; this.cnt[B]++;
    for (var i = 0; i < this.groups.length; i++) {
      var G = this.groups[i], g = G.of[u];
      if (g < 0) continue;
      G.count.set(g * 1024 + A, G.count.get(g * 1024 + A) - 1);
      G.count.set(g * 1024 + B, (G.count.get(g * 1024 + B) || 0) + 1);
    }
    this.lab[u] = B;
  };

  // Keep the largest part of every piece, give the other parts to a neighbouring piece, then fill empty pieces.
  Problem.prototype.repair = function () {
    var n = this.n, k = this.k, lab = this.lab, xadj = this.xadj, adj = this.adj, mass = this.mass, i, e;
    var comp = new Int32Array(n).fill(-1), comps = [];
    for (i = 0; i < n; i++) {
      if (comp[i] >= 0) continue;
      var c = comps.length, list = [i], m = 0;
      comp[i] = c;
      for (var h = 0; h < list.length; h++) {
        var u = list[h];
        m += mass[u];
        for (e = xadj[u]; e < xadj[u + 1]; e++) {
          var v = adj[e];
          if (comp[v] < 0 && lab[v] === lab[u]) { comp[v] = c; list.push(v); }
        }
      }
      comps.push({ units: list, mass: m, label: lab[i] });
    }
    var main = new Array(k);
    comps.forEach(function (p) {
      var q = main[p.label];
      if (!q || p.mass > q.mass || (p.mass === q.mass && p.units.length > q.units.length)) main[p.label] = p;
    });
    var fixed = new Uint8Array(n), pops = new Float64Array(k);
    main.forEach(function (p) { if (p) { p.units.forEach(function (u) { fixed[u] = 1; }); pops[p.label] = p.mass; } });
    var todo = comps.filter(function (p) { return main[p.label] !== p; });
    while (todo.length) {
      var next = [];
      for (i = 0; i < todo.length; i++) {
        var part = todo[i], best = -1;
        for (var j = 0; j < part.units.length; j++) {
          var s = part.units[j];
          for (e = xadj[s]; e < xadj[s + 1]; e++) {
            var t = adj[e];
            if (fixed[t] && (best < 0 || pops[lab[t]] < pops[best])) best = lab[t];
          }
        }
        if (best < 0) { next.push(part); continue; }
        part.units.forEach(function (u) { lab[u] = best; fixed[u] = 1; });
        pops[best] += part.mass;
      }
      if (next.length === todo.length) throw new Error('graph is not connected');
      todo = next;
    }
    this.fillEmpty();
    this.tally();
  };

  // Every empty label takes a branch of a spanning tree of the biggest piece that has two or more units.
  Problem.prototype.fillEmpty = function () {
    var k = this.k, lab = this.lab, xadj = this.xadj, adj = this.adj, mass = this.mass, n = this.n, i, e;
    var members = [];
    for (i = 0; i < k; i++) members.push([]);
    for (i = 0; i < n; i++) members[lab[i]].push(i);
    var pops = members.map(function (l) { return l.reduce(function (s, u) { return s + mass[u]; }, 0); });
    var heap = new Heap();
    for (i = 0; i < k; i++) if (members[i].length > 1) heap.push(-pops[i] - 1e-9 * members[i].length, i);
    for (var empty = 0; empty < k; empty++) {
      if (members[empty].length) continue;
      var A = heap.pop(), list = members[A], order = [list[0]], parent = new Map([[list[0], -1]]);
      for (var h = 0; h < order.length; h++) {
        var u = order[h];
        for (e = xadj[u]; e < xadj[u + 1]; e++) {
          var v = adj[e];
          if (lab[v] === A && !parent.has(v)) { parent.set(v, u); order.push(v); }
        }
      }
      var sub = new Map(), size = new Map();
      for (i = order.length - 1; i >= 0; i--) {
        u = order[i];
        sub.set(u, (sub.get(u) || 0) + mass[u]); size.set(u, (size.get(u) || 0) + 1);
        var p = parent.get(u);
        if (p >= 0) { sub.set(p, (sub.get(p) || 0) + sub.get(u)); size.set(p, (size.get(p) || 0) + size.get(u)); }
      }
      var want = Math.min(this.target, pops[A] / 2), best = -1, bd = Infinity;
      for (i = 1; i < order.length; i++) {
        var d = Math.abs(sub.get(order[i]) - want) + 1e-9 * Math.abs(size.get(order[i]) - order.length / 2);
        if (d < bd) { bd = d; best = order[i]; }
      }
      var take = new Set([best]);
      for (i = 0; i < order.length; i++) if (take.has(parent.get(order[i]))) take.add(order[i]);
      take.forEach(function (u) { lab[u] = empty; });
      members[empty] = order.filter(function (u) { return take.has(u); });
      members[A] = order.filter(function (u) { return !take.has(u); });
      pops[empty] = sub.get(best); pops[A] -= sub.get(best);
      if (members[A].length > 1) heap.push(-pops[A], A);
      if (members[empty].length > 1) heap.push(-pops[empty], empty);
    }
  };

  // Gain of moving u from its piece to piece B: less weighted border, fewer split groups, nearer today's map.
  Problem.prototype.gain = function (u, B) {
    var lab = this.lab, xadj = this.xadj, adj = this.adj, w = this.pay, A = lab[u], g = 0, i;
    for (var e = xadj[u]; e < xadj[u + 1]; e++) {
      var l = lab[adj[e]];
      if (l === B) g += w[e]; else if (l === A) g -= w[e];
    }
    for (i = 0; i < this.groups.length; i++) {
      var G = this.groups[i], c = G.of[u];
      if (c < 0) continue;
      if (G.count.get(c * 1024 + A) === 1) g += G.lambda;
      if (!G.count.get(c * 1024 + B)) g -= G.lambda;
    }
    if (this.todayOf) {
      var t = this.today[u], lambda = 12 * this.o.weights.today * this.meanW * Math.min(3, this.mass[u] / this.meanMass);
      if (t === this.todayOf[B]) g += lambda;
      if (t === this.todayOf[A]) g -= lambda;
    }
    return g;
  };

  Problem.prototype.prepare = function () {
    var i, lab = this.lab;
    for (i = 0; i < this.groups.length; i++) {
      var G = this.groups[i];
      G.count.clear();
      for (var u = 0; u < this.n; u++) {
        var key = G.of[u] * 1024 + lab[u];
        G.count.set(key, (G.count.get(key) || 0) + 1);
      }
    }
    if (this.o.weights.today && this.today) this.todayOf = matchToday(lab, this.today, this.mass, this.k, this.n).of;
  };

  // One pass of single-unit moves that lower the cost and keep people within tolerance.
  Problem.prototype.refinePass = function () {
    var n = this.n, lab = this.lab, xadj = this.xadj, adj = this.adj, mass = this.mass, pops = this.pops;
    var t = this.target, lo = t * (1 - this.o.tolerance), hi = t * (1 + this.o.tolerance), moves = 0;
    this.prepare();
    var start = Math.floor(this.rng() * n);
    for (var j = 0; j < n; j++) {
      var u = (start + j) % n, A = lab[u], best = -1, bg = 1e-9, tried = [];
      for (var e = xadj[u]; e < xadj[u + 1]; e++) {
        var B = lab[adj[e]];
        if (B === A || tried.indexOf(B) >= 0) continue;
        tried.push(B);
        var pa = pops[A] - mass[u], pb = pops[B] + mass[u];
        var fine = pa >= lo && pb <= hi;
        var better = Math.abs(pa - t) + Math.abs(pb - t) < Math.abs(pops[A] - t) + Math.abs(pops[B] - t);
        if (!fine && !better) continue;
        var g = this.gain(u, B);
        if (g > bg) { bg = g; best = B; }
      }
      if (best >= 0 && this.removable(u)) { this.move(u, best); moves++; }
    }
    return moves;
  };

  // Send people along the flow that would even out the pieces, one border unit at a time.
  Problem.prototype.flowPass = function () {
    var k = this.k, n = this.n, lab = this.lab, xadj = this.xadj, adj = this.adj, mass = this.mass, pops = this.pops;
    var t = this.target, i, e, q, it;
    var near = [];
    for (i = 0; i < k; i++) near.push(new Set());
    var border = [];
    for (i = 0; i < n; i++) {
      var out = false;
      for (e = xadj[i]; e < xadj[i + 1]; e++) if (lab[adj[e]] !== lab[i]) { near[lab[i]].add(lab[adj[e]]); out = true; }
      if (out) border.push(i);
    }
    // Conjugate gradients on the Laplacian of the piece graph.
    var phi = new Float64Array(k), r = new Float64Array(k), p = new Float64Array(k), Ap = new Float64Array(k), rr = 0;
    for (q = 0; q < k; q++) { r[q] = pops[q] - t; p[q] = r[q]; rr += r[q] * r[q]; }
    var list = near.map(function (s) { return Int32Array.from(s); });
    for (it = 0; it < 120 && rr > 1e-6 * t * t; it++) {
      var pAp = 0;
      for (q = 0; q < k; q++) {
        var s = 0, l = list[q];
        for (i = 0; i < l.length; i++) s += p[q] - p[l[i]];
        Ap[q] = s; pAp += p[q] * s;
      }
      if (pAp <= 0) break;
      var alpha = rr / pAp, next = 0;
      for (q = 0; q < k; q++) { phi[q] += alpha * p[q]; r[q] -= alpha * Ap[q]; next += r[q] * r[q]; }
      for (q = 0; q < k; q++) p[q] = r[q] + next / rr * p[q];
      rr = next;
    }
    var flow = new Map(), moves = 0;
    for (q = 0; q < k; q++) list[q].forEach(function (B) { if (phi[q] > phi[B]) flow.set(q * 1024 + B, phi[q] - phi[B]); });
    this.prepare();
    var cand = [];
    for (i = 0; i < border.length; i++) {
      var u = border[i], A = lab[u];
      for (e = xadj[u]; e < xadj[u + 1]; e++) {
        var B = lab[adj[e]];
        if (B !== A && flow.has(A * 1024 + B)) cand.push({ u: u, B: B, g: this.gain(u, B) });
      }
    }
    cand.sort(function (a, b) { return b.g - a.g || a.u - b.u; });
    var sweep = this.rng;
    for (var h = 0; h < cand.length; h++) {
      var c = cand[h], from = lab[c.u], key = from * 1024 + c.B, f = flow.get(key);
      if (f === undefined || from === c.B) continue;
      var m = mass[c.u];
      // A unit bigger than the remaining flow still moves sometimes, in proportion.
      if (m > 2 * f && sweep() * m > f) continue;
      var touches = false;
      for (e = xadj[c.u]; e < xadj[c.u + 1]; e++) if (lab[adj[e]] === c.B) { touches = true; break; }
      if (!touches || !this.removable(c.u)) continue;
      this.move(c.u, c.B); flow.set(key, f - m); moves++;
      // The frontier advances: neighbours left in the old piece become candidates.
      if (f - m > 0) for (e = xadj[c.u]; e < xadj[c.u + 1]; e++) {
        var v = adj[e];
        if (lab[v] === from) cand.push({ u: v, B: c.B, g: 0 });
      }
    }
    return moves;
  };

  // Join the two pieces on the edge (s, t) and cut them again along a random spanning tree.
  // mode 'balance' takes the most even cut; mode 'cost' takes a cut within tolerance with less border.
  Problem.prototype.recom = function (s, t, mode, temperature) {
    var lab = this.lab, xadj = this.xadj, adj = this.adj, w = this.w, pay = this.pay, mass = this.mass, rng = this.rng;
    var A = lab[s], B = lab[t], side = this.side, stamp = this.stamp, mark = ++this.tick * 2, i, e;
    var order = [], parent = [], heap = new Heap(), up = [];
    heap.push(0, [s, -1]);
    while (heap.k.length) {
      var item = heap.pop(), u = item[0];
      if (stamp[u] === mark) continue;
      stamp[u] = mark; side[u] = order.length; order.push(u); parent.push(item[1]);
      for (e = xadj[u]; e < xadj[u + 1]; e++) {
        var v = adj[e];
        if (stamp[v] !== mark && (lab[v] === A || lab[v] === B)) heap.push(rng() / w[e], [v, side[u]]);
      }
    }
    var N = order.length, sub = new Float64Array(N);
    for (i = N - 1; i >= 0; i--) { sub[i] += mass[order[i]]; if (parent[i] >= 0) sub[parent[i]] += sub[i]; }
    var T = sub[0], target = this.target, tol = this.o.tolerance;
    var cost = function (m) { return (m - target) * (m - target) + (T - m - target) * (T - m - target); };
    var cuts = [], bestEven = -1, be = Infinity;
    for (i = 1; i < N; i++) {
      var c = cost(sub[i]);
      if (c < be) { be = c; bestEven = i; }
      if (Math.abs(sub[i] / target - 1) <= tol && Math.abs((T - sub[i]) / target - 1) <= tol) cuts.push(i);
    }
    if (bestEven < 0) return false;
    var inSub = new Uint8Array(N);
    var fill = function (c) {
      inSub.fill(0); inSub[c] = 1;
      for (var j = c + 1; j < N; j++) if (inSub[parent[j]]) inSub[j] = 1;
    };
    var cutWeight = function () {
      var sum = 0;
      for (var j = 0; j < N; j++) {
        var u = order[j];
        for (var e = xadj[u]; e < xadj[u + 1]; e++) {
          var v = adj[e];
          if (stamp[v] === mark && inSub[side[v]] !== inSub[j]) sum += pay[e];
        }
      }
      return sum / 2;
    };
    var pick = bestEven;
    if (mode === 'shake') {
      // Any of the few most even cuts, better or not.
      var some = cuts.length ? cuts : [bestEven];
      if (!cuts.length) for (i = 1; i < N; i++) if (i !== bestEven && cost(sub[i]) < 4 * be + tol * tol * target * target) some.push(i);
      pick = some[Math.floor(rng() * some.length)];
    } else if (mode === 'balance') {
      var now = (this.pops[A] - target) * (this.pops[A] - target) + (this.pops[B] - target) * (this.pops[B] - target);
      if (cuts.length) {
        var bw = Infinity;
        for (i = 0; i < Math.min(6, cuts.length); i++) {
          var k = cuts[Math.floor(rng() * cuts.length)];
          fill(k);
          var cw = cutWeight();
          if (cw < bw) { bw = cw; pick = k; }
        }
      }
      if (cost(sub[pick]) >= now * (1 - 1e-9)) return false;
    } else {
      if (!cuts.length) return false;
      var before = 0;
      for (i = 0; i < N; i++) {
        u = order[i];
        for (e = xadj[u]; e < xadj[u + 1]; e++) if (stamp[adj[e]] === mark && lab[adj[e]] !== lab[u]) before += pay[e];
      }
      before /= 2;
      var low = Infinity;
      for (i = 0; i < Math.min(10, cuts.length); i++) {
        var j = cuts[Math.floor(rng() * cuts.length)];
        fill(j);
        var x = cutWeight();
        if (x < low) { low = x; pick = j; }
      }
      if (low >= before + temperature) return false;
    }
    fill(pick);
    var keepA = 0, keepB = 0;
    for (i = 0; i < N; i++) {
      var m = mass[order[i]] + 1e-9;
      if (lab[order[i]] === A) keepA += inSub[i] ? m : -m; else keepB += inSub[i] ? m : -m;
    }
    var inner = keepA - keepB >= 0 ? A : B, outer = inner === A ? B : A;
    var pa = 0, ca = 0;
    for (i = 0; i < N; i++) {
      lab[order[i]] = inSub[i] ? inner : outer;
      if (inSub[i]) { pa += mass[order[i]]; ca++; }
    }
    this.pops[inner] = pa; this.pops[outer] = T - pa;
    this.cnt[inner] = ca; this.cnt[outer] = N - ca;
    return true;
  };

  Problem.prototype.cutEdges = function () {
    var out = [], lab = this.lab;
    for (var u = 0; u < this.n; u++) for (var e = this.xadj[u]; e < this.xadj[u + 1]; e++) {
      var v = this.adj[e];
      if (v > u && lab[v] !== lab[u]) out.push(u, v);
    }
    return out;
  };

  // For each piece still outside tolerance: pass one unit per step along a chain of pieces to one with room.
  Problem.prototype.chainPass = function () {
    var k = this.k, n = this.n, lab = this.lab, xadj = this.xadj, adj = this.adj, mass = this.mass, pops = this.pops;
    var t = this.target, slack = t * this.o.tolerance, i, e, q;
    var border = [];
    for (i = 0; i < k; i++) border.push(new Map());
    var note = function (u) {
      var A = lab[u];
      for (var e = xadj[u]; e < xadj[u + 1]; e++) {
        var B = lab[adj[e]];
        if (B === A) continue;
        var set = border[A].get(B);
        if (!set) border[A].set(B, set = new Set());
        set.add(u);
      }
    };
    for (i = 0; i < n; i++) note(i);
    var over = function (p) { return Math.max(0, Math.abs(p - t) - slack); };
    var bad = [];
    for (q = 0; q < k; q++) if (over(pops[q]) > 0) bad.push(q);
    bad.sort(function (a, b) { return over(pops[b]) - over(pops[a]) || a - b; });
    var changed = 0;
    for (var b = 0; b < bad.length; b++) {
      var start = bad[b];
      for (var again = 0; again < 12 && over(pops[start]) > 0; again++) {
        var heavy = pops[start] > t, prev = new Map([[start, -1]]), queue = [start], end = -1;
        for (var h = 0; h < queue.length && end < 0; h++) {
          border[queue[h]].forEach(function (set, B) {
            if (end >= 0 || prev.has(B)) return;
            prev.set(B, queue[h]); queue.push(B);
            if (heavy ? pops[B] < t - slack * 0.3 : pops[B] > t + slack * 0.3) end = B;
          });
        }
        if (end < 0) break;
        var path = [end];
        while (prev.get(path[0]) >= 0) path.unshift(prev.get(path[0]));
        if (!heavy) path.reverse();                       // people always flow from path[0] to the last
        var want = Math.min(Math.abs(pops[start] - t), Math.abs(pops[end] - t)), undo = [];
        var before = 0;
        for (i = 0; i < path.length; i++) before += over(pops[path[i]]);
        for (i = 0; i + 1 < path.length; i++) {
          var A = path[i], B = path[i + 1], set = border[A].get(B), best = -1, bs = Infinity, list = [];
          if (set) set.forEach(function (u) { list.push(u); });
          for (var j = 0; j < list.length; j++) {
            var u = list[j], touches = false;
            if (lab[u] !== A) continue;
            for (e = xadj[u]; e < xadj[u + 1]; e++) if (lab[adj[e]] === B) { touches = true; break; }
            if (!touches) continue;
            var score = Math.abs(mass[u] - want);
            if (score < bs && this.removable(u)) { bs = score; best = u; }
          }
          if (best < 0) break;
          this.move(best, B); undo.push([best, A]); note(best);
          for (e = xadj[best]; e < xadj[best + 1]; e++) note(adj[e]);
          want = mass[best];
        }
        var after = 0;
        for (i = 0; i < path.length; i++) after += over(pops[path[i]]);
        if (after >= before - 1e-9) {
          // Undo in reverse order keeps every piece connected.
          for (i = undo.length - 1; i >= 0; i--) {
            this.move(undo[i][0], undo[i][1]); note(undo[i][0]);
            for (e = xadj[undo[i][0]]; e < xadj[undo[i][0] + 1]; e++) note(adj[e]);
          }
          break;
        }
        changed++;
      }
    }
    return changed;
  };

  // For a piece that stays uneven: cut it and its neighbours again at random, many times, and keep the best try.
  Problem.prototype.shakePass = function () {
    var k = this.k, n = this.n, lab = this.lab, xadj = this.xadj, adj = this.adj, pops = this.pops, rng = this.rng;
    var t = this.target, slack = t * this.o.tolerance, i, e, q, changed = 0;
    var bad = [];
    for (q = 0; q < k; q++) if (Math.abs(pops[q] - t) > slack) bad.push(q);
    if (!bad.length || bad.length > 40) return 0;
    for (var b = 0; b < bad.length; b++) {
      var start = bad[b];
      if (Math.abs(pops[start] - t) <= slack) continue;
      var near = new Set([start]);
      for (var ring = 0; ring < 2; ring++) {
        var was = new Set(near);
        for (i = 0; i < n; i++) if (was.has(lab[i])) for (e = xadj[i]; e < xadj[i + 1]; e++) near.add(lab[adj[e]]);
      }
      var units = [], pieces = Array.from(near);
      for (i = 0; i < n; i++) if (near.has(lab[i])) units.push(i);
      var score = function () {
        var sum = 0;
        for (var j = 0; j < pieces.length; j++) {
          var over = Math.max(0, Math.abs(pops[pieces[j]] - t) - slack) / t;
          sum += over + 10 * over * over;
        }
        return sum;
      };
      var best = score(), first = best, keep = units.map(function (u) { return lab[u]; });
      for (var step = 0; step < 250 && best > 0; step++) {
        var u = units[Math.floor(rng() * units.length)];
        // Prefer the uneven pieces.
        if (Math.abs(pops[lab[u]] - t) <= slack && rng() < 0.6) continue;
        var other = [];
        for (e = xadj[u]; e < xadj[u + 1]; e++) if (lab[adj[e]] !== lab[u] && near.has(lab[adj[e]])) other.push(adj[e]);
        if (!other.length) continue;
        if (!this.recom(u, other[Math.floor(rng() * other.length)], 'shake', 0)) continue;
        var now = score();
        if (now < best - 1e-12) { best = now; keep = units.map(function (v) { return lab[v]; }); }
        else if (now > best + 1) units.forEach(function (v, j) { lab[v] = keep[j]; }), this.tally();
      }
      units.forEach(function (v, j) { lab[v] = keep[j]; });
      this.tally();
      if (best < first - 1e-12) changed++;
    }
    return changed;
  };

  // Bring every piece within tolerance, as far as the unit sizes allow. A tolerance under 2% is tried after 2% and
  // kept only if it ends closer, so asking for less never gives a more uneven map.
  Problem.prototype.balance = function* (tries) {
    var asked = this.o, loose = Math.max(asked.tolerance, 0.02);
    var rounds = asked.tolerance < loose ? [loose, asked.tolerance] : [loose];
    for (var r = 0; r < rounds.length; r++) {
      this.o = Object.assign({}, asked, { tolerance: rounds[r] });
      // A piece the first try leaves uneven often comes right on another, while each try still helps.
      for (var again = 0; again < (r ? 1 : tries); again++) {
        var was = this.dev(), keep = this.lab.slice();
        yield* this.balanceOnce();
        this.tally();
        if (this.dev() > was) { this.lab.set(keep); this.tally(); this.prepare(); break; }
        if (this.dev() <= rounds[r] || this.dev() > was * 0.9) break;
      }
    }
    this.o = asked;
  };

  Problem.prototype.balanceOnce = function* () {
    var tol = this.o.tolerance, best = this.dev(), stall = 0, i;
    if (this.k < 2) return;
    for (var pass = 0; pass < 60 && this.dev() > tol; pass++) {
      var moves = this.flowPass();
      if (pass % 4 === 3) yield;
      var d = this.dev();
      if (d < best * 0.98) { best = d; stall = 0; } else stall++;
      if (!moves || stall >= 6) break;
    }
    // Recut the pairs that are still uneven.
    var idle = 0;
    for (var round = 0; round < 80 && this.dev() > tol && idle < 6; round++) {
      var edges = this.cutEdges(), pops = this.pops, t = this.target, pairs = [], seen = new Set(), lab = this.lab;
      for (i = 0; i < edges.length; i += 2) {
        var A = lab[edges[i]], B = lab[edges[i + 1]], key = A < B ? A * 1024 + B : B * 1024 + A;
        if (seen.has(key)) continue;
        var worst = Math.max(Math.abs(pops[A] / t - 1), Math.abs(pops[B] / t - 1));
        if (worst <= tol) continue;
        seen.add(key);
        pairs.push({ u: edges[i], v: edges[i + 1], gap: Math.abs(pops[A] - pops[B]) + this.rng() * t * 0.01 });
      }
      pairs.sort(function (a, b) { return b.gap - a.gap; });
      var done = 0, used = 0, limit = Math.max(20, Math.ceil(2e5 / (2 * this.n / this.k)));
      for (i = 0; i < pairs.length && used < limit; i++) {
        var p = pairs[i];
        if (lab[p.u] === lab[p.v]) continue;
        used++;
        if (this.recom(p.u, p.v, 'balance', 0)) done++;
      }
      idle = done ? 0 : idle + 1;
      if (round % 6 === 5 && this.dev() > tol) this.flowPass();
      yield;
    }
    // Last resort for the few pieces still uneven.
    this.prepare();
    for (var c = 0; c < 16 && this.dev() > tol; c++) {
      var n1 = this.chainPass();
      yield;
      if (!n1) {
        n1 = this.shakePass();
        yield;
        if (!n1) break;
      }
    }
  };

  /* ---------------- seeds: the algorithms ---------------- */

  // Coordinates pulled towards the centre of each group a weight asks to keep whole.
  Problem.prototype.warped = function () {
    var n = this.n, x = Float64Array.from(this.x), y = Float64Array.from(this.y), W = this.o.weights, mass = this.mass;
    var pull = function (of, s) {
      if (!of || !s) return;
      var sum = new Map(), i;
      for (i = 0; i < n; i++) {
        if (of[i] < 0) continue;
        var c = sum.get(of[i]);
        if (!c) sum.set(of[i], c = [0, 0, 0]);
        var m = mass[i] + 1e-6;
        c[0] += m * x[i]; c[1] += m * y[i]; c[2] += m;
      }
      for (i = 0; i < n; i++) {
        if (of[i] < 0) continue;
        c = sum.get(of[i]);
        x[i] += 0.95 * s * (c[0] / c[2] - x[i]); y[i] += 0.95 * s * (c[1] / c[2] - y[i]);
      }
    };
    pull(this.place, W.city);
    pull(this.county, this.countyW);
    pull(this.state, W.state);
    pull(this.today, W.today);
    return { x: x, y: y };
  };

  // Split the units in two again and again. Each half grows as one connected piece in the order of the projection.
  Problem.prototype.bisect = function (angles) {
    var self = this, lab = this.lab, xadj = this.xadj, adj = this.adj, w = this.w, mass = this.mass, rng = this.rng;
    var pos = this.warped(), X = pos.x, Y = pos.y, inSet = this.stamp, side = this.side;
    function grow(units, k, want, cos, sin) {
      var tag = ++self.tick * 2, i, e;
      for (i = 0; i < units.length; i++) { inSet[units[i]] = tag; side[units[i]] = 0; }
      var key = function (u) { return X[u] * cos + Y[u] * sin + 1e-7 * (self.x[u] * cos + self.y[u] * sin); };
      var first = units[0], low = Infinity;
      for (i = 0; i < units.length; i++) { var v = key(units[i]); if (v < low) { low = v; first = units[i]; } }
      var heap = new Heap(), got = 0, count = 0, n1 = Math.ceil(k / 2);
      heap.push(low, first);
      while (heap.k.length) {
        var u = heap.pop();
        if (side[u] === 1) continue;
        if (count >= n1 && (got + mass[u] / 2 > want || units.length - count <= k - n1)) break;
        side[u] = 1; got += mass[u]; count++;
        for (e = xadj[u]; e < xadj[u + 1]; e++) {
          var q = adj[e];
          if (inSet[q] === tag && side[q] === 0) heap.push(key(q), q);
        }
      }
      // The rest may have broken apart; keep its biggest part and hand the others to the first half.
      var parts = [];
      for (i = 0; i < units.length; i++) {
        var s = units[i];
        if (side[s] !== 0) continue;
        var part = [s], m = 0;
        side[s] = 2;
        for (var h = 0; h < part.length; h++) {
          var p = part[h];
          m += mass[p];
          for (e = xadj[p]; e < xadj[p + 1]; e++) {
            var r = adj[e];
            if (inSet[r] === tag && side[r] === 0) { side[r] = 2; part.push(r); }
          }
        }
        parts.push({ units: part, mass: m });
      }
      parts.sort(function (a, b) { return b.mass - a.mass || b.units.length - a.units.length; });
      for (i = 1; i < parts.length; i++) parts[i].units.forEach(function (u) { side[u] = 1; });
      var cut = 0;
      var one = [], two = [], a = 0, b = 0;
      for (i = 0; i < units.length; i++) {
        var z = units[i];
        if (side[z] === 1) {
          one.push(z); a += mass[z];
          for (e = xadj[z]; e < xadj[z + 1]; e++) if (inSet[adj[e]] === tag && side[adj[e]] === 2) cut += w[e];
        } else { two.push(z); b += mass[z]; }
      }
      return { one: one, two: two, a: a, b: b, cut: cut };
    }
    function rec(units, k, base) {
      if (k === 1) { units.forEach(function (u) { lab[u] = base; }); return; }
      var total = 0, i, mx = 0, my = 0;
      for (i = 0; i < units.length; i++) { total += mass[units[i]]; mx += X[units[i]]; my += Y[units[i]]; }
      mx /= units.length; my /= units.length;
      var sxx = 0, syy = 0, sxy = 0;
      for (i = 0; i < units.length; i++) {
        var dx = X[units[i]] - mx, dy = Y[units[i]] - my;
        sxx += dx * dx; syy += dy * dy; sxy += dx * dy;
      }
      var want = total * Math.ceil(k / 2) / k, list = [], best = null, score = Infinity;
      if (angles === 'axis') list = [sxx >= syy ? 0 : Math.PI / 2];
      else {
        var main = 0.5 * Math.atan2(2 * sxy, sxx - syy), turn = rng() * 0.5 - 0.25;
        list = [main, main + turn + 0.5, main + turn - 0.5, main + turn + 1.1, main + turn - 1.1];
      }
      for (i = 0; i < list.length; i++) {
        var got = grow(units, k, want, Math.cos(list[i]), Math.sin(list[i]));
        var sc = got.cut * (1 + 20 * Math.abs(got.a - want) / (total / k || 1));
        if (sc < score && got.one.length && got.two.length) { score = sc; best = got; }
      }
      if (!best) { units.forEach(function (u, j) { lab[u] = base + j % k; }); return; }
      var n1 = Math.ceil(k / 2);
      // Never give a half more pieces than it has units.
      n1 = Math.min(n1, best.one.length);
      if (k - n1 > best.two.length) n1 = k - best.two.length;
      rec(best.one, n1, base);
      rec(best.two, k - n1, base + n1);
    }
    var all = [];
    for (var i = 0; i < this.n; i++) all.push(i);
    rec(all, this.k, 0);
  };

  // Units in the order of a Hilbert curve over the plane: the leaves of a square mesh, walked end to end.
  function hilbertOrder(x, y, n) {
    var x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity, i;
    for (i = 0; i < n; i++) { x0 = Math.min(x0, x[i]); x1 = Math.max(x1, x[i]); y0 = Math.min(y0, y[i]); y1 = Math.max(y1, y[i]); }
    var span = Math.max(x1 - x0, y1 - y0) || 1, key = new Float64Array(n), order = [];
    for (i = 0; i < n; i++) {
      var px = Math.floor((x[i] - x0) / span * 4095), py = Math.floor((y[i] - y0) / span * 4095), d = 0;
      for (var s = 2048; s > 0; s >>= 1) {
        var rx = (px & s) > 0 ? 1 : 0, ry = (py & s) > 0 ? 1 : 0;
        d += s * s * ((3 * rx) ^ ry);
        if (!ry) {
          if (rx) { px = s - 1 - px; py = s - 1 - py; }
          var t = px; px = py; py = t;
        }
      }
      key[i] = d; order.push(i);
    }
    order.sort(function (a, b) { return key[a] - key[b] || a - b; });
    return order;
  }

  Problem.prototype.mesh = function () {
    var pos = this.warped(), order = hilbertOrder(pos.x, pos.y, this.n), done = 0;
    for (var i = 0; i < order.length; i++) {
      var u = order[i];
      this.lab[u] = Math.min(this.k - 1, Math.floor((done + this.mass[u] / 2) / this.target));
      done += this.mass[u];
    }
  };

  // Power diagram: each unit goes to the centre with the least squared distance minus that centre's weight.
  Problem.prototype.power = function* () {
    var n = this.n, k = this.k, mass = this.mass, rng = this.rng, i, j, it;
    var pos = this.warped(), X = pos.x, Y = pos.y;
    var order = hilbertOrder(X, Y, n), cx = new Float64Array(k), cy = new Float64Array(k), done = 0, c = 0, off = rng();
    for (i = 0; i < n && c < k; i++) {
      done += mass[order[i]];
      while (c < k && done >= (c + off) * this.target) { cx[c] = X[order[i]]; cy[c] = Y[order[i]]; c++; }
    }
    for (; c < k; c++) { var r = Math.floor(rng() * n); cx[c] = X[r]; cy[c] = Y[r]; }
    var x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (i = 0; i < n; i++) { x0 = Math.min(x0, X[i]); x1 = Math.max(x1, X[i]); y0 = Math.min(y0, Y[i]); y1 = Math.max(y1, Y[i]); }
    var side = Math.max(1, Math.round(Math.sqrt(k / 2))), cw = (x1 - x0) / side || 1, ch = (y1 - y0) / side || 1;
    var cellX = function (v) { return Math.max(0, Math.min(side - 1, Math.floor((v - x0) / cw))); };
    var cellY = function (v) { return Math.max(0, Math.min(side - 1, Math.floor((v - y0) / ch))); };
    var K = Math.min(k, 12), cand = new Int32Array(n * K), dist = new Float64Array(n * K);
    var wt = new Float64Array(k), scale = new Float64Array(k), got = new Float64Array(k), lab = this.lab;
    function nearest() {
      var cells = new Map(), a, b;
      for (var q = 0; q < k; q++) {
        var key = cellY(cy[q]) * side + cellX(cx[q]);
        var list = cells.get(key);
        if (!list) cells.set(key, list = []);
        list.push(q);
      }
      var bd = new Float64Array(K), bi = new Int32Array(K);
      for (var u = 0; u < n; u++) {
        var gx = cellX(X[u]), gy = cellY(Y[u]), found = 0;
        for (var ring = 0; ring <= side; ring++) {
          if (found === K && (ring - 1) * Math.min(cw, ch) > 0 && bd[K - 1] <= Math.pow((ring - 1) * Math.min(cw, ch), 2)) break;
          for (a = gy - ring; a <= gy + ring; a++) {
            if (a < 0 || a >= side) continue;
            var step = Math.abs(a - gy) === ring ? 1 : 2 * ring;
            for (b = gx - ring; b <= gx + ring; b += step || 1) {
              if (b < 0 || b >= side) continue;
              var l = cells.get(a * side + b);
              if (!l) continue;
              for (var z = 0; z < l.length; z++) {
                var d = (X[u] - cx[l[z]]) * (X[u] - cx[l[z]]) + (Y[u] - cy[l[z]]) * (Y[u] - cy[l[z]]);
                if (found === K && d >= bd[K - 1]) continue;
                var s = found < K ? found++ : K - 1;
                while (s > 0 && bd[s - 1] > d) { bd[s] = bd[s - 1]; bi[s] = bi[s - 1]; s--; }
                bd[s] = d; bi[s] = l[z];
              }
            }
          }
        }
        for (a = 0; a < K; a++) { cand[u * K + a] = bi[a]; dist[u * K + a] = bd[a]; }
      }
    }
    for (it = 0; it < 32; it++) {
      if (it < 16 && it % 3 === 0) nearest();
      got.fill(0);
      for (i = 0; i < n; i++) {
        var best = 0, bv = Infinity;
        for (j = 0; j < K; j++) {
          var v = dist[i * K + j] - wt[cand[i * K + j]];
          if (v < bv) { bv = v; best = cand[i * K + j]; }
        }
        lab[i] = best; got[best] += mass[i];
      }
      if (it === 31) break;
      var mx = new Float64Array(k), my = new Float64Array(k), mm = new Float64Array(k);
      scale.fill(0);
      for (i = 0; i < n; i++) {
        var q = lab[i], m = mass[i] + 1e-6;
        mx[q] += m * X[i]; my[q] += m * Y[i]; mm[q] += m;
        scale[q] += m * ((X[i] - cx[q]) * (X[i] - cx[q]) + (Y[i] - cy[q]) * (Y[i] - cy[q]));
      }
      var avg = 0;
      for (j = 0; j < k; j++) if (mm[j]) { scale[j] /= mm[j]; avg += scale[j]; }
      avg = avg / k || 1;
      for (j = 0; j < k; j++) {
        var excess = Math.max(-1, Math.min(1, got[j] / this.target - 1));
        wt[j] -= 0.6 * excess * (scale[j] || avg) * (it < 24 ? 1 : 0.5);
        if (it < 16 && mm[j]) {
          cx[j] = mx[j] / mm[j]; cy[j] = my[j] / mm[j];
        }
      }
      if (it < 15 && it % 3 === 2) nearest();
      else if (it < 16) for (i = 0; i < n; i++) for (j = 0; j < K; j++) {
        var z = cand[i * K + j];
        dist[i * K + j] = (X[i] - cx[z]) * (X[i] - cx[z]) + (Y[i] - cy[z]) * (Y[i] - cy[z]);
      }
      if (it % 8 === 7) yield;
    }
  };

  // Short borders: merge the two neighbours whose shared border is dearest to cut, until k groups remain.
  Problem.prototype.agglomerate = function () {
    var n = this.n, k = this.k, rng = this.rng, i, e;
    var par = new Int32Array(n), mass = Float64Array.from(this.mass), links = [];
    for (i = 0; i < n; i++) {
      par[i] = i;
      var map = new Map();
      for (e = this.xadj[i]; e < this.xadj[i + 1]; e++) map.set(this.adj[e], (map.get(this.adj[e]) || 0) + this.w[e]);
      links.push(map);
    }
    var find = function (u) { while (par[u] !== u) { par[u] = par[par[u]]; u = par[u]; } return u; };
    var count = n, cap = this.target * 1.05, unit = this.target;
    var alive = [];
    for (i = 0; i < n; i++) alive.push(i);
    var merge = function (a, b) {
      if (links[a].size < links[b].size) { var t = a; a = b; b = t; }
      par[b] = a; mass[a] += mass[b];
      links[b].forEach(function (w, c) {
        links[c].delete(b);
        if (c === a) return;
        links[a].set(c, (links[a].get(c) || 0) + w);
        links[c].set(a, (links[c].get(a) || 0) + w);
      });
      links[a].delete(b); links[b] = null;
      count--;
    };
    while (count > k) {
      alive = alive.filter(function (u) { return par[u] === u; });
      var order = alive.map(function (u) { return [mass[u] / unit + 0.3 * rng() * count / n, u]; });
      order.sort(function (p, q) { return p[0] - q[0] || p[1] - q[1]; });
      var touched = new Uint8Array(n), merged = 0;
      for (i = 0; i < order.length && count > k; i++) {
        var u = order[i][1];
        if (par[u] !== u || touched[u]) continue;
        var best = -1, bv = 0;
        links[u].forEach(function (w, v) {
          if (touched[v] || mass[u] + mass[v] > cap) return;
          var s = w / Math.sqrt((mass[u] + unit * 0.02) * (mass[v] + unit * 0.02));
          if (s > bv) { bv = s; best = v; }
        });
        if (best < 0) continue;
        merge(u, best); touched[find(u)] = 1; merged++;
      }
      if (merged < 1 + count / 50) cap *= 1.15;
    }
    var id = new Map();
    for (i = 0; i < n; i++) {
      var r = find(i);
      if (!id.has(r)) id.set(r, id.size);
      this.lab[i] = id.get(r);
    }
  };

  // Today's districts as the start, when there are exactly k of them here.
  Problem.prototype.fromToday = function () {
    var ids = Array.from(new Set(this.today)).sort(function (a, b) { return a - b; });
    if (ids.length !== this.k) return false;
    var at = new Map(ids.map(function (d, i) { return [d, i]; }));
    for (var u = 0; u < this.n; u++) this.lab[u] = at.get(this.today[u]);
    return true;
  };

  Problem.prototype.seed = function* () {
    var alg = this.o.algorithm, W = this.o.weights;
    if (this.k === 1) this.lab.fill(0);
    else if (W.today >= 0.5 && this.today && this.fromToday()) { /* started from today's map */ }
    else if (alg === 'power') yield* this.power();
    else if (alg === 'short') this.agglomerate();
    else if (alg === 'mesh') this.mesh();
    else if (alg === 'straight') this.bisect('axis');
    else if (alg === 'counties') this.bisect('axis');
    else this.bisect('free');
    this.repair();
  };

  // Join two neighbouring pieces and cut them again, `steps` times. Heat lets a longer border pass early on.
  Problem.prototype.recut = function* (steps, heat) {
    var edges = this.cutEdges(), every = Math.max(1, Math.floor(steps / 12)), since = 0;
    for (var s = 0; s < steps; s++) {
      if (since > this.k / 2 + 10 || !edges.length) { edges = this.cutEdges(); since = 0; }
      var j = 2 * Math.floor(this.rng() * (edges.length / 2)), u = edges[j], v = edges[j + 1];
      if (this.lab[u] === this.lab[v]) { since += 1; continue; }
      if (this.recom(u, v, 'cost', heat * (1 - s / steps) * (this.rng() < 0.5 ? 1 : 0))) since++;
      if (s % every === every - 1) yield;
    }
  };

  Problem.prototype.improve = function* () {
    var o = this.o, W = o.weights, alg = o.algorithm, k = this.k, i;
    if (k < 2) return;
    yield* this.balance(3);
    var heaviest = 0;
    WEIGHTS.forEach(function (name) { if (W[name] > heaviest) heaviest = W[name]; });
    if (this.countyW > heaviest) heaviest = this.countyW;
    // Cut pairs again: the state solver does this many times, the others only when a setting asks for it.
    var steps = 0, per = alg === 'anneal' ? 60 : alg === 'short' ? 1.5 : 0;
    var extra = Math.max(W.state, W.county, W.city, W.water, W.ridge, W.social, W.flow, W.compact, W.today * 0.3, this.countyW);
    per += 5 * extra;
    // Rivers and ridges bend, so it takes more tries to find a border that stays on one.
    if (alg === 'anneal' && (W.water || W.ridge)) per *= 3;
    if (per > 0) {
      var size = 2 * this.n / k;
      steps = Math.min(Math.round(per * k), Math.ceil((alg === 'anneal' ? (W.water || W.ridge ? 6e7 : 2e7) : 2e6) / size));
      steps = Math.max(steps, alg === 'anneal' ? 200 : 30);
      yield* this.recut(steps, alg === 'anneal' ? 6 * this.meanW : 0);
    }
    var passes = alg === 'short' || alg === 'counties' || heaviest > 0 ? 8 : alg === 'anneal' || alg === 'power' ? 4 : 0;
    for (i = 0; i < passes; i++) {
      if (!this.refinePass()) break;
      if (i % 2) yield;
    }
    yield* this.balance(2);
    // Balancing leaves ragged edges: cut some pairs again, then smooth for as long as that helps.
    if (steps) yield* this.recut(Math.ceil(steps / 4), 0);
    for (i = 0; i < 25 && this.refinePass(); i++) if (i % 4 === 3) yield;
  };

  /* ---------------- the whole job ---------------- */

  function clamp01(v) { v = +v; return v > 0 ? Math.min(1, v) : 0; }

  function normalize(g, opt) {
    opt = opt || {};
    var o = {
      k: Math.round(+opt.k || 435),
      algorithm: ALGORITHMS.indexOf(opt.algorithm) >= 0 ? opt.algorithm : 'bisect',
      weights: {}, size: clamp01(opt.size),
      tolerance: opt.tolerance > 0 ? +opt.tolerance : 0.02,
      seed: Math.round(+opt.seed || 0),
      tries: Math.max(1, Math.min(20, Math.round(+opt.tries || 1))), // whole-area jobs only: keep the best of so many maps
      stateOnly: opt.stateOnly >= 0 ? Math.round(opt.stateOnly) : -1,
      notes: []
    };
    WEIGHTS.forEach(function (name) { o.weights[name] = clamp01(opt.weights && opt.weights[name]); });
    if (opt.algorithm && o.algorithm !== opt.algorithm) o.notes.push('There is no algorithm called "' + opt.algorithm + '", so recursive bisection was used.');
    var k = Math.max(2, Math.min(1200, o.k));
    if (k !== o.k) o.notes.push('The number of pieces must be from 2 to 1200, so ' + k + ' was used.');
    o.k = k;
    if (o.stateOnly >= 0 && !g.byState[o.stateOnly]) {
      o.notes.push('That state has no units, so the whole country was used.');
      o.stateOnly = -1;
    }
    return o;
  }

  function off(o, name, why) {
    if (o.weights[name]) { o.weights[name] = 0; o.notes.push(why); }
  }

  function checkWeights(g, o, seatsHere) {
    var need = { county: g.county, city: g.metro, water: g.water, ridge: g.ridge, social: g.sci, flow: g.flow, today: g.today };
    var words = { county: 'counties', city: 'big metros', water: 'rivers and lakes', ridge: 'mountain ridges', social: 'social ties', flow: 'commuting ties', today: "today's map" };
    Object.keys(need).forEach(function (name) {
      if (!need[name]) off(o, name, 'The data has nothing on ' + words[name] + ', so that setting has no effect.');
    });
    if (o.stateOnly >= 0) off(o, 'state', 'Only one state is being drawn, so keeping state lines has no effect.');
    if (o.k !== seatsHere) off(o, 'today', "Today's map has " + seatsHere + (seatsHere === 1 ? ' district' : ' districts') + ' here and you asked for ' + o.k + ', so staying near it has no effect.');
    if (o.weights.social && g.tieSource) {
      o.notes.push(g.tieSource === 'sci' ? 'Social ties are friendship links between counties.' :
        'Social ties are commuting between counties; the data has no friendship measure.');
    }
    if (o.algorithm === 'counties' && !g.county) o.notes.push('The data has no counties, so "counties first" works like straight cuts.');
  }

  // Huntington-Hill: every state gets one seat, then the next seat goes to the highest priority.
  function apportion(pops, units, k) {
    var seats = pops.map(function (p, s) { return units[s] ? 1 : 0; });
    var given = seats.reduce(function (a, b) { return a + b; }, 0);
    var heap = new Heap();
    pops.forEach(function (p, s) { if (units[s] > 1) heap.push(-p / Math.sqrt(2), s); });
    while (given < k && heap.k.length) {
      var s = heap.pop();
      seats[s]++; given++;
      if (seats[s] < units[s]) heap.push(-pops[s] / Math.sqrt(seats[s] * (seats[s] + 1)), s);
    }
    return seats;
  }

  // The problem data for a list of units (all of them when ids is null).
  function extract(g, ids, mass) {
    var at = new Int32Array(g.n).fill(-1), i, n = ids.length;
    for (i = 0; i < n; i++) at[ids[i]] = i;
    var a = [], b = [], base = [], len = [], wat = [], rid = [], sci = [], flow = [], mean = 0, many = 0;
    for (i = 0; i < g.m; i++) if (g.km[i] > 0) { mean += g.km[i]; many++; }
    mean = mean / many || 1;
    for (i = 0; i < g.m; i++) {
      var u = at[g.a[i]], v = at[g.b[i]];
      if (u < 0 || v < 0) continue;
      a.push(u); b.push(v);
      len.push(g.km[i] / mean);
      base.push(g.km[i] > 0 ? 0.2 + 0.8 * Math.min(6, g.km[i] / mean) : 0.4);
      if (g.water) wat.push(g.water[i]);
      if (g.ridge) rid.push(g.ridge[i]);
      if (g.sci) sci.push(g.sci[i]);
      if (g.flow) flow.push(g.flow[i]);
    }
    var take = function (arr, Type) {
      if (!arr) return null;
      var out = new Type(n);
      for (var j = 0; j < n; j++) out[j] = arr[ids[j]];
      return out;
    };
    return {
      n: n, a: a, b: b, base: base, len: len, wat: g.water && wat, rid: g.ridge && rid, sci: g.sci && sci, flow: g.flow && flow,
      x: take(g.x, Float64Array), y: take(g.y, Float64Array), mass: take(mass, Float64Array), area: take(g.area, Float64Array),
      county: take(g.county, Int32Array), state: take(g.state, Int32Array), place: take(g.metro, Int32Array),
      today: take(g.today, Int32Array)
    };
  }

  // The states as units, for fewer pieces than states that must stay whole.
  function stateGraph(g, list, mass) {
    var n = list.length, at = new Map(list.map(function (s, i) { return [s, i]; }));
    var raw = { n: n, a: [], b: [], base: [], len: [], wat: null, rid: null, sci: null, flow: null, county: null, state: null, place: null, today: null };
    raw.x = new Float64Array(n); raw.y = new Float64Array(n); raw.mass = new Float64Array(n); raw.area = new Float64Array(n);
    list.forEach(function (s, i) {
      g.byState[s].forEach(function (u) {
        var m = g.pop[u] + 1;
        raw.x[i] += m * g.x[u]; raw.y[i] += m * g.y[u]; raw.mass[i] += mass[u]; raw.area[i] += g.area[u];
      });
      var w = g.byState[s].reduce(function (t, u) { return t + g.pop[u] + 1; }, 0);
      raw.x[i] /= w; raw.y[i] /= w;
    });
    var seen = new Map();
    for (var e = 0; e < g.m; e++) {
      var p = at.get(g.state[g.a[e]]), q = at.get(g.state[g.b[e]]);
      if (p === q) continue;
      var key = Math.min(p, q) * 1024 + Math.max(p, q), len = g.km[e];
      if (seen.has(key)) { raw.base[seen.get(key)] += len / 100; raw.len[seen.get(key)] += len / 100; }
      else { seen.set(key, raw.a.length); raw.a.push(p); raw.b.push(q); raw.base.push(0.4 + len / 100); raw.len.push(len / 100); }
    }
    return raw;
  }

  // A share as a percentage, with enough digits to tell it from "not".
  function pct(v, not) {
    for (var d = v >= 0.1 ? 0 : 1; d < 12; d++) {
      var s = (v * 100).toFixed(d);
      if (+s > 0 && (not === undefined || s !== (not * 100).toFixed(d))) break;
    }
    return (v * 100).toFixed(Math.min(d, 12)).replace(/(\.\d*?)0+$/, "$1").replace(/\.$/, "") + "%";
  }

  function* solve(g, opt) {
    var o = normalize(g, opt), i, n = g.n;
    var ids = [];
    if (o.stateOnly >= 0) ids = g.byState[o.stateOnly];
    else for (i = 0; i < n; i++) ids.push(i);
    var seatsHere = 435;
    if (o.stateOnly >= 0) {
      var st = g.states[o.stateOnly];
      seatsHere = st && st[2] ? st[2] : g.today ? new Set(ids.map(function (u) { return g.today[u]; })).size : 0;
    }
    if (o.k > ids.length) {
      o.notes.push('There are only ' + ids.length + ' units here, so only ' + ids.length + ' pieces could be made.');
      o.k = ids.length;
    }
    checkWeights(g, o, seatsHere);
    var k = o.k, P = 0, A = 0;
    ids.forEach(function (u) { P += g.pop[u]; A += g.area[u]; });
    var mass = new Float64Array(n);
    ids.forEach(function (u) { mass[u] = (1 - o.size) * g.pop[u] + o.size * g.area[u] * (P / (A || 1)); });
    var labels = new Int16Array(n).fill(-1);
    var jobs = [], grouped = null;
    var present = [];
    g.byState.forEach(function (l, s) { if (l && o.stateOnly < 0) present.push(s); });

    if (o.weights.state >= 1 && present.length > 1) {
      if (k >= present.length) {
        var pops = [], units = [];
        present.forEach(function (s) {
          var l = g.byState[s];
          pops.push(l.reduce(function (t, u) { return t + mass[u]; }, 0)); units.push(l.length);
        });
        var seats = apportion(pops, units, k), base = 0;
        present.forEach(function (s, j) {
          jobs.push({ ids: g.byState[s], k: seats[j], base: base, seed: o.seed * 131 + s + 1 });
          base += seats[j];
        });
        o.notes.push('No piece crosses a state line. Seats are shared among the states by Huntington-Hill, so pieces are equal within a state but not between states.');
      } else {
        grouped = present;
        jobs.push({ raw: stateGraph(g, present, mass), k: k, base: 0, seed: o.seed });
        o.notes.push('With fewer pieces than states, each piece is a group of whole states.');
      }
    } else jobs.push({ ids: ids, k: k, base: 0, seed: o.seed });

    var write = function (job) {
      var lab = job.p.lab;
      if (grouped) grouped.forEach(function (s, j) { g.byState[s].forEach(function (u) { labels[u] = lab[j]; }); });
      else for (var j = 0; j < job.ids.length; j++) labels[job.ids[j]] = job.base + lab[j];
    };
    // stats are worked out when first read, so a caller that only draws the map does not pay for them.
    var emit = function (progress, notes) {
      var copy = labels.slice(), said = notes.slice(), done = null;
      return {
        labels: copy, progress: progress,
        get stats() {
          if (!done) { done = stats(g, copy, k, o); done.notes = said; }
          return done;
        }
      };
    };

    // First a quick valid map (connected, k pieces), then balance and refine.
    for (var j = 0; j < jobs.length; j++) {
      var job = jobs[j];
      var raw = job.raw || extract(g, job.ids, mass);
      job.p = new Problem(raw, job.k, o, makeRng(job.seed));
      var seeding = job.p.seed();
      while (!seeding.next().done) { /* quiet: the labels are not yet valid */ }
      write(job);
    }
    var progress = 0.2;
    yield emit(progress, o.notes);
    for (j = 0; j < jobs.length; j++) {
      job = jobs[j];
      // Several tries of one job: finish each, keep the one that serves the settings best (see cost()).
      for (var t = 1, best = null; o.tries > 1 && jobs.length === 1 && t <= o.tries; t++) {
        if (t > 1) {
          job.p = new Problem(job.raw || extract(g, job.ids, mass), job.k, o, makeRng(job.seed * 31 + t * 7919));
          var again = job.p.seed();
          while (!again.next().done) { /* not yet valid */ }
        }
        var run = job.p.improve();
        while (!run.next().done) { /* quiet: only whole tries are shown */ }
        job.p.tally();
        var price = job.p.cost();
        if (!best || price < best.price) { best = { p: job.p, price: price }; write(job); }
        progress = Math.max(progress, 0.2 + 0.79 * t / o.tries);
        yield emit(progress, o.notes);
      }
      if (best) { job.p = best.p; write(job); continue; }
      var work = job.p.improve();
      var steps = 0;
      while (!work.next().done) {
        job.p.tally();
        write(job);
        steps++;
        progress = Math.max(progress, 0.2 + 0.79 * (j + 1 - 1 / (1 + steps / 12)) / jobs.length);
        yield emit(progress, o.notes);
      }
      job.p.tally();
      write(job);
    }

    var notes = o.notes.slice();
    var final = emit(1, notes), off2 = 0;
    jobs.forEach(function (job) { off2 = Math.max(off2, job.p.dev()); });
    var what = o.size === 0 ? 'People' : o.size === 1 ? 'Land area' : 'The blend of people and area';
    if (off2 > o.tolerance + 1e-9) {
      var huge = 0, most = 0, out = 0;
      jobs.forEach(function (job) {
        var p = job.p;
        for (var u = 0; u < p.n; u++) if (p.mass[u] > p.target * (1 + o.tolerance)) { huge++; most = Math.max(most, p.mass[u] / p.target); }
        for (var q = 0; q < p.k; q++) if (Math.abs(p.pops[q] / p.target - 1) > o.tolerance + 1e-9) out++;
      });
      var why = grouped ? ' Whole states cannot be split.' : !huge ? ' The units are too big or too tightly joined for this many pieces.' :
        ' ' + (huge === 1 ? '1 unit is' : huge + ' units are each') + ' bigger than one piece (the largest is ' + +most.toFixed(1) +
        ' times a piece) and units cannot be cut.';
      final.stats.notes.push(what + ' could only be balanced to within ' + pct(off2, o.tolerance) + ' of an equal share, not ' +
        pct(o.tolerance) + '. ' + out + ' of ' + k + ' pieces are outside that.' + why);
    }
    if (jobs.length > 1 && final.stats.max_dev > o.tolerance) {
      final.stats.notes.push('Across state lines the pieces differ by up to ' + pct(final.stats.max_dev) + ' from the national share.');
    }
    if (o.size > 0) final.stats.notes.push('Pieces are sized partly by land area, so they do not hold equal numbers of people.');
    if (g.county && (o.weights.county > 0 || o.algorithm === 'counties')) {
      // A piece is sized within its job: the whole area, or one state when no piece crosses a state line.
      var big = 0;
      jobs.forEach(function (job) {
        if (!job.ids) return;
        var by = new Map();
        job.ids.forEach(function (u) { by.set(g.county[u], (by.get(g.county[u]) || 0) + mass[u]); });
        by.forEach(function (m) { if (m > job.p.target * (1 + o.tolerance)) big++; });
      });
      if (big) final.stats.notes.push(big + (big === 1 ? ' county is' : ' counties are') + ' bigger than one piece and must be split.');
    }
    yield final;
  }

  /* ---------------- states of your own ---------------- */

  var CAPITALS = 'Montgomery,Juneau,Phoenix,Little Rock,Sacramento,Denver,Hartford,Dover,Tallahassee,Atlanta,Honolulu,Boise,Springfield,Indianapolis,Des Moines,Topeka,Frankfort,Baton Rouge,Augusta,Annapolis,Boston,Lansing,St. Paul,Jackson,Jefferson City,Helena,Lincoln,Carson City,Concord,Trenton,Santa Fe,Albany,Raleigh,Bismarck,Columbus,Oklahoma City,Salem,Harrisburg,Providence,Columbia,Pierre,Nashville,Austin,Salt Lake City,Montpelier,Richmond,Olympia,Charleston,Madison,Cheyenne'.split(',');
  var CAPITAL_OF = 'AL,AK,AZ,AR,CA,CO,CT,DE,FL,GA,HI,ID,IL,IN,IA,KS,KY,LA,ME,MD,MA,MI,MN,MS,MO,MT,NE,NV,NH,NJ,NM,NY,NC,ND,OH,OK,OR,PA,RI,SC,SD,TN,TX,UT,VT,VA,WA,WV,WI,WY'.split(',');
  var WAYS = ['even', 'city', 'capital', 'ties', 'mine'];

  // "Nashville-Davidson metropolitan government (balance)" is Nashville to everybody.
  function plainName(name) {
    if (/ \(balance\)$/.test(name)) name = name.replace(/( city| metropolitan government| metro government| unified government| consolidated government)? \(balance\)$/, '').split(/[\/-]/)[0];
    return name.replace(/^Urban /, '').replace(/^Boise City$/, 'Boise');
  }

  // Cities by people. A city in two states counts once in each.
  function cities(g) {
    var at = new Map(), list = [];
    if (g.place) for (var u = 0; u < g.n; u++) if (g.place[u] >= 0) {
      var key = g.place[u] * 1024 + g.state[u], c = at.get(key);
      if (!c) { at.set(key, c = { name: plainName(String(g.places[g.place[u]])), state: g.state[u], people: 0, unit: u }); list.push(c); }
      c.people += g.pop[u];
      if (g.pop[u] > g.pop[c.unit]) c.unit = u;
    }
    return list.sort(function (a, b) { return b.people - a.people || a.unit - b.unit; });
  }

  /* The places that states grow around: the capitals, or the biggest city of each of today's states. For fewer states the
   * ones whose state has more people come first; for more, the next biggest cities follow. No county gets two. */
  function centers(g, way, many) {
    var all = cities(g), people = g.byState.map(function (l) { return l ? l.reduce(function (t, u) { return t + g.pop[u]; }, 0) : 0; });
    var first = [], had = new Set();
    all.forEach(function (c) {
      var s = c.state, code = g.states[s] && g.states[s][0], cap = CAPITALS[CAPITAL_OF.indexOf(code)];
      if (had.has(s) || (way === 'capital' && cap && c.name !== cap)) return;
      had.add(s); first.push(c);
    });
    first.sort(function (a, b) { return way === 'capital' ? people[b.state] - people[a.state] : b.people - a.people; });
    var out = [], counties = new Set();
    first.concat(all).forEach(function (c) {
      var county = g.county ? g.county[c.unit] : c.unit;
      if (out.length >= many || counties.has(county)) return;
      counties.add(county); out.push(c);
    });
    return out;
  }

  // Counties as places that cannot be cut, with the roads between them: [neighbour, distance, tie].
  function countyMap(g) {
    var of = g.county || Int32Array.from({ length: g.n }, function (_, u) { return u; }), at = new Map(), node = new Int32Array(g.n), u, list = [];
    for (u = 0; u < g.n; u++) {
      if (!at.has(of[u])) { at.set(of[u], list.length); list.push({ units: [], people: 0, x: 0, y: 0, near: new Map() }); }
      var c = list[node[u] = at.get(of[u])], w = g.pop[u] + 1;
      c.units.push(u); c.people += g.pop[u]; c.x += w * g.x[u]; c.y += w * g.y[u];
    }
    list.forEach(function (c) { var w = c.people + c.units.length; c.x /= w; c.y /= w; });
    for (var e = 0; e < g.m; e++) {
      var p = node[g.a[e]], q = node[g.b[e]];
      if (p === q) continue;
      var road = list[p].near.get(q);
      if (!road) {
        road = { far: Math.hypot(list[p].x - list[q].x, list[p].y - list[q].y) + 1, tie: 0 };
        list[p].near.set(q, road); list[q].near.set(p, road);
      }
      road.tie = Math.max(road.tie, (g.sci ? g.sci[e] : 0) + (g.flow && g.tieSource === 'sci' ? g.flow[e] : 0));
    }
    return { list: list, node: node };
  }

  // Every county joins the center that is nearest by land. The seed shifts the distances a little.
  function around(map, starts, rng, jitter) {
    var n = map.list.length, best = new Float64Array(n).fill(Infinity), lab = new Int32Array(n).fill(-1), done = new Uint8Array(n), heap = new Heap();
    var pull = starts.map(function () { return 1 + jitter * (rng() - 0.5); });
    starts.forEach(function (u, i) { var c = map.node[u]; best[c] = 0; lab[c] = i; heap.push(0, c); });
    while (heap.k.length) {
      var c = heap.pop();
      if (done[c]) continue;
      done[c] = 1;
      map.list[c].near.forEach(function (road, d) {
        var far = best[c] + road.far * pull[lab[c]];
        if (far < best[d]) { best[d] = far; lab[d] = lab[c]; heap.push(far, d); }
      });
    }
    return lab;
  }

  /* Communities: the smallest group joins the neighbour it is tied to most, until `many` are left. */
  function communities(map, many, rng, jitter) {
    var group = map.list.map(function (c, i) { return { id: i, people: c.people, near: new Map() }; }), into = Int32Array.from(group, function (_, i) { return i; });
    map.list.forEach(function (c, i) { c.near.forEach(function (road, j) { if (i < j) { var t = (road.tie + 1e-6) * (1 + jitter * (rng() - 0.5)); group[i].near.set(j, t); group[j].near.set(i, t); } }); });
    var heap = new Heap(), left = group.length;
    group.forEach(function (c) { heap.push(c.people, c.id); });
    while (left > many && heap.k.length) {
      var c = group[heap.pop()], best = -1, most = -1;
      if (!c || c.gone) continue;
      if (c.stale) { c.stale = false; heap.push(c.people, c.id); continue; }
      c.near.forEach(function (t, j) { if (t > most) { most = t; best = j; } });
      if (best < 0) continue;
      var d = group[best];
      c.gone = true; into[c.id] = best; left--;
      d.people += c.people; d.stale = true;
      // The ties of the joined group: the stronger of the two, and a little more where both have one.
      c.near.forEach(function (t, j) {
        group[j].near.delete(c.id);
        if (j === best) return;
        var both = Math.max(t, d.near.get(j) || 0) + 0.25 * Math.min(t, d.near.get(j) || 0);
        d.near.set(j, both); group[j].near.set(best, both);
      });
    }
    var number = new Map();
    return Int32Array.from(into, function (_, i) {
      while (into[i] !== i) i = into[i];
      if (!number.has(i)) number.set(i, number.size);
      return number.get(i);
    });
  }

  // Loose parts of a state join the neighbour they touch most, so that every state hangs together.
  function tidy(g, labels, k) {
    for (var round = 0; round < 6; round++) {
      var seen = new Int32Array(g.n).fill(-1), parts = [], u, main = new Array(k).fill(-1), moved = 0;
      for (u = 0; u < g.n; u++) if (seen[u] < 0) {
        var part = { l: labels[u], units: [u], people: 0 }; seen[u] = parts.length;
        for (var i = 0; i < part.units.length; i++) {
          var v = part.units[i]; part.people += g.pop[v] + 1;
          for (var e = g.xadj[v]; e < g.xadj[v + 1]; e++) if (seen[g.adj[e]] < 0 && labels[g.adj[e]] === part.l) { seen[g.adj[e]] = parts.length; part.units.push(g.adj[e]); }
        }
        if (main[part.l] < 0 || parts[main[part.l]].people < part.people) main[part.l] = parts.length;
        parts.push(part);
      }
      parts.forEach(function (part, p) {
        if (main[part.l] === p) return;
        var touch = new Map(), best = -1;
        part.units.forEach(function (v) { for (var e = g.xadj[v]; e < g.xadj[v + 1]; e++) { var l = labels[g.adj[e]]; if (l !== part.l) touch.set(l, (touch.get(l) || 0) + 1); } });
        touch.forEach(function (t, l) { if (best < 0 || t > touch.get(best)) best = l; });
        if (best >= 0) { part.units.forEach(function (v) { labels[v] = best; }); moved++; }
      });
      if (!moved) break;
    }
    return labels;
  }

  /* New states for the whole country. opt = {way: 'even' | 'city' | 'capital' | 'ties' | 'mine', n, seed}. Yields {labels, progress},
   * at last also `states`: [code, name, House seats of 435, its city] for each, the form of data.states.
   * 'mine' makes them with the rules in opt.w, opt.size and opt.algo, or takes opt.labels, a map already drawn with them. */
  function* makeStates(g, opt) {
    var way = WAYS.indexOf(opt.way) >= 0 ? opt.way : 'even', many = Math.max(2, Math.min(100, Math.round(+opt.n || 50))), seed = Math.max(0, Math.round(+opt.seed || 0));
    var rng = makeRng(seed + 17), jitter = seed ? 0.5 : 0, labels = null, title = null, u;
    if (way === 'mine' && opt.labels) {
      labels = Int16Array.from(opt.labels); many = labels.reduce(function (t, l) { return Math.max(t, l); }, 0) + 1;
    } else if (way === 'mine') {
      for (var r of solve(g, { k: many, algorithm: opt.algo || 'anneal', weights: opt.w || {}, size: opt.size || 0, tolerance: 0.02, seed: seed })) { labels = r.labels; yield { labels: labels, progress: r.progress * 0.98 }; }
    } else if (way === 'even') {
      for (var s of solve(g, { k: many, algorithm: 'anneal', weights: { county: 1, compact: 0.5 }, tolerance: 0.02, seed: seed })) { labels = s.labels; yield { labels: labels, progress: s.progress * 0.98 }; }
    } else {
      var map = countyMap(g), lab;
      if (way === 'ties') lab = communities(map, many, rng, jitter);
      else { title = centers(g, way, many); many = title.length; lab = around(map, title.map(function (c) { return c.unit; }), rng, jitter); }
      labels = new Int16Array(g.n);
      for (u = 0; u < g.n; u++) labels[u] = lab[map.node[u]];
      tidy(g, labels, many);
    }
    // Its city: its center, or else its biggest city.
    var top = title ? title.map(function (c) { return c.name; }) : new Array(many).fill(null);
    cities(Object.assign({}, g, { state: labels })).forEach(function (c) { if (!top[c.state]) top[c.state] = c.name; });
    var pops = new Array(many).fill(0), units = new Array(many).fill(0);
    for (u = 0; u < g.n; u++) { pops[labels[u]] += g.pop[u]; units[labels[u]]++; }
    var seats = apportion(pops, units, Math.max(many, 435)), names = nameStates(g, labels, many);
    yield { labels: labels, progress: 1, states: names.map(function (name, i) { return [String(i + 1), name[0], seats[i], top[i] || '', name[1]]; }) };
  }

  // First and last part of each of today's names, for a state that lies in two of them: Kansas and Missouri make Kansouri.
  var PARTS = { AL: 'Ala bama', AK: 'Alas aska', AZ: 'Ari zona', AR: 'Arka kansas', CA: 'Cali fornia', CO: 'Colo rado', CT: 'Connec ticut', DE: 'Dela ware', FL: 'Flo rida',
    GA: 'Geor gia', HI: 'Hawa waii', ID: 'Ida daho', IL: 'Illi nois', IN: 'Indi diana', IA: 'Io iowa', KS: 'Kan sas', KY: 'Ken tucky', LA: 'Loui siana', ME: 'Mai maine', MD: 'Mary land',
    MA: 'Massa chusetts', MI: 'Michi gan', MN: 'Minne sota', MS: 'Missi sippi', MO: 'Misso souri', MT: 'Mon tana', NE: 'Nebra braska', NV: 'Neva vada', NH: 'Hamp shire', NJ: 'Jer jersey',
    NM: 'Mexi mexico', NY: 'York york', NC: 'Caro lina', ND: 'Dako kota', OH: 'Ohi ohio', OK: 'Okla homa', OR: 'Ore gon', PA: 'Penn sylvania', RI: 'Rho rhode', SC: 'Caro lina', SD: 'Dako kota',
    TN: 'Tenne nessee', TX: 'Tex texas', UT: 'Uta utah', VT: 'Ver mont', VA: 'Virgi ginia', WA: 'Washi washington', WV: 'Virgi ginia', WI: 'Wiscon consin', WY: 'Wyo ming' };
  // Names in use for two states together.
  var KNOWN = { 'MT WY': 'Absaroka', 'NV UT': 'Deseret', 'NC TN': 'Franklin', 'CA OR': 'Jefferson', 'NC SC': 'Carolina', 'ND SD': 'Dakota', 'VA WV': 'Greater Virginia', 'OR WA': 'Cascadia', 
    'AR TX': 'Texarkana', 'IN KY': 'Kentuckiana', 'IN MI': 'Michiana', 'IL IN': 'Illiana', 'DE MD': 'Delmarva', 'MD VA': 'Chesapeake', 'NJ NY': 'Hudson',
    'IA NE': 'Siouxland', 'IA SD': 'Siouxland', 'NE SD': 'Siouxland', 'AK HI': 'Pacifica' };
  /* Names for new states that are not made from today's names: kind, county (FIPS) at the heart of it, name, what it stands for.
   * A new state can take one when that county lies near its middle. Sources: docs/PLAYGROUND.md. */
  var HEARTS = [
    // States once proposed, old colonies and provinces, and the names in Jefferson's plan of 1784
    ['P', '06093', 'Jefferson', 'proposed in 1941 by counties of Oregon and California'],
    ['P', '47059', 'Franklin', 'a state that tried to join in 1784'],
    ['P', '56033', 'Absaroka', 'proposed in 1939 in Wyoming, Montana and South Dakota'],
    ['P', '26103', 'Superior', 'proposed since 1858 around the Upper Peninsula'],
    ['P', '53063', 'Lincoln', 'proposed for eastern Washington and northern Idaho'],
    ['P', '16069', 'Columbia', 'proposed in the 1860s around Lewiston, Idaho'],
    ['P', '54061', 'Westsylvania', 'proposed in the American Revolution'],
    ['P', '21151', 'Transylvania', 'a colony founded in Kentucky in 1775'],
    ['P', '54039', 'Vandalia', 'a colony proposed in the 1770s'],
    ['P', '40101', 'Sequoyah', 'proposed in 1905 by the Five Tribes'],
    ['P', '49035', 'Deseret', 'proposed in 1849 by the settlers of Utah'],
    ['P', '17109', 'Forgottonia', 'declared in the early 1970s, half in jest, in western Illinois'],
    ['P', '04019', 'Baja Arizona', 'proposed in 2011 around Tucson'],
    ['P', '08123', 'North Colorado', 'proposed in 2013 around Weld County'],
    ['P', '20057', 'West Kansas', 'proposed in 1992'],
    ['P', '24045', 'Delmarva', 'proposed in 1998 for the Eastern Shore'],
    ['P', '32007', 'New Nevada', 'proposed in 2020 for rural Nevada'],
    ['P', '47115', 'Nickajack', 'a neutral state proposed in 1861'],
    ['P', '40009', 'Texlahoma', 'proposed in 1935 in Texas and Oklahoma'],
    ['P', '22125', 'West Florida', 'a republic of 1810'],
    ['P', '01133', 'Winston', 'a "free state" of 1861 in Alabama'],
    ['P', '18165', 'Illiana', 'a name in use for the border of Illinois and Indiana'],
    ['P', '27137', 'Sylvania', 'one of the names in Thomas Jefferson\'s plan of 1784'],
    ['P', '55141', 'Michigania', 'one of the names in Thomas Jefferson\'s plan of 1784'],
    ['P', '26073', 'Cherronesus', 'one of the names in Thomas Jefferson\'s plan of 1784'],
    ['P', '17141', 'Assenisipia', 'one of the names in Thomas Jefferson\'s plan of 1784'],
    ['P', '18113', 'Metropotamia', 'one of the names in Thomas Jefferson\'s plan of 1784'],
    ['P', '17115', 'Illinoia', 'one of the names in Thomas Jefferson\'s plan of 1784'],
    ['P', '39037', 'Saratoga', 'one of the names in Thomas Jefferson\'s plan of 1784'],
    ['P', '17191', 'Polypotamia', 'one of the names in Thomas Jefferson\'s plan of 1784'],
    ['P', '06097', 'Bear Flag', 'Sonoma\'s 1846 republic, named for its flag'],
    ['P', '06097', 'Fort Ross', 'Russian colony on Sonoma coast, 1812-1841'],
    ['P', '06067', 'Nueva Helvetia', 'Sutter\'s colony at Sacramento, 1839-1849'],
    ['P', '06053', 'Alta California', 'Spanish and Mexican coastal province'],
    ['P', '06041', 'New Albion', 'Drake\'s name for the California coast, 1579'],
    ['P', '40025', 'Cimarron', 'proposed territory in the Oklahoma Panhandle'],
    ['P', '48347', 'Tejas', 'Spanish name for the East Texas country'],
    ['P', '48061', 'Nuevo Santander', 'Spanish province on the lower Rio Grande'],
    ['P', '35006', 'Cibola', 'Spanish legend of seven golden cities'],
    ['P', '35001', 'Tiguex', 'Spanish-era province of Rio Grande pueblos'],
    ['P', '35053', 'Jornada', 'Jornada del Muerto, Spanish desert road'],
    ['P', '04023', 'Pimeria', 'Pimeria Alta, Spanish mission country'],
    ['P', '48057', 'Espiritu Santo', 'Spanish name for Matagorda Bay'],
    ['P', '20159', 'Quivira', 'Quivira, the Spanish name for the central Kansas plains'],
    ['P', '18157', 'Ouiatenon', 'French and Wea trading post on the Wabash'],
    ['P', '39155', 'Western Reserve', 'Connecticut claim in northeast Ohio, 1786 onward'],
    ['P', '13179', 'Azilia', 'proposed 1717 between the Savannah and Altamaha rivers'],
    ['P', '28067', 'Jones', 'the Free State of Jones, a county that broke away in the 1860s'],
    ['P', '12089', 'Amelia', 'the republic declared on Amelia Island in 1812'],
    ['P', '28163', 'Yazoo', 'the Yazoo lands, sold off in 1795'],
    ['P', '47019', 'Watauga', 'Watauga Association settlers, 1772 to 1776'],
    ['P', '13127', 'Frederica', 'Oglethorpe\'s fort on St. Simons Island, 1736'],
    ['P', '45013', 'Santa Elena', 'Spanish colony at Port Royal, 1566 to 1587'],
    ['P', '37139', 'Albemarle', 'early English county around Albemarle Sound, 1664'],
    ['P', '37019', 'Clarendon', 'English settlement on the Cape Fear River, 1665 to 1667'],
    ['P', '12031', 'Caroline', 'French Huguenot fort on the St. Johns River, 1564'],
    ['P', '22099', 'Attakapas', 'colonial district around St. Martinville'],
    ['P', '36061', 'New Netherland', 'Dutch colony around Manhattan, 1624 to 1664'],
    ['P', '10003', 'New Sweden', 'Swedish colony on the Delaware, 1638 to 1655'],
    ['P', '34023', 'East Jersey', 'Eastern half of New Jersey, 1674 to 1702'],
    ['P', '34005', 'West Jersey', 'Quaker colony, western New Jersey, 1674 to 1702'],
    ['P', '25023', 'Plymouth', 'Pilgrim colony, 1620 to 1691'],
    ['P', '23031', 'Lygonia', 'Lygonia, an English province in Maine, 1630 to 1658'],
    ['P', '33007', 'Indian Stream', 'Republic of Indian Stream, 1832 to 1835'],
    ['P', '23003', 'Madawaska', 'Republic of Madawaska, 1831 to 1842'],
    ['P', '54039', 'Kanawha', 'Proposed first name of West Virginia, 1861'],
    ['P', '23019', 'Norumbega', 'the name on 16th-century maps of coastal Maine'],
    ['P', '23009', 'Acadia', 'the French colony that claimed Maine'],
    ['P', '23023', 'Sagadahoc', 'the 1607 Popham colony on the Kennebec'],
    ['P', '23015', 'Pemaquid', 'colonial settlement at Pemaquid Point, Maine'],
    // Regions, mountains, rivers
    ['R', '05101', 'Ozark', 'the Ozark hills'],
    ['R', '54109', 'Appalachia', 'the mountain region'],
    ['R', '28011', 'Delta', 'the Mississippi Delta'],
    ['R', '22055', 'Acadiana', 'the French-speaking south of Louisiana'],
    ['R', '37081', 'Piedmont', 'the hills between the mountains and the coast'],
    ['R', '53075', 'Palouse', 'the wheat hills of the Northwest'],
    ['R', '48303', 'Llano', 'the Llano Estacado, a high plain'],
    ['R', '31031', 'Sandhills', 'the dunes of Nebraska'],
    ['R', '46103', 'Black Hills', 'the mountains of South Dakota'],
    ['R', '32033', 'Great Basin', 'the land with no river to the sea'],
    ['R', '06027', 'Mojave', 'the desert'],
    ['R', '06109', 'Sierra', 'the Sierra Nevada'],
    ['R', '06089', 'Shasta', 'the volcano'],
    ['R', '41039', 'Willamette', 'the river valley'],
    ['R', '36031', 'Adirondack', 'the mountains'],
    ['R', '42083', 'Allegheny', 'the mountains and the river'],
    ['R', '37021', 'Blue Ridge', 'the mountains'],
    ['R', '47035', 'Cumberland', 'the river and the plateau'],
    ['R', '12043', 'Everglade', 'the wetland in southern Florida'],
    ['R', '55123', 'Driftless', 'the hills that the glaciers missed'],
    ['R', '38017', 'Red River', 'the river valley'],
    ['R', '30111', 'Yellowstone', 'the river and the park'],
    ['R', '30081', 'Bitterroot', 'the mountains'],
    ['R', '08067', 'San Juan', 'the mountains and the river'],
    ['R', '50007', 'Champlain', 'the lake'],
    ['R', '01069', 'Wiregrass', 'the region where Alabama, Georgia and Florida meet'],
    ['R', '48465', 'Pecos', 'the river'],
    ['R', '48479', 'Rio Grande', 'the river'],
    ['R', '37129', 'Cape Fear', 'the cape and the river'],
    ['R', '45051', 'Low Country', 'the coast of South Carolina'],
    ['R', '21177', 'Pennyrile', 'the region in western Kentucky'],
    ['R', '31079', 'Platte', 'the river'],
    ['R', '06077', 'San Joaquin', 'San Joaquin, valley and river of Central California'],
    ['R', '06025', 'Salton', 'Salton, sea and basin of the low desert'],
    ['R', '06027', 'Panamint', 'Panamint, mountain range east of Death Valley'],
    ['R', '06053', 'Big Sur', 'Big Sur, rugged coast of Monterey County'],
    ['R', '06017', 'Tahoe', 'Tahoe, Sierra lake on the state line'],
    ['R', '06023', 'Redwood', 'the coast redwood forests'],
    ['R', '06009', 'Mother Lode', 'Mother Lode, gold belt of the Sierra foothills'],
    ['R', '06043', 'Yosemite', 'Yosemite, valley and park in the Sierra'],
    ['R', '32027', 'Black Rock', 'Black Rock, playa desert of northwest Nevada'],
    ['R', '32023', 'Amargosa', 'Amargosa, desert valley on the California line'],
    ['R', '32001', 'Lahontan', 'Lahontan, old lake basin of western Nevada'],
    ['R', '32007', 'Ruby Mountains', 'Ruby Mountains, range of northeastern Nevada'],
    ['R', '32033', 'Steptoe', 'Steptoe, valley of eastern Nevada'],
    ['R', '41045', 'Owyhee', 'Owyhee, high desert of southeastern Oregon'],
    ['R', '41025', 'Steens', 'Steens, mountain and high desert of Harney County'],
    ['R', '41017', 'Deschutes', 'Deschutes, river and county of central Oregon'],
    ['R', '41061', 'Blue Mountains', 'Blue Mountains, range of northeastern Oregon'],
    ['R', '53009', 'Olympic', 'Olympic, peninsula and mountains of western Washington'],
    ['R', '53033', 'Puget', 'Puget, sound and lowlands around Seattle'],
    ['R', '02068', 'Denali', 'Denali, highest mountain in North America'],
    ['R', '02164', 'Katmai', 'Katmai, volcanic region of the Alaska Peninsula'],
    ['R', '02016', 'Aleutian', 'Aleutian, island chain of western Alaska'],
    ['R', '02105', 'Glacier Bay', 'Glacier Bay, fjord bay of Southeast Alaska'],
    ['R', '02290', 'Yukon', 'Yukon, river and interior basin'],
    ['R', '02050', 'Kuskokwim', 'Kuskokwim, river and delta of western Alaska'],
    ['R', '15001', 'Mauna Kea', 'Mauna Kea, volcano on the Big Island'],
    ['R', '15009', 'Haleakala', 'Haleakala, volcano on Maui'],
    ['R', '15007', 'Niihau', 'Niihau, island west of Kauai'],
    ['R', '15003', 'Oahu', 'Oahu, island of Honolulu'],
    ['R', '48355', 'Nueces', 'Nueces, river and valley of south Texas'],
    ['R', '48041', 'Brazos', 'Brazos, river of central Texas'],
    ['R', '48043', 'Big Bend', 'Big Bend, bend of the Rio Grande in West Texas'],
    ['R', '48135', 'Permian', 'the Permian Basin oil country'],
    ['R', '48097', 'Cross Timbers', 'Cross Timbers, oak belt between prairie and plains'],
    ['R', '40099', 'Arbuckle', 'the Arbuckle Mountains of south-central Oklahoma'],
    ['R', '40079', 'Ouachita', 'the Ouachita Mountains of eastern Oklahoma'],
    ['R', '04013', 'Sonoran', 'Sonoran, desert of southern Arizona'],
    ['R', '04017', 'Painted Desert', 'Painted Desert, colored badlands of northeast Arizona'],
    ['R', '04007', 'Gila', 'Gila, river and mountains of southern Arizona'],
    ['R', '04005', 'Kaibab', 'Kaibab, plateau north of the Grand Canyon'],
    ['R', '04025', 'Verde', 'Verde, river valley of central Arizona'],
    ['R', '49019', 'Canyonlands', 'Canyonlands, canyon country of southeast Utah'],
    ['R', '49045', 'Bonneville', 'the Bonneville Salt Flats and ancient lake'],
    ['R', '49051', 'Wasatch', 'Wasatch, mountain range above Salt Lake Valley'],
    ['R', '49013', 'Uinta', 'Uinta, mountains of northeast Utah'],
    ['R', '56039', 'Tetons', 'Tetons, mountain range of northwest Wyoming'],
    ['R', '56013', 'Wind River', 'Wind River, mountain range of central Wyoming'],
    ['R', '56019', 'Bighorn', 'Bighorn, mountains of north-central Wyoming'],
    ['R', '08055', 'Sangre de Cristo', 'Sangre de Cristo, mountain range of southern Colorado'],
    ['R', '08015', 'Sawatch', 'Sawatch, mountain range of central Colorado'],
    ['R', '08041', 'Pikes Peak', 'Pikes Peak, mountain above Colorado Springs'],
    ['R', '08045', 'Roan', 'Roan, plateau of western Colorado'],
    ['R', '08003', 'San Luis Valley', 'San Luis Valley, valley of south-central Colorado'],
    ['R', '16083', 'Snake Plain', 'the Snake River plain across southern Idaho'],
    ['R', '16037', 'Sawtooth', 'Sawtooth, jagged mountain range of central Idaho'],
    ['R', '30041', 'Hi-Line', 'Hi-Line, plains along the northern Montana rail line'],
    ['R', '30067', 'Beartooth', 'Beartooth, mountains of south-central Montana'],
    ['R', '30031', 'Big Sky', 'Big Sky, Gallatin Valley of southwest Montana'],
    ['R', '30045', 'Judith', 'the Judith Basin and river of central Montana'],
    ['R', '35013', 'Mesilla Valley', 'Mesilla Valley, valley of southern New Mexico'],
    ['R', '35001', 'Sandia', 'Sandia, mountains east of the Rio Grande valley'],
    ['R', '46037', 'Coteau', 'the Coteau des Prairies, a glacial upland in eastern South Dakota'],
    ['R', '46071', 'Badlands', 'Badlands, eroded buttes and grassland of southwest South Dakota'],
    ['R', '20017', 'Flint Hills', 'Flint Hills, tallgrass prairie ridges of eastern Kansas'],
    ['R', '20053', 'Smoky Hills', 'Smoky Hills, rolling grassland of central Kansas'],
    ['R', '27137', 'Mesabi', 'Mesabi, iron range of northeast Minnesota'],
    ['R', '27031', 'Boundary Waters', 'Boundary Waters, lake country on the Canada border'],
    ['R', '27075', 'Arrowhead', 'Arrowhead, northeast tip of Minnesota'],
    ['R', '27095', 'Mille Lacs', 'Mille Lacs, large lake of central Minnesota'],
    ['R', '27061', 'Itasca', 'Itasca, source lake of the Mississippi River'],
    ['R', '55063', 'Coulee', 'Coulee, valley country of western Wisconsin'],
    ['R', '55125', 'Northwoods', 'Northwoods, forest and lake country of northern Wisconsin'],
    ['R', '26083', 'Keweenaw', 'Keweenaw, peninsula reaching into Lake Superior'],
    ['R', '26069', 'Au Sable', 'Au Sable, river of northern Michigan'],
    ['R', '39173', 'Black Swamp', 'Black Swamp, wet flatlands of northwest Ohio'],
    ['R', '39119', 'Muskingum', 'Muskingum, river valley of southeast Ohio'],
    ['R', '39145', 'Scioto', 'Scioto, river of southern Ohio'],
    ['R', '39073', 'Hocking', 'Hocking, river of southeast Ohio'],
    ['R', '39157', 'Tuscarawas', 'Tuscarawas, river of northeast Ohio'],
    ['R', '19193', 'Loess Hills', 'Loess Hills, windblown bluffs of western Iowa'],
    ['R', '31107', 'Niobrara', 'Niobrara, river of northern Nebraska'],
    ['R', '31115', 'Loup', 'Loup, river of central Nebraska'],
    ['R', '38079', 'Turtle Mountains', 'Turtle Mountains, hills of north-central North Dakota'],
    ['R', '38003', 'Sheyenne', 'Sheyenne, river of east-central North Dakota'],
    ['R', '27011', 'Big Stone', 'Big Stone, large lake on the South Dakota border'],
    ['R', '31123', 'Chimney Rock', 'Chimney Rock, landmark on the Oregon Trail in Nebraska'],
    ['R', '29113', 'Cuivre', 'Cuivre, river of east-central Missouri'],
    ['R', '29073', 'Gasconade', 'Gasconade, river of central Missouri'],
    ['R', '17167', 'Sangamon', 'Sangamon, river of central Illinois'],
    ['R', '19097', 'Maquoketa', 'Maquoketa, river of eastern Iowa'],
    ['R', '38101', 'Souris', 'Souris, river of north-central North Dakota'],
    ['R', '46093', 'Bear Butte', 'Bear Butte, sacred mountain near the Black Hills'],
    ['R', '31157', 'Wildcat Hills', 'Wildcat Hills, hills of the western Nebraska panhandle'],
    ['R', '13049', 'Okefenokee', 'Okefenokee, swamp in Charlton County'],
    ['R', '13021', 'Ocmulgee', 'Ocmulgee, river and its old mounds'],
    ['R', '13051', 'Ossabaw', 'Ossabaw, sea island and its sound'],
    ['R', '47153', 'Sequatchie', 'Sequatchie, river valley'],
    ['R', '47171', 'Unaka', 'Unaka, mountains on the Tennessee border'],
    ['R', '47139', 'Hiwassee', 'Hiwassee, river'],
    ['R', '21067', 'Bluegrass', 'Bluegrass, limestone farmland region'],
    ['R', '01121', 'Cheaha', 'Cheaha, highest mountain in Alabama'],
    ['R', '01037', 'Coosa', 'Coosa, river'],
    ['R', '01119', 'Tombigbee', 'Tombigbee, river'],
    ['R', '12021', 'Big Cypress', 'Big Cypress, swamp'],
    ['R', '12121', 'Suwannee', 'Suwannee, river'],
    ['R', '12131', 'Choctawhatchee', 'Choctawhatchee, river and bay'],
    ['R', '12083', 'Ocklawaha', 'Ocklawaha, river'],
    ['R', '12071', 'Caloosahatchee', 'Caloosahatchee, river'],
    ['R', '37123', 'Uwharrie', 'Uwharrie, mountains'],
    ['R', '37049', 'Neuse', 'Neuse, river'],
    ['R', '45043', 'Winyah', 'Winyah, bay and rivers'],
    ['R', '45029', 'Edisto', 'Edisto, river and island'],
    ['R', '45031', 'Pee Dee', 'Pee Dee, river'],
    ['R', '45079', 'Congaree', 'Congaree, river and swamp'],
    ['R', '45077', 'Keowee', 'Keowee, river'],
    ['R', '28161', 'Yalobusha', 'Yalobusha, river'],
    ['R', '28153', 'Chickasawhay', 'Chickasawhay, river'],
    ['R', '28133', 'Sunflower', 'Sunflower, river and delta'],
    ['R', '22019', 'Calcasieu', 'Calcasieu, river and parish'],
    ['R', '22085', 'Sabine', 'Sabine, river'],
    ['R', '36103', 'Long Island', 'Long Island, island east of New York City'],
    ['R', '36039', 'Catskill', 'the Catskill Mountains of New York'],
    ['R', '33005', 'Monadnock', 'Monadnock, peak and hills of southern New Hampshire'],
    ['R', '23021', 'Katahdin', 'the Maine\'s highest peak, Mount Katahdin'],
    ['R', '23005', 'Sebago', 'the Sebago Lake in southern Maine'],
    ['R', '42089', 'Poconos', 'Poconos, Pocono Mountains of Pennsylvania'],
    ['R', '51171', 'Shenandoah', 'Shenandoah, valley and river of Virginia'],
    ['R', '54025', 'Greenbrier', 'Greenbrier, river and valley of southeast West Virginia'],
    ['R', '42043', 'Susquehanna', 'Susquehanna, river and its valley'],
    ['R', '42003', 'Monongahela', 'Monongahela, river of southwest Pennsylvania'],
    ['R', '36013', 'Chautauqua', 'Chautauqua, lake and county of western New York'],
    ['R', '36063', 'Niagara', 'Niagara, falls and the Canada border'],
    // Native nations, near a county of their land
    ['N', '37173', 'Cherokee', 'the Cherokee people'],
    ['N', '28081', 'Chickasaw', 'the Chickasaw people'],
    ['N', '28099', 'Choctaw', 'the Choctaw people'],
    ['N', '40113', 'Osage', 'the Osage people'],
    ['N', '48381', 'Comancheria', 'the land of the Comanche people'],
    ['N', '04007', 'Apacheria', 'the land of the Apache peoples'],
    ['N', '04001', 'Navajo', 'the Navajo people'],
    ['N', '49003', 'Shoshone', 'the Shoshone people'],
    ['N', '46041', 'Lakota', 'the Lakota people'],
    ['N', '30017', 'Cheyenne', 'the Cheyenne people'],
    ['N', '08073', 'Arapaho', 'the Arapaho people'],
    ['N', '31141', 'Pawnee', 'the Pawnee people'],
    ['N', '27007', 'Ojibwe', 'the Ojibwe people'],
    ['N', '55083', 'Menominee', 'the Menominee people'],
    ['N', '18099', 'Potawatomi', 'the Potawatomi people'],
    ['N', '39145', 'Shawnee', 'the Shawnee people'],
    ['N', '36069', 'Seneca', 'the Seneca people'],
    ['N', '36057', 'Mohawk', 'the Mohawk people'],
    ['N', '42089', 'Lenape', 'the Lenape people'],
    ['N', '51101', 'Powhatan', 'the Powhatan people'],
    ['N', '45091', 'Catawba', 'the Catawba people'],
    ['N', '01101', 'Muscogee', 'the Muscogee (Creek) people'],
    ['N', '12055', 'Seminole', 'the Seminole people'],
    ['N', '28001', 'Natchez', 'the Natchez people'],
    ['N', '22017', 'Caddo', 'the Caddo people'],
    ['N', '41063', 'Nez Perce', 'the Nez Perce people'],
    ['N', '53077', 'Yakama', 'the Yakama people'],
    ['N', '41007', 'Chinook', 'the Chinook people'],
    ['N', '30047', 'Salish', 'the Salish peoples'],
    ['N', '06107', 'Yokuts', 'the Yokuts people'],
    ['N', '06083', 'Chumash', 'the Chumash people'],
    ['N', '06045', 'Pomo', 'the Pomo people'],
    ['N', '41035', 'Klamath', 'the Klamath people'],
    ['N', '32001', 'Paiute', 'the Paiute people'],
    ['N', '35001', 'Pueblo', 'the Pueblo peoples'],
    ['N', '30035', 'Blackfeet', 'the Blackfeet people'],
    ['N', '33007', 'Abenaki', 'the Abenaki people'],
    ['N', '23019', 'Penobscot', 'the Penobscot people'],
    ['N', '25005', 'Wampanoag', 'the Wampanoag people'],
    ['N', '44009', 'Narragansett', 'the Narragansett people'],
    ['N', '09011', 'Pequot', 'the Pequot people'],
    ['N', '42071', 'Susquehannock', 'the Susquehannock people'],
    ['N', '55081', 'Ho-Chunk', 'the Ho-Chunk people'],
    ['N', '19171', 'Meskwaki', 'the Meskwaki people'],
    ['N', '40031', 'Kiowa', 'the Kiowa people'],
    ['N', '26147', 'Huron', 'the lake and the Huron people'],
    ['N', '38061', 'Mandan', 'the Mandan people'],
    ['N', '29107', 'Missouria', 'the Missouria people'],
    ['N', '20155', 'Kansa', 'the Kaw, or Kansa, people'],
    ['N', '06049', 'Modoc', 'the Modoc people'],
    ['N', '06015', 'Tolowa', 'the Tolowa people'],
    ['N', '06023', 'Yurok', 'the Yurok people'],
    ['N', '06093', 'Karuk', 'the Karuk people'],
    ['N', '06005', 'Miwok', 'the Miwok people'],
    ['N', '06001', 'Ohlone', 'the Ohlone people'],
    ['N', '06037', 'Tongva', 'the Tongva people'],
    ['N', '06073', 'Kumeyaay', 'the Kumeyaay people'],
    ['N', '06065', 'Cahuilla', 'the Cahuilla people'],
    ['N', '06071', 'Serrano', 'the Serrano people'],
    ['N', '06007', 'Maidu', 'the Maidu people'],
    ['N', '06105', 'Wintu', 'the Wintu people'],
    ['N', '32031', 'Washoe', 'the Washoe people'],
    ['N', '41003', 'Kalapuya', 'the Kalapuya people'],
    ['N', '41059', 'Cayuse', 'the Cayuse people'],
    ['N', '41019', 'Umpqua', 'the Umpqua people'],
    ['N', '53067', 'Nisqually', 'the Nisqually people'],
    ['N', '53073', 'Lummi', 'the Lummi people'],
    ['N', '53051', 'Kalispel', 'the Kalispel people'],
    ['N', '53009', 'Makah', 'the Makah people'],
    ['N', '53027', 'Quinault', 'the Quinault people'],
    ['N', '02198', 'Haida', 'the Haida people'],
    ['N', '02110', 'Tlingit', 'the Tlingit people'],
    ['N', '02185', 'Inupiat', 'the Inupiat people'],
    ['N', '02050', 'Yupik', 'the Yupik people'],
    ['N', '02122', 'Dena\'ina', 'the Dena\'ina people'],
    ['N', '02290', 'Gwich\'in', 'the Gwich\'in people'],
    ['N', '08083', 'Ute', 'the Ute people'],
    ['N', '04017', 'Hopi', 'the Hopi people'],
    ['N', '35031', 'Zuni', 'the Zuni people'],
    ['N', '35006', 'Acoma', 'the Acoma people'],
    ['N', '35035', 'Mescalero', 'the Mescalero people'],
    ['N', '35039', 'Jicarilla', 'the Jicarilla people'],
    ['N', '04015', 'Hualapai', 'the Hualapai people'],
    ['N', '04025', 'Yavapai', 'the Yavapai people'],
    ['N', '04005', 'Havasupai', 'the Havasupai people'],
    ['N', '04003', 'Chiricahua', 'the Chiricahua people'],
    ['N', '04019', 'Tohono', 'the Tohono people'],
    ['N', '49045', 'Goshute', 'the Goshute people'],
    ['N', '30003', 'Crow', 'the Crow people'],
    ['N', '30005', 'Nakoda', 'the Nakoda people'],
    ['N', '48057', 'Karankawa', 'the Karankawa people'],
    ['N', '48141', 'Tigua', 'the Tigua people'],
    ['N', '40125', 'Kickapoo', 'the Kickapoo people'],
    ['N', '38025', 'Arikara', 'the Arikara people'],
    ['N', '38055', 'Hidatsa', 'the Hidatsa people'],
    ['N', '46102', 'Oglala', 'the Oglala people'],
    ['N', '31131', 'Otoe', 'the Otoe people'],
    ['N', '31107', 'Ponca', 'the Ponca people'],
    ['N', '55111', 'Sauk', 'the Sauk people'],
    ['N', '17157', 'Kaskaskia', 'the Kaskaskia people'],
    ['N', '39175', 'Wyandot', 'the Wyandot people'],
    ['N', '05001', 'Quapaw', 'the Quapaw people'],
    ['N', '22101', 'Chitimacha', 'the Chitimacha people'],
    ['N', '12086', 'Miccosukee', 'the Miccosukee people'],
    ['N', '37155', 'Lumbee', 'the Lumbee people'],
    ['N', '37163', 'Coharie', 'the Coharie people'],
    ['N', '37017', 'Waccamaw', 'the Waccamaw people'],
    ['N', '25003', 'Mohican', 'the Mohican people'],
    ['N', '25027', 'Nipmuc', 'the Nipmuc people'],
    ['N', '33013', 'Pennacook', 'the Pennacook people'],
    ['N', '09011', 'Niantic', 'the Niantic people'],
    ['N', '23029', 'Passamaquoddy', 'the Passamaquoddy people'],
    ['N', '36067', 'Onondaga', 'the Onondaga people'],
    ['N', '36065', 'Oneida', 'the Oneida people'],
    ['N', '36011', 'Cayuga', 'the Cayuga people'],
    ['N', '36063', 'Tuscarora', 'the Tuscarora people'],
    ['N', '42049', 'Erie', 'the Erie people'],
    ['N', '42071', 'Conestoga', 'the Conestoga people'],
    ['N', '10005', 'Nanticoke', 'the Nanticoke people'],
    ['N', '24033', 'Piscataway', 'the Piscataway people'],
    ['N', '24009', 'Patuxent', 'the Patuxent people'],
    ['N', '51101', 'Pamunkey', 'the Pamunkey people'],
    ['N', '51009', 'Monacan', 'the Monacan people'],
    ['N', '51036', 'Chickahominy', 'the Chickahominy people'],
    ['N', '36103', 'Shinnecock', 'the Shinnecock people'],
    // Presidents and founders, near a home of each. Only one state, Washington, has a president's name today
    ['V', '25021', 'Adams', 'John and John Quincy Adams, of Massachusetts'],
    ['V', '47037', 'Jackson', 'Andrew Jackson, of Tennessee'],
    ['V', '51137', 'Madison', 'James Madison, of Virginia'],
    ['V', '36021', 'Van Buren', 'Martin Van Buren, of New York'],
    ['V', '39025', 'Grant', 'Ulysses S. Grant, born in Ohio'],
    ['V', '39085', 'Garfield', 'James A. Garfield, of Ohio'],
    ['V', '39151', 'McKinley', 'William McKinley, of Ohio'],
    ['V', '38007', 'Roosevelt', 'Theodore Roosevelt, a rancher in North Dakota'],
    ['V', '29095', 'Truman', 'Harry S. Truman, of Missouri'],
    ['V', '20041', 'Eisenhower', 'Dwight D. Eisenhower, of Kansas'],
    ['V', '19031', 'Hoover', 'Herbert Hoover, born in Iowa'],
    ['V', '50027', 'Coolidge', 'Calvin Coolidge, born in Vermont'],
    ['V', '18097', 'Harrison', 'Benjamin Harrison, of Indiana'],
    ['V', '25001', 'Kennedy', 'John F. Kennedy, of Massachusetts'],
    ['V', '06067', 'Sutter', 'John Sutter, founder of Nueva Helvetia, died 1880'],
    ['V', '41005', 'McLoughlin', 'Hudson\'s Bay chief at Oregon City, died 1857'],
    ['V', '15001', 'Kamehameha', 'Kamehameha I, founder of the Hawaiian Kingdom'],
    ['V', '17099', 'Tonti', 'Henri de Tonti, La Salle\'s partner at Starved Rock'],
    ['V', '27037', 'Sibley', 'Henry Sibley, first governor of Minnesota'],
    ['V', '39143', 'Hayes', 'Rutherford B. Hayes, president, who lived in Fremont'],
    ['V', '47119', 'Polk', 'James K. Polk, president, who lived in Columbia'],
    ['V', '51107', 'Monroe', 'James Monroe, president, who lived at Oak Hill'],
    ['V', '36029', 'Fillmore', 'Millard Fillmore, president, who lived near Buffalo'],
    ['V', '51790', 'Wilson', 'Woodrow Wilson, president, born in Staunton'],
    ['V', '10001', 'Rodney', 'Caesar Rodney, who signed the Declaration of Independence'],
    ['V', '34021', 'Witherspoon', 'John Witherspoon, who signed the Declaration of Independence'],
    ['V', '25025', 'Hancock', 'John Hancock, who signed the Declaration of Independence']
  ];
  var ENGLAND = ['CT', 'MA', 'ME', 'NH', 'RI', 'VT'];

  /* A name for each new state, from today's states under it. Mostly one of them: its name for the piece with most of its people, else
   * its big city, or "Northern ...". Two or more: a known name, else a blend. But a new state with nearly half of its people in one
   * metro takes the name of the city: Chicago, Kansas City. And one with a county of HEARTS near its middle takes that name. No name is used twice.
   * Answers [name, what it stands for] for each. */
  function nameStates(g, labels, many) {
    var old = g.states, m = old.length, i, s, u;
    var spot = function () { return { people: 0, area: 0, x: 0, y: 0, x0: Infinity, x1: -Infinity, y0: Infinity, y1: -Infinity, from: new Map() }; };
    var put = function (o, u) {
      var w = g.area[u] + 1e-9;
      o.people += g.pop[u]; o.area += g.area[u]; o.x += w * g.x[u]; o.y += w * g.y[u];
      o.x0 = Math.min(o.x0, g.x[u]); o.x1 = Math.max(o.x1, g.x[u]); o.y0 = Math.min(o.y0, g.y[u]); o.y1 = Math.max(o.y1, g.y[u]);
    };
    var was = old.map(spot), now = [];
    for (i = 0; i < many; i++) now.push(spot());
    for (u = 0; u < g.n; u++) {
      put(was[g.state[u]], u); put(now[labels[u]], u);
      now[labels[u]].from.set(g.state[u], (now[labels[u]].from.get(g.state[u]) || 0) + g.pop[u]);
    }
    var town = new Array(many).fill(null);
    cities(Object.assign({}, g, { state: labels })).forEach(function (c) { if (!town[c.state]) town[c.state] = c; });
    // The biggest metro in each new state, by its people there, and the biggest city of that part.
    var urban = new Array(many).fill(null);
    if (g.metro && g.place) {
      var parts = new Map();
      for (u = 0; u < g.n; u++) if (g.metro[u] >= 0) {
        var key = g.metro[u] * 1024 + labels[u], part = parts.get(key);
        if (!part) parts.set(key, part = { i: labels[u], people: 0, towns: new Map() });
        part.people += g.pop[u];
        if (g.place[u] >= 0) part.towns.set(g.place[u], (part.towns.get(g.place[u]) || 0) + g.pop[u]);
      }
      parts.forEach(function (part) {
        if (urban[part.i] && urban[part.i].people >= part.people || !part.towns.size) return;
        var most = Array.from(part.towns).sort(function (a, b) { return b[1] - a[1] || a[0] - b[0]; })[0];
        urban[part.i] = { name: plainName(String(g.places[most[0]])), people: part.people, city: most[1] };
      });
    }
    // The names whose county lies in each new state, the ones nearest to its middle first.
    var near = now.map(function () { return []; });
    if (g.county && g.counties) {
      var heart = new Map(HEARTS.map(function (h) { return [h[1], h]; })), at = new Map();
      for (u = 0; u < g.n; u++) {
        var h = heart.get(String(g.counties[g.county[u]][0]));
        if (h && (!at.has(h) || g.pop[u] > g.pop[at.get(h)])) at.set(h, u);
      }
      at.forEach(function (u, h) {
        var o = now[labels[u]], away = Math.hypot(g.x[u] - o.x / o.area, g.y[u] - o.y / o.area) / Math.sqrt(o.area);
        // Alaska is large and has few people: a name counts only where a fifth of the people live in the old state around it.
        if ((o.from.get(g.state[u]) || 0) < 0.2 * o.people) return;
        // A name once meant for a state may lie farther out than the others.
        if (away < (h[0] === 'P' ? 0.36 : 0.24)) near[labels[u]].push([h[0] === 'P' ? away - 0.12 : away, h]);
      });
      near.forEach(function (l) { l.sort(function (a, b) { return a[0] - b[0]; }); });
    }
    var side = function (o, s) {
      var a = was[s], dx = (o.x / o.area - a.x / a.area) / (a.x1 - a.x0 || 1), dy = (o.y / o.area - a.y / a.area) / (a.y1 - a.y0 || 1);
      if (Math.max(Math.abs(dx), Math.abs(dy)) < 0.1) return ['Central'];
      var ew = dx > 0 ? 'Eastern' : 'Western', ns = dy > 0 ? 'Northern' : 'Southern';
      return Math.abs(dx) > Math.abs(dy) ? [ew, ns] : [ns, ew];
    };
    var blend = function (a, b) {
      var known = KNOWN[[a, b].sort().join(' ')], x = PARTS[a], y = PARTS[b];
      if (!x || !y) return [];
      x = x.split(' '); y = y.split(' ');
      var one = x[0] + y[1], two = y[0] + x[1];
      return (known ? [known] : []).concat(a === b ? [] : [one, two]);
    };
    var wishes = now.map(function (o, i) {
      var top = Array.from(o.from).sort(function (a, b) { return b[1] - a[1] || a[0] - b[0]; }), s = top[0][0], code = old[s][0], name = old[s][1], list = [], c = town[i];
      var greater = c ? [c.name, 'Greater ' + c.name] : [], kept = top[0][1] / (was[s].people || 1), one = top.length < 2 || top[0][1] >= 0.8 * o.people;
      var sides = side(o, s).map(function (d) { return d + ' ' + name; });
      // A suburb does not name a state: the city itself needs a tenth of the people. Washington would read as the state.
      var m = urban[i], metro = m && m.people >= 0.45 * o.people && m.city >= 0.1 * o.people && !(one && kept >= 0.5);
      if (metro) list.push(m.name === 'Washington' ? 'Greater Washington' : m.name);
      // Two old states with a common name: Dakota, Cascadia.
      var pair = !one && top[0][1] + top[1][1] >= 0.9 * o.people && KNOWN[[code, old[top[1][0]][0]].sort().join(' ')];
      if (pair) list.push(pair);
      if (!(one && kept >= 0.5)) near[i].forEach(function (e) { list.push(e[1][2]); });
      if (one) {
        if (kept >= 0.5) list.push(name);
        if (c && c.people >= 0.2 * o.people && o.area < 0.25 * was[s].area) list = list.concat(greater);
        list = list.concat(sides, greater);
      } else {
        var big = top.filter(function (e) { return e[1] >= 0.1 * o.people; }).map(function (e) { return old[e[0]][0]; });
        if (big.length > 2 && big.every(function (e) { return ENGLAND.indexOf(e) >= 0; })) list.push('New England');
        list = list.concat(blend(code, old[top[1][0]][0]));
        if (top[2]) list = list.concat(blend(code, old[top[2][0]][0]));
        list = list.concat(greater, sides);
      }
      // All taken: a finer direction, the direction in its second state, any town in it.
      var way = side(o, s), ns = way.find(function (d) { return /^(Nor|Sou)/.test(d); }), ew = way.find(function (d) { return /^(Eas|Wes)/.test(d); });
      if (ns && ew) list.push(ns.replace('ern', '') + ew.toLowerCase() + ' ' + name);
      if (top[1]) list = list.concat(side(o, top[1][0]).map(function (d) { return d + ' ' + old[top[1][0]][1]; }));
      list = list.concat(greater, ['Central ' + name, 'Upper ' + name, 'Lower ' + name, 'New ' + name]);
      return { i: i, kept: kept, list: list.concat(['State ' + (i + 1)]) };
    });
    var names = new Array(many), used = new Set(), real = new Map(old.map(function (s) { return [s[1], true]; }));
    wishes.sort(function (a, b) { return b.kept - a.kept || a.i - b.i; }).forEach(function (w) {
      var name = w.list.find(function (x, at) { return !used.has(x) && !(at && real.has(x)); });
      var known = HEARTS.find(function (h) { return h[2] === name; });
      used.add(name); names[w.i] = [name, known ? known[3] : ''];
    });
    return names;
  }

  /* What the solver has to work with before it draws, under the same `opt` as solve().
   * width: per unit, how wide (km) a round district around it must be to hold one share; 0 outside the area.
   * price: per edge, how many times more a border costs there under the rules than without them (1 = no rule touches it).
   * whole: per unit, its metro when that fits in one piece, so that the rule can keep it whole; else -1. */
  function sizes(g, opt) {
    var o = normalize(g, opt), W = o.weights, ids = [], u, e, P = 0, A = 0, n = g.n;
    for (u = 0; u < n; u++) if (o.stateOnly < 0 || g.state[u] === o.stateOnly) { ids.push(u); P += g.pop[u]; A += g.area[u]; }
    var mass = new Float64Array(n), width = new Float32Array(n), apart = o.stateOnly < 0 && W.state >= 1 && o.k >= g.byState.filter(Boolean).length;
    ids.forEach(function (i) { mass[i] = (1 - o.size) * g.pop[i] + o.size * g.area[i] * (P / (A || 1)); });
    var share = null, whole = new Float64Array(g.byState.length);
    ids.forEach(function (i) { whole[g.state[i]] += mass[i]; });
    if (apart) { var seats = apportion(Array.from(whole), g.byState.map(function (l) { return l ? l.length : 0; }), o.k); share = seats.map(function (s, i) { return whole[i] / s; }); }
    var stamp = new Int32Array(n), queue = new Int32Array(n), step = Math.max(1, Math.round(ids.length / Math.max(400, 40 * o.k)));
    var grow = function (from, goal) {
      var head = 0, tail = 1, m = 0, land = 0;
      queue[0] = from; stamp[from] = from + 1;
      while (head < tail && m < goal) {
        var i = queue[head++], part = mass[i] > goal - m ? (goal - m) / mass[i] : 1;
        m += mass[i]; land += g.area[i] * part;
        for (var e = g.xadj[i]; e < g.xadj[i + 1]; e++) {
          var j = g.adj[e];
          if (stamp[j] === from + 1 || (o.stateOnly >= 0 || apart) && g.state[j] !== g.state[i]) continue;
          stamp[j] = from + 1; queue[tail++] = j;
        }
      }
      return 2 * Math.sqrt(land / Math.PI);
    };
    ids.forEach(function (i, at) { if (at % step === 0) width[i] = grow(i, apart ? share[g.state[i]] : P / o.k); });
    // With few districts not every unit is measured: the rest take the mean of the neighbours that have a figure.
    for (var open = step > 1 ? ids.filter(function (i) { return !width[i]; }) : []; open.length;) {
      var found = [];
      open.forEach(function (i) {
        var sum = 0, many = 0;
        for (e = g.xadj[i]; e < g.xadj[i + 1]; e++) if (width[g.adj[e]] > 0) { sum += width[g.adj[e]]; many++; }
        if (many) found.push([i, sum / many]);
      });
      if (!found.length) break;
      found.forEach(function (f) { width[f[0]] = f[1]; });
      open = open.filter(function (i) { return !width[i]; });
    }
    var all = [];
    for (u = 0; u < n; u++) all.push(u);
    var raw = extract(g, all, mass), county = o.algorithm === 'counties' ? 0.4 + 0.6 * W.county : W.county, price = new Float32Array(g.m);
    raw.place = fitting(raw.place, raw.mass, raw.mass.reduce(function (t, m) { return t + m; }, 0) / o.k);
    // Roundness counts for every border alike, and state lines that no piece may cross are borders already.
    var rules = Object.assign({}, W, { compact: 0, state: apart ? 0 : W.state });
    for (e = 0; e < g.m; e++) price[e] = apart && g.state[g.a[e]] !== g.state[g.b[e]] ? 0 : borderCost(raw, rules, county, e) / raw.base[e];
    return { width: width, price: price, whole: raw.place || new Int32Array(n).fill(-1) };
  }

  // House seats for each state of g when the House has `total` members.
  function seatsOf(g, total) {
    return apportion(g.byState.map(function (l) { return l ? l.reduce(function (t, u) { return t + g.pop[u]; }, 0) : 0; }), g.byState.map(function (l) { return l ? l.length : 0; }), total);
  }

  /* The House vote of 2026 for each unit. Results exist by district only. Inside a district every unit keeps its lean of 2024 and
   * all units move by the same step (in log odds) until the district has its real result. A district where one party had no
   * candidate is moved as a whole by the middle step of the others. The number of votes is that of 2024. */
  function congress(g) {
    if (g.congress) return g.congress;
    if (!g.house26 || !g.today || !g.votes_d || !g.votes_r) return null;
    var K = g.house26.length, units = [], step = new Float64Array(K), D = new Float64Array(K), R = new Float64Array(K), i, q;
    for (q = 0; q < K; q++) units.push([]);
    for (i = 0; i < g.n; i++) if (g.today[i] >= 0) { units[g.today[i]].push(i); D[g.today[i]] += g.votes_d[i]; R[g.today[i]] += g.votes_r[i]; }
    var logit = function (p) { return Math.log(p / (1 - p)); }, back = function (x) { return 1 / (1 + Math.exp(-x)); };
    var moved = [];
    g.house26.forEach(function (s, q) { if (s != null && D[q] * R[q] > 0) moved.push(logit(s) - logit(D[q] / (D[q] + R[q]))); });
    moved.sort(function (a, b) { return a - b; });
    var usual = moved.length ? (moved[moved.length - 1 >> 1] + moved[moved.length >> 1]) / 2 : 0;
    var part = function (i, s) { return back(Math.log((g.votes_d[i] + 0.5) / (g.votes_r[i] + 0.5)) + s); };
    for (q = 0; q < K; q++) {
      if (!(D[q] * R[q] > 0)) { step[q] = usual; continue; }
      var share = g.house26[q] != null ? g.house26[q] : back(logit(D[q] / (D[q] + R[q])) + usual), lo = -6, hi = 6;
      for (var t = 0; t < 40; t++) {
        var mid = (lo + hi) / 2, sum = 0;
        for (i = 0; i < units[q].length; i++) { var u = units[q][i]; sum += (g.votes_d[u] + g.votes_r[u]) * part(u, mid); }
        if (sum < share * (D[q] + R[q])) lo = mid; else hi = mid;
      }
      step[q] = (lo + hi) / 2;
    }
    var d = new Float64Array(g.n), r = new Float64Array(g.n);
    for (i = 0; i < g.n; i++) {
      var votes = g.votes_d[i] + g.votes_r[i];
      d[i] = votes * part(i, g.today[i] < 0 ? usual : step[g.today[i]]); r[i] = votes - d[i];
    }
    return g.congress = { d: d, r: r, usual: usual };
  }

  /* Who is ahead in each piece. year: 2024 (president) or 2026 (House). share is the Democratic part of the two-party vote. */
  function leads(g, labels, k, year) {
    var v = year === 2026 ? congress(g) : g.votes_d && g.votes_r ? { d: g.votes_d, r: g.votes_r } : null, i;
    if (!v) return null;
    var d = new Float64Array(k), r = new Float64Array(k), out = { d: 0, r: 0, share: new Float64Array(k) };
    for (i = 0; i < g.n; i++) if (labels[i] >= 0) { d[labels[i]] += v.d[i]; r[labels[i]] += v.r[i]; }
    for (i = 0; i < k; i++) { out.share[i] = d[i] + r[i] > 0 ? d[i] / (d[i] + r[i]) : 0.5; if (d[i] > r[i]) out.d++; else if (r[i] > d[i]) out.r++; }
    return out;
  }

  var api = { congress: congress, leads: leads, load: load, outlines: outlines, solve: solve, makeStates: makeStates, seatsOf: seatsOf, sizes: sizes, ways: WAYS.slice(), stats: stats, pieceStats: pieceStats, algorithms: ALGORITHMS.slice(), weights: WEIGHTS.slice() };
  root.PlayEngine = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof self !== 'undefined' ? self : typeof globalThis !== 'undefined' ? globalThis : this);
