'use strict';
// node --test tests/test_play_engine.js
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const E = require('../site/play/engine.js');

const R = path.join(__dirname, '..', 'site', 'data');
function rng(s){let a=s>>>0;return()=>{a=(a+0x6D2B79F5)>>>0;let t=Math.imul(a^(a>>>15),1|a);t^=t+Math.imul(t^(t>>>7),61|t);return((t^(t>>>14))>>>0)/4294967296}}
// grid of W x H units, clustered people, 50 states in a 10x5 layout
const grid=(W,H,P=331e6)=>{const r=rng(5),n=W*H,d={n,states:[],x:[],y:[],pop:[],area:[],state:[],county:[],place:[],today:[],votes_d:[],votes_r:[],a:[],b:[],km:[],water:[],ridge:[],sci:[],counties:[],places:[]};
 for(let s=0;s<50;s++)d.states.push(['S'+s,'State '+s,0]);
 const cit=[...Array(120)].map(()=>[r()*W,r()*H,1+r()*r()*14]);
 for(let j=0;j<H;j++)for(let i=0;i<W;i++){let v=.3+r()*.7,pl=-1;cit.forEach((c,q)=>{const t=((i-c[0])**2+(j-c[1])**2)/(W/100*c[2]/3)**2;if(t<9)v+=c[2]*Math.exp(-t/2);if(t<1&&pl<0)pl=q});
  d.x.push((i+r()*.3)*4500/W);d.y.push((j+r()*.3)*2700/H);d.pop.push(v);d.area.push(4500*2700/n);d.place.push(pl);
  const s=Math.min(9,Math.floor((i+3*Math.sin(j/W*30))/W*10+0))|0;d.state.push(Math.max(0,s)+10*Math.floor(j/H*5));
  d.county.push(Math.floor((i+2*Math.sin(j/5))/8+10)*1000+Math.floor((j+2*Math.sin(i/6))/8+10));d.votes_d.push(r()*v);d.votes_r.push(r()*v)}
d.metro=d.place;
 const tot=d.pop.reduce((a,b)=>a+b);d.pop=d.pop.map(v=>Math.min(12000,Math.round(v*P/tot)));
 const cid=new Map();d.county=d.county.map(c=>{if(!cid.has(c))cid.set(c,cid.size);return cid.get(c)});d.counties=[...cid.keys()].map(c=>[String(c),'C'+c]);
 const E=(u,v)=>{d.a.push(u);d.b.push(v);d.km.push(1+r()*20);const iu=u%W,ju=u/W|0,iv=v%W,jv=v/W|0;const riv=(i,j)=>Math.floor((i+6*Math.sin(j/9))/23);d.water.push(riv(iu,ju)!==riv(iv,jv)?1:0);const rg=(i,j)=>Math.floor((j+5*Math.sin(i/11))/19);d.ridge.push(rg(iu,ju)!==rg(iv,jv)?1:0);d.sci.push(d.county[u]===d.county[v]?1:d.state[u]===d.state[v]?.5:.1)};
 for(let j=0;j<H;j++)for(let i=0;i<W;i++){const u=j*W+i;if(i+1<W)E(u,u+1);if(j+1<H)E(u,u+W);if(i+1<W&&j+1<H&&r()<.4)E(u,u+W+1)}
 d.m=d.a.length;return d};
// Pennsylvania block groups; places, ties and ridges are stand-ins made from what the files hold
const pa=()=>{const s=JSON.parse(fs.readFileSync(path.join(R,'PA.json'))),g=JSON.parse(fs.readFileSync(path.join(R,'graphs','PA.json'))),n=s.n,m=g.edges.length/2;
 const d={n,states:[['PA','Pennsylvania',17]],x:s.x,y:s.y,pop:s.pop,state:Array(n).fill(0),county:s.cty,counties:s.counties.map(c=>[c.fips,c.name]),today:s.current,a:[],b:[],km:g.border_km,water:Array(m).fill(0),m};
 for(let i=0;i<m;i++){d.a.push(g.edges[2*i]);d.b.push(g.edges[2*i+1])}
const el=s.elections.pres2024||s.elections.pres2020;d.votes_d=el.d;d.votes_r=el.r;
 const near=Array(n).fill(0),deg=Array(n).fill(0);for(let i=0;i<m;i++){const u=d.a[i],v=d.b[i],l=Math.hypot(s.x[u]-s.x[v],s.y[u]-s.y[v]);near[u]+=l;near[v]+=l;deg[u]++;deg[v]++}
 d.area=near.map((v,i)=>Math.max(.05,(v/(deg[i]||1))**2));
 d.place=d.area.map((a,i)=>a<1.5?Math.floor((s.x[i]+500)/12)*100+Math.floor((s.y[i]+500)/12):-1);
 d.sci=d.a.map((u,i)=>s.cty[u]===s.cty[d.b[i]]?1:.3);
 d.ridge=d.a.map((u,i)=>Math.floor(s.y[u]/40)!==Math.floor(s.y[d.b[i]]/40)?1:0);
 // rivers stand-in: county lines that run north-south
 d.water=d.a.map((u,i)=>s.cty[u]!==s.cty[d.b[i]]&&Math.abs(s.x[u]-s.x[d.b[i]])>Math.abs(s.y[u]-s.y[d.b[i]])?1:0);
 return d};

// A small made-up country with 50 small states, and one real state.
const small = E.load(grid(60, 40, 2e7));
const real = E.load(pa());

function solve(g, opt) {
  let first = null, last = null;
  for (const s of E.solve(g, opt)) {
    assert.ok(s.labels instanceof Int16Array && s.labels.length === g.n);
    assert.ok(s.progress >= 0 && s.progress <= 1);
    if (!first) first = s;
    last = s;
  }
  assert.strictEqual(last.progress, 1);
  return { first, last, labels: last.labels, stats: last.stats };
}

// Exactly k non-empty pieces, each connected, counted here and not by the engine.
function checkPieces(g, labels, k, stateOnly) {
  const seen = new Uint8Array(g.n), parts = new Array(k).fill(0);
  for (let i = 0; i < g.n; i++) {
    const inside = !(stateOnly >= 0) || g.state[i] === stateOnly;
    assert.strictEqual(labels[i] >= 0, inside, 'unit ' + i + ' labelled exactly when it is in the area');
    if (!inside || seen[i]) continue;
    assert.ok(labels[i] < k);
    parts[labels[i]]++;
    const stack = [i];
    seen[i] = 1;
    while (stack.length) {
      const u = stack.pop();
      for (let e = g.xadj[u]; e < g.xadj[u + 1]; e++) {
        const v = g.adj[e];
        if (!seen[v] && labels[v] === labels[i]) { seen[v] = 1; stack.push(v); }
      }
    }
  }
  assert.deepStrictEqual(parts, new Array(k).fill(1), 'every piece is one connected part');
}

function check(g, opt) {
  const r = solve(g, opt), o = opt.stateOnly >= 0 ? opt.stateOnly : -1;
  const units = o >= 0 ? g.byState[o].length : g.n, k = Math.min(opt.k, units);
  checkPieces(g, r.first.labels, k, o);
  checkPieces(g, r.labels, k, o);
  assert.strictEqual(r.stats.pieces_ok, true);
  if (r.stats.max_dev > (opt.tolerance || 0.02) + 1e-9) {
    assert.ok(r.stats.notes.some(n => /balanced to within|differ by up to/.test(n)),
      'uneven pieces need a note: ' + JSON.stringify(opt) + ' ' + r.stats.max_dev);
  }
  if (k !== opt.k) assert.ok(r.stats.notes.some(n => /units here/.test(n)));
  return r;
}

test('every algorithm gives a valid, balanced map, and the maps differ', () => {
  for (const [g, k] of [[small, 12], [real, 17]]) {
    const maps = [];
    for (const algorithm of E.algorithms) {
      const r = check(g, { k, algorithm, seed: 1 });
      assert.ok(r.stats.max_dev <= 0.02 + 1e-9, algorithm + ' ' + r.stats.max_dev);
      const cut = [];
      for (let i = 0; i < g.m; i++) cut.push(r.labels[g.a[i]] !== r.labels[g.b[i]]);
      for (const other of maps) {
        const either = cut.filter((c, i) => c || other.cut[i]).length;
        const differ = cut.filter((c, i) => c !== other.cut[i]).length;
        assert.ok(differ / either > 0.15, algorithm + ' looks like ' + other.algorithm + ' ' + differ / either);
      }
      maps.push({ algorithm, cut });
    }
  }
});

test('every single setting gives a valid map', () => {
  for (const w of E.weights) {
    for (const algorithm of ['bisect', 'short']) check(real, { k: 17, algorithm, weights: { [w]: 1 }, seed: 2, stateOnly: 0 });
    check(small, { k: 60, weights: { [w]: 1 }, seed: 2 });
  }
  for (const size of [0.5, 1]) check(small, { k: 30, size, seed: 2 });
  for (const tolerance of [0.005, 0.1]) check(small, { k: 30, tolerance, seed: 2 });
});

test('pairwise cover of all option combinations', () => {
  const factors = {
    algorithm: E.algorithms, k: [2, 17, 50, 435, 1000], size: [0, 0.5, 1], tolerance: [0.02, 0.1], stateOnly: [-1, 7]
  };
  for (const w of E.weights) factors[w] = [0, 0.5, 1];
  const names = Object.keys(factors), open = new Set();
  const key = (i, a, j, b) => i + ':' + a + ',' + j + ':' + b;
  for (let i = 0; i < names.length; i++) for (let j = i + 1; j < names.length; j++)
    factors[names[i]].forEach((_, a) => factors[names[j]].forEach((__, b) => open.add(key(i, a, j, b))));
  let seed = 1, cases = 0;
  const rand = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
  while (open.size) {
    let best = null, gain = -1;
    const [first] = open;
    const [p, q] = first.split(',').map(s => s.split(':').map(Number));
    for (let t = 0; t < 60; t++) {
      const row = names.map(n => Math.floor(rand() * factors[n].length));
      row[p[0]] = p[1]; row[q[0]] = q[1];
      let got = 0;
      for (let i = 0; i < names.length; i++) for (let j = i + 1; j < names.length; j++) got += open.has(key(i, row[i], j, row[j]));
      if (got > gain) { gain = got; best = row; }
    }
    for (let i = 0; i < names.length; i++) for (let j = i + 1; j < names.length; j++) open.delete(key(i, best[i], j, best[j]));
    const v = Object.fromEntries(names.map((n, i) => [n, factors[n][best[i]]]));
    const weights = Object.fromEntries(E.weights.map(w => [w, v[w]]));
    check(small, { k: v.k, algorithm: v.algorithm, size: v.size, tolerance: v.tolerance, stateOnly: v.stateOnly, weights, seed: cases++ });
  }
  assert.ok(cases >= 21);
});

// The share of cut borders for which f holds.
function cutShare(g, labels, f) {
  let yes = 0, all = 0;
  for (let i = 0; i < g.m; i++) if (labels[g.a[i]] !== labels[g.b[i]]) { all++; yes += f(i); }
  return yes / all;
}

test('each weight moves its own measure the right way', () => {
  // [setting, graph, k, measure, +1 when more is better]
  const cases = [
    ['state', small, 60, (g, r) => r.stats.states_crossed, -1],
    ['county', real, 17, (g, r) => r.stats.counties_split, -1],
    ['city', small, 60, (g, r) => r.stats.metros_split, -1],
    ['water', real, 17, (g, r) => cutShare(g, r.labels, i => g.water[i]), 1],
    ['ridge', real, 17, (g, r) => cutShare(g, r.labels, i => g.ridge[i]), 1],
    ['social', small, 60, (g, r) => cutShare(g, r.labels, i => g.sci[i]), -1],
    ['compact', small, 60, (g, r) => r.stats.compactness, 1],
    ['today', real, 17, (g, r) => r.stats.moved_share, -1]
  ];
  for (const [w, g, k, measure, sign] of cases) {
    const at = value => ['bisect', 'power', 'straight', 'mesh'].reduce((sum, algorithm) => sum +
      measure(g, solve(g, { k, algorithm, seed: 3, weights: { [w]: value }, stateOnly: w === 'today' ? 0 : -1 })), 0) / 4;
    const none = at(0), half = at(0.5), full = at(1);
    assert.ok(sign * (full - none) > 0, `${w}: ${none} then ${full}`);
    assert.ok(sign * (half - none) >= 0, `${w} at one half: ${none} then ${half}`);
  }
});

test('state lines: none crossed at full weight, whole states when there are few pieces', () => {
  const many = check(small, { k: 120, weights: { state: 1 } });
  assert.strictEqual(many.stats.states_crossed, 0);
  const few = check(small, { k: 9, weights: { state: 1 } });
  assert.strictEqual(few.stats.states_crossed, 9);
  assert.ok(few.stats.notes.some(n => /groups? of whole states/.test(n)));
  for (let s = 0; s < 50; s++) assert.strictEqual(new Set(small.byState[s].map(u => few.labels[u])).size, 1);
});

test('settings without effect or data are said in words', () => {
  const notes = (g, opt) => solve(g, opt).stats.notes.join(' ');
  assert.match(notes(real, { k: 17, weights: { today: 1 } }), /Today's map has 435 districts/);
  assert.match(notes(real, { k: 17, stateOnly: 0, weights: { state: 1 } }), /Only one state/);
  assert.match(notes(real, { k: 17, weights: { county: 1 } }), /must be split|^$/);
  const bare = grid(12, 10, 1e6);
  for (const name of ['county', 'place', 'metro', 'today', 'sci', 'water', 'ridge', 'votes_d', 'votes_r', 'area']) delete bare[name];
  const g = E.load(bare);
  const r = check(g, { k: 5, weights: Object.fromEntries(E.weights.map(w => [w, 1])) });
  for (const words of ['counties', 'big metros', 'rivers', 'mountain ridges', 'social', "today's map"])
    assert.match(r.stats.notes.join(' '), new RegExp('nothing on ' + words));
});

test('votes on today\'s lines give the official results', () => {
  const d = JSON.parse(require('fs').readFileSync(require('path').join(__dirname, '../site/data/play/us.json'))), g = E.load(d);
  const now = E.leads(g, g.today, 435, 2026), then = E.leads(g, g.state, 50, 2024);
  assert.deepStrictEqual([now.d, now.r], [260, 175]);
  assert.strictEqual(d.states.reduce((t, s, i) => t + (then.share[i] > .5 ? s[2] + 2 : 0), 3), 226);
  d.house26.forEach((s, q) => { if (s !== null) assert.ok(Math.abs(now.share[q] - s) < 1e-3, 'district ' + q); });
  const c = E.congress(g); let all = 0; for (let i = 0; i < g.n; i++) all += Math.abs(c.d[i] + c.r[i] - g.votes_d[i] - g.votes_r[i]);
  assert.ok(all < 1);
});

test('big metros are built-up land, and a cut counts only when the metro would fit in one district', () => {
  const d = JSON.parse(require('fs').readFileSync(require('path').join(__dirname, '../site/data/play/us.json'))), g = E.load(d);
  const metro = name => { const by = {}; for (let u = 0; u < g.n; u++) if (g.place[u] >= 0 && d.places[g.place[u]] === name && g.metro[u] >= 0) by[g.metro[u]] = (by[g.metro[u]] || 0) + g.pop[u]; return +Object.entries(by).sort((a, b) => b[1] - a[1])[0][0]; };
  assert.strictEqual(new Set(g.metro).size, 101);
  assert.strictEqual(metro('New York'), 0);
  assert.notStrictEqual(metro('New York'), metro('Philadelphia'));
  const s = E.stats(g, g.today, 435, { size: 0 });
  assert.ok(s.metros > 50 && s.metros < 100 && s.metros_split > 0 && s.metros_split < s.metros);
  const labels = new Int32Array(g.n), h = metro('Houston'); let turn = 0;
  for (let u = 0; u < g.n; u++) labels[u] = g.metro[u] === h ? 1 + turn++ % 2 : 0;
  assert.ok(!E.stats(g, labels, 435, { size: 0 }).metros_over.includes(h), 'Houston is bigger than a district');
  assert.ok(E.stats(g, labels, 3, { size: 0 }).metros_over.includes(h), 'but it fits in a third of the country');
});

test('only major rivers count', () => {
  const d = JSON.parse(require('fs').readFileSync(require('path').join(__dirname, '../site/data/play/us.json')));
  const km = {}; let all = 0; d.water.forEach((w, i) => { if (w) { all += d.km[i]; const s = d.states[d.state[d.a[i]]][0]; km[s] = (km[s] || 0) + d.km[i]; } });
  assert.ok(all > 40000 && all < 60000, all);
  assert.ok(km.IL > 1000 && km.IL < 1900, km.IL); // the Mississippi, Ohio, Wabash, Illinois and the lake, without the Fox and the Des Plaines
});

test('ridges are only in mountains', () => {
  const d = JSON.parse(require('fs').readFileSync(require('path').join(__dirname, '../site/data/play/us.json')));
  const by = {}; let high = 0;
  for (let i = 0; i < d.m; i++) if (d.ridge[i]) { high += d.km[i]; for (const u of [d.a[i], d.b[i]]) by[d.states[d.state[u]][0]] = true; }
  for (const flat of ['FL', 'KS', 'IA', 'LA', 'MI']) assert.ok(!by[flat], flat);
  for (const steep of ['CO', 'WV', 'VT', 'WA', 'TN']) assert.ok(by[steep], steep);
  assert.ok(high / d.km.reduce((a, b) => a + b, 0) < .15);
});

test('the same options give the same map, and votes do not steer it', () => {
  const opt = { k: 17, algorithm: 'anneal', seed: 9, weights: { county: 0.5, compact: 0.5 } };
  const one = solve(real, opt).labels;
  assert.deepStrictEqual(solve(real, opt).labels, one);
  assert.notDeepStrictEqual(solve(real, { ...opt, seed: 10 }).labels, one);
  const other = pa();
  other.votes_d = other.votes_d.map(() => 0);
  assert.deepStrictEqual(solve(E.load(other), opt).labels, one);
  const s = E.stats(real, one, 17);
  assert.strictEqual(s.seats_d + s.seats_r, 17);
  assert.deepStrictEqual(s.notes, []);
});

test('a country-sized job: early map, then a balanced one', () => {
  const g = E.load(grid(220, 140));
  const started = Date.now();
  const run = E.solve(g, { k: 435, algorithm: 'power', seed: 1 });
  const first = run.next().value;
  const early = Date.now() - started;
  checkPieces(g, first.labels, 435, -1);
  let last = first;
  for (const s of run) last = s;
  checkPieces(g, last.labels, 435, -1);
  assert.ok(last.stats.max_dev <= 0.02 + 1e-9);
  // Loose limits: the target is 8 s, shared runners are slower.
  assert.ok(early < 10000 && Date.now() - started < 40000);
});

const usFile = path.join(__dirname, '..', 'site', 'data', 'play', 'us.json');
test('the whole country', { skip: !fs.existsSync(usFile) && 'no site/data/play/us.json' }, () => {
  const g = E.load(JSON.parse(fs.readFileSync(usFile)));
  for (const opt of [{ k: 435 }, { k: 435, algorithm: 'power', weights: { county: 1, compact: 1 } }, { k: 435, weights: { state: 1 } },
    { k: 435, weights: { today: 1 } }]) {
    const r = check(g, { seed: 1, ...opt });
    if (!opt.weights || !opt.weights.state) assert.ok(r.stats.max_dev <= 0.02 + 1e-9, JSON.stringify(opt) + r.stats.max_dev);
  }
});

test('facts about each piece add up to the whole', () => {
  const { labels, stats } = solve(real, { k: 17, seed: 1 });
  const facts = E.pieceStats(real, labels, 17);
  const sum = key => facts.reduce((t, p) => t + p[key], 0);
  assert.strictEqual(facts.length, 17);
  assert.strictEqual(sum('people'), real.pop.reduce((a, b) => a + b, 0));
  assert.strictEqual(sum('votes_d'), real.votes_d.reduce((a, b) => a + b, 0));
  assert.ok(Math.abs(sum('compactness') / 17 - stats.compactness) < 1e-9);
  for (const p of facts) {
    assert.ok(p.area > 0 && p.counties.length >= 1 && typeof p.counties[0] === 'string');
    assert.deepStrictEqual(p.states, ['PA']);
  }
  assert.ok(Number.isInteger(stats.metros_split) && stats.compactness > 0);
  const bare = grid(12, 10, 1e6);
  for (const name of ['county', 'place', 'metro', 'votes_d', 'votes_r', 'area']) delete bare[name];
  const g = E.load(bare), r = solve(g, { k: 4 });
  assert.strictEqual(r.stats.metros_split, 0);
  assert.ok(r.stats.compactness > 0);
  assert.deepStrictEqual(E.pieceStats(g, r.labels, 4).map(p => [p.counties.length, p.place, p.votes_d]), new Array(4).fill([0, null, null]));
});

test('moved_share uses the best match of numbers', () => {
  // A greedy match takes the single largest overlap first and keeps 101; the best match keeps 180.
  const d = { n: 4, x: [0, 1, 2, 3], y: [0, 0, 0, 0], pop: [100, 90, 90, 1], today: [0, 1, 0, 1], a: [0, 1, 2], b: [1, 2, 3] };
  const s = E.stats(E.load(d), Int16Array.from([0, 0, 1, 1]), 2);
  assert.ok(Math.abs(s.moved_share - (1 - 180 / 281)) < 1e-12, String(s.moved_share));
  // Against every numbering, on a real map with six pieces.
  const labels = solve(real, { k: 6, seed: 4 }).labels, ids = [...new Set(real.today)].sort((a, b) => a - b);
  const over = Array.from({ length: 6 }, () => new Array(ids.length).fill(0));
  for (let i = 0; i < real.n; i++) over[labels[i]][ids.indexOf(real.today[i])] += real.pop[i];
  const best = (p, used) => p === 6 ? 0 : Math.max(...ids.map((_, d) => used & (1 << d) ? 0 : over[p][d] + best(p + 1, used | (1 << d))));
  const total = real.pop.reduce((a, b) => a + b);
  assert.ok(Math.abs(E.stats(real, labels, 6).moved_share - (1 - best(0, 0) / total)) < 1e-9);
});

test('the note about a gap states the real gap and never says "2%, not 2%"', () => {
  for (const opt of [{ k: 300, tolerance: 1e-6 }, { k: 17, stateOnly: 0, tolerance: 1e-9 }, { k: 900 }, { k: 400, size: 1 }]) {
    const r = check(small, { seed: 1, ...opt });
    const said = r.stats.notes.join(' ').match(/to within ([\d.]+)% of an equal share, not ([\d.]+)%\. (\d+) of (\d+) pieces/);
    if (r.stats.max_dev <= (opt.tolerance || 0.02) + 1e-9) { assert.strictEqual(said, null); continue; }
    assert.ok(said, r.stats.notes.join(' '));
    assert.notStrictEqual(said[1], said[2]);
    assert.ok(+said[2] > 0);
    assert.ok(Math.abs(said[1] / 100 - r.stats.max_dev) <= Math.max(6e-4, 0.01 * r.stats.max_dev), said[1] + ' ' + r.stats.max_dev);
  }
});

test('units bigger than a piece are named as the reason', () => {
  const d = grid(20, 10, 1e6);
  d.pop[0] = 1e6;
  const r = check(E.load(d), { k: 10, seed: 1 });
  assert.match(r.stats.notes.join(' '), /1 unit is bigger than one piece .* units cannot be cut/);
});

test('a tighter tolerance never ends more uneven than the default', () => {
  for (const [g, k] of [[small, 200], [real, 60]]) {
    const usual = solve(g, { k, seed: 1 }).stats.max_dev;
    for (const tolerance of [0.005, 0.001]) assert.ok(solve(g, { k, seed: 1, tolerance }).stats.max_dev <= Math.max(usual, 0.02) + 1e-9);
  }
});

test('social ties fall back to commuting flows, and the note says which', () => {
  const d = pa();
  d.flow = d.sci.map((v, i) => i % 50 === 0 ? null : v === 1 ? 1 : 0.05);
  delete d.sci;
  const g = E.load(d);
  const across = r => cutShare(g, r.labels, i => g.county[g.a[i]] === g.county[g.b[i]]);
  const none = solve(g, { k: 17, seed: 3 }), full = solve(g, { k: 17, seed: 3, weights: { social: 1 } });
  assert.ok(across(full) < across(none) - 0.05, across(none) + ' ' + across(full));
  assert.match(full.stats.notes.join(' '), /commuting between counties; the data has no friendship measure/);
  assert.ok(!none.stats.notes.some(n => /Social ties/.test(n)));
  assert.match(solve(real, { k: 17, weights: { social: 1 } }).stats.notes.join(' '), /friendship links/);
});

test('counties first: the county setting acts below full weight', () => {
  const at = county => solve(real, { k: 17, algorithm: 'counties', seed: 3, weights: county ? { county } : {} }).labels;
  assert.notDeepStrictEqual(at(0.5), at(0));
});

test('the count of counties bigger than a piece matches a recount', () => {
  const r = solve(real, { k: 60, weights: { county: 1 }, seed: 1 });
  const by = new Map();
  for (let i = 0; i < real.n; i++) by.set(real.county[i], (by.get(real.county[i]) || 0) + real.pop[i]);
  const share = real.pop.reduce((a, b) => a + b) / 60;
  const big = [...by.values()].filter(v => v > share * 1.02).length;
  assert.ok(big > 1);
  assert.ok(r.stats.notes.includes(big + ' counties are bigger than one piece and must be split.'), r.stats.notes.join(' '));
});

// The real country, with true outlines as the page uses it.
const whole = (() => {
  const us = JSON.parse(fs.readFileSync(path.join(R, 'play', 'us.json')));
  const shapes = JSON.parse(fs.readFileSync(path.join(R, 'play', 'shapes.json')));
  Object.assign(us, E.outlines(us, shapes));
  return { us, g: E.load(us) };
})();

test('Alaska and Hawaii are measured at their true size, and are not rated as circles', () => {
  const { us, g } = whole;
  const real = { AK: [1.45e6, 1.8e6], HI: [1.5e4, 1.8e4] };
  for (const [abbr, [low, high]] of Object.entries(real)) {
    const s = us.states.findIndex(t => t[0] === abbr);
    let area = 0;
    for (let i = 0; i < us.n; i++) if (us.state[i] === s) area += us.ga[i];
    assert.ok(area > low && area < high, abbr + ' ' + area);
    const labels = Int16Array.from(us.state, t => t === s ? 0 : 1);
    const c = E.pieceStats(g, labels, 2)[0].compactness;
    assert.ok(c > .05 && c < .7, abbr + ' roundness ' + c);
  }
});

test('the first map of the page: no state line crossed, equal inside each state, fewer counties cut than today', () => {
  const { us, g } = whole;
  const { labels, stats } = solve(g, { k: 435, algorithm: 'anneal', weights: { state: 1, county: 1, compact: .5 }, size: 0, tolerance: .02, seed: 0, stateOnly: -1 });
  checkPieces(g, labels, 435, -1);
  assert.strictEqual(stats.states_crossed, 0);
  assert.ok(stats.state_dev <= .0201, String(stats.state_dev));
  assert.ok(stats.counties_split < 300, String(stats.counties_split));
  assert.ok(E.stats(g, Int16Array.from(us.today), 435).counties_split > 350);
});

test('state_dev is null once a piece crosses a state line', () => {
  const labels = Int16Array.from({ length: small.n }, (_, i) => i < small.n / 2 ? 0 : 1);
  assert.strictEqual(E.stats(small, labels, 2).state_dev, null);
});

test('rivers: with the rule on, far more of the border runs along water, also when counties are kept', () => {
  const { us, g } = whole;
  const wet = labels => { let all = 0, on = 0; for (let e = 0; e < us.m; e++) { const a = labels[us.a[e]], b = labels[us.b[e]]; if (a < 0 || b < 0 || a === b) continue; all += us.km[e]; if (us.water[e]) on += us.km[e]; } return on / all; };
  for (const abbr of ['NC', 'PA', 'WA']) {
    const stateOnly = us.states.findIndex(s => s[0] === abbr), k = us.states[stateOnly][2];
    const draw = weights => solve(g, { k, algorithm: 'anneal', weights, size: 0, tolerance: .02, seed: 0, stateOnly, tries: 7 });
    const off = draw({ county: 1, compact: .5 }), on = draw({ county: 1, water: 1, compact: .5 });
    checkPieces(g, on.labels, k, stateOnly);
    assert.ok(wet(on.labels) > 1.5 * wet(off.labels), abbr + ' ' + wet(off.labels) + ' to ' + wet(on.labels));
  }
});

test('several tries: the same choice each time, and never a worse one than a single try', () => {
  const opt = { k: 14, algorithm: 'anneal', weights: { county: 1, compact: .5 }, size: 0, tolerance: .02, seed: 0, stateOnly: whole.us.states.findIndex(s => s[0] === 'NC') };
  const one = solve(whole.g, opt), many = solve(whole.g, { ...opt, tries: 6 }), again = solve(whole.g, { ...opt, tries: 6 });
  assert.deepStrictEqual(many.labels, again.labels);
  assert.ok(many.stats.max_dev <= .0201 && many.stats.counties_split <= one.stats.counties_split + 1);
});

const drain = run => { let s; for (s of run); return s; };
const peopleOf = (g, labels, k) => { const p = new Array(k).fill(0); labels.forEach((l, u) => p[l] += g.pop[u]); return p; };

test('own states: each way gives the asked number, each in one piece, with a name of its own and a seat', () => {
  const { g } = whole;
  for (const way of E.ways) for (const n of way === 'even' || way === 'mine' ? [50] : [2, 12, 50, 100]) {
    const s = drain(E.makeStates(g, { way, n, seed: 0 })), said = way + ' ' + n;
    assert.strictEqual(s.states.length, n, said);
    const st = E.stats(g, s.labels, n, {});
    assert.ok(st.pieces_ok && s.labels.every(l => l >= 0 && l < n), said);
    assert.strictEqual(new Set(s.states.map(x => x[1])).size, n, said + ': two states share a name');
    assert.strictEqual(s.states.reduce((t, x) => t + x[2], 0), 435, said);
    assert.ok(s.states.every(x => x[2] >= 1), said);
    assert.deepStrictEqual(s.labels, drain(E.makeStates(g, { way, n, seed: 0 })).labels, said + ': not the same twice');
  }
});

test('own states: the centers are the capitals or the biggest cities, and another seed moves the lines', () => {
  const { g, us } = whole, make = (way, seed) => drain(E.makeStates(g, { way, n: 50, seed }));
  const names = way => make(way, 0).states.map(s => s[3]);
  for (const c of ['Sacramento', 'Juneau', 'Honolulu', 'St. Paul', 'Boise', 'Nashville', 'Montpelier', 'Indianapolis']) assert.ok(names('capital').includes(c), c);
  for (const c of ['New York', 'Anchorage', 'Portland', 'Burlington', 'Cheyenne']) assert.ok(names('city').includes(c), c);
  // With 50 states each one of today's states gives exactly one center, and that center is inside the new state of its name.
  for (const way of ['city', 'capital']) {
    const s = make(way, 0), from = new Set();
    s.states.forEach(([, , , plain], i) => {
      const at = us.place.findIndex((p, u) => p >= 0 && s.labels[u] === i && us.places[p].includes(plain));
      assert.ok(at >= 0, plain + ' is not in its own state');
      from.add(us.state[at]);
    });
    assert.ok(from.size >= 48, way + ' ' + from.size);
  }
  for (const way of ['city', 'capital', 'ties']) assert.ok(make(way, 0).labels.some((l, u) => l !== make(way, 1).labels[u]), way);
  const even = peopleOf(g, make('even', 0).labels, 50);
  assert.ok(Math.max(...even) / Math.min(...even) < 1.05);
});

test('districts inside own states: none crosses a line, seats follow the people, equal inside each state', () => {
  const { g, us } = whole, made = drain(E.makeStates(g, { way: 'city', n: 50, seed: 0 }));
  const own = E.load({ ...us, state: made.labels, states: made.states });
  assert.deepStrictEqual(E.seatsOf(own, 435), made.states.map(s => s[2]));
  for (const [k, off] of [[435, .021], [573, .021], [1178, .03]]) {
    const s = solve(own, { k, algorithm: 'anneal', weights: { state: 1, county: 1, compact: .5 }, size: 0, tolerance: .02, seed: 0 });
    checkPieces(own, s.labels, k);
    assert.strictEqual(s.stats.states_crossed, 0);
    assert.ok(s.stats.state_dev <= off, k + ': ' + s.stats.state_dev);
    const many = made.states.map(() => new Set());
    s.labels.forEach((l, u) => many[made.labels[u]].add(l));
    assert.deepStrictEqual(many.map(m => m.size), E.seatsOf(own, k));
  }
});

test('the seat formula gives today\'s states the seats they have', () => {
  assert.deepStrictEqual(E.seatsOf(whole.g, 435), whole.us.states.map(s => s[2]));
});

const riverUsed = (g, labels) => { let all = 0, on = 0; for (let i = 0; i < g.m; i++) { const a = labels[g.a[i]], b = labels[g.b[i]]; if (!g.water[i] || a < 0 || b < 0) continue; all += g.km[i]; if (a !== b) on += g.km[i]; } return on / all; };
test('rivers: with the rule on, a good part of the river length becomes a border', () => {
  const { g, us } = whole;
  for (const [abbr, least] of [['PA', .45], ['IL', .5], ['WA', .6], ['MO', .5], ['TX', .45], ['NY', .4]]) {
    const stateOnly = us.states.findIndex(s => s[0] === abbr), k = us.states[stateOnly][2];
    const draw = weights => solve(g, { k, algorithm: 'anneal', weights, size: 0, tolerance: .02, seed: 0, stateOnly, tries: 5 });
    const off = riverUsed(g, draw({ county: 1, compact: .5 }).labels), map = draw({ county: 1, compact: .5, water: 1 }), on = riverUsed(g, map.labels);
    checkPieces(g, map.labels, k, stateOnly);
    assert.ok(map.stats.max_dev <= .0201, abbr + ' ' + map.stats.max_dev);
    assert.ok(on >= least && on > 1.3 * off, abbr + ' ' + off + ' to ' + on);
  }
});

test('what the solver sees: width follows people, land and number; price follows the rules', () => {
  const { g, us } = whole, see = o => E.sizes(g, { k: 435, size: 0, algorithm: 'anneal', stateOnly: -1, weights: {}, ...o });
  const at = name => { const p = us.places.indexOf(name); let best = -1; us.place.forEach((q, u) => { if (q === p && (best < 0 || us.pop[u] > us.pop[best])) best = u; }); return best; };
  const city = at('New York'), plain = at('Billings'), few = see({ k: 50 }), now = see({}), land = see({ size: 1 });
  assert.ok(now.width[city] < 25 && now.width[plain] > 300, now.width[city] + ' ' + now.width[plain]);
  assert.ok(few.width[city] > now.width[city]);
  assert.ok(Math.abs(land.width[city] / land.width[plain] - 1) < .1, 'equal land: the same width everywhere');
  assert.ok(see({ k: 2 }).width.every(w => w > 0));
  // Inside one state nothing outside it is measured.
  const s = us.states.findIndex(x => x[0] === 'OH');
  assert.ok(see({ k: 15, stateOnly: s }).width.every((w, u) => (w > 0) === (us.state[u] === s)));
  assert.ok(now.price.every(p => p === 1), 'no rule, no difference');
  // Only a metro with no more people than a district holds can be kept whole.
  const target = us.pop.reduce((t, p) => t + p, 0) / 435, metros = new Map(), kept = new Set(Array.from(now.whole).filter(m => m >= 0));
  g.metro.forEach((m, u) => { if (m >= 0) metros.set(m, (metros.get(m) || 0) + us.pop[u]); });
  assert.ok(kept.size > 10 && kept.size < metros.size);
  metros.forEach((people, m) => assert.strictEqual(kept.has(m), people <= target));
  const mean = (got, pick) => { let t = 0, m = 0; got.price.forEach((p, e) => { if (g.km[e] > 0 && pick(e)) { t += p; m++; } }); return t / m; };
  const line = e => us.county[g.a[e]] !== us.county[g.b[e]] && us.state[g.a[e]] === us.state[g.b[e]], whole2 = e => us.county[g.a[e]] === us.county[g.b[e]];
  const county = see({ weights: { county: 1 } }), river = see({ weights: { water: 1 } }), strict = see({ weights: { state: 1 } });
  assert.ok(mean(county, line) < mean(county, whole2) / 5);
  assert.ok(mean(river, e => g.water[e]) < mean(river, e => !g.water[e]) / 5);
  assert.ok(mean(strict, e => us.state[g.a[e]] !== us.state[g.b[e]]) === 0);
});

test('names of new states: from today\'s states under them, none twice, and the same map gives the same names', () => {
  const { g, us } = whole, real = drain(E.makeStates(g, { way: 'mine', n: 50, seed: 0, labels: Int16Array.from(us.state) }));
  assert.deepStrictEqual(real.states.map(s => s[1]), us.states.map(s => s[1]), 'today\'s states keep their names');
  assert.deepStrictEqual(real.states.map(s => s[2]), us.states.map(s => s[2]));
  // Two whole states joined: a known name or a blend.
  const join = (a, b) => { const i = us.states.findIndex(s => s[0] === a), j = us.states.findIndex(s => s[0] === b); let next = 0; const no = new Map();
    const labels = Int16Array.from(us.state, s => { s = s === j ? i : s; if (!no.has(s)) no.set(s, next++); return no.get(s); });
    return drain(E.makeStates(g, { way: 'mine', n: 49, seed: 0, labels })).states[no.get(i)][1]; };
  assert.deepStrictEqual([join('KS', 'MO'), join('OR', 'WA'), join('ND', 'SD'), join('MT', 'WY')], ['Flint Hills', 'Cascadia', 'Dakota', 'Absaroka']);
  // Nearly half of the people in one metro: the city names the state. Today's Illinois, Georgia and New York keep their names.
  const even = drain(E.makeStates(g, { way: 'even', n: 50, seed: 0 })).states.map(s => s[1]);
  for (const c of ['Los Angeles', 'San Diego', 'Houston', 'Dallas', 'Philadelphia']) assert.ok(even.includes(c), c + ' in ' + even.join(', '));
  for (const c of ['Suffolk', 'Naperville', 'Port St. Lucie', 'Washington D.C.']) assert.ok(!even.includes(c), c);
  // Names from the list say what they stand for; cities, blends and today's names do not.
  const all = ['even', 'city', 'capital', 'ties'].flatMap(way => drain(E.makeStates(g, { way, n: 50, seed: 0 })).states);
  const listed = all.filter(s => s[4]);
  assert.ok(listed.length > 30 && listed.length < 130, listed.length + ' of ' + all.length);
  assert.ok(all.some(s => s[1] === 'Dallas' && !s[4]) && real.states.every(s => s[4] === ''));
  assert.ok(all.every(s => s[1] !== "Gwich'in" && s[1] !== 'Denali'), 'Alaska does not name a state whose people live elsewhere');
  // A map drawn with rules is made again from the same rules.
  const o = { way: 'mine', n: 50, seed: 3, w: { city: 1, water: 1, ridge: 1 }, size: 0, algo: 'anneal' }, made = drain(E.makeStates(g, o));
  const drawn = solve(g, { k: 50, algorithm: 'anneal', weights: o.w, size: 0, tolerance: .02, seed: 3 });
  assert.deepStrictEqual(made.labels, drawn.labels);
  assert.deepStrictEqual(made.states, drain(E.makeStates(g, { ...o, labels: drawn.labels })).states);
  assert.strictEqual(new Set(made.states.map(s => s[1])).size, 50);
});
