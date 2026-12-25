/* What the page works out from a map before it draws: colors, how ragged a district is, and why.
 * Plain script, no DOM: loaded by index.html and by the Node tests. See docs/PLAYGROUND.md, "Colors that stay". */
(function (root) {
  'use strict';

  /* Colors for k districts, as near as possible to what is on screen now.
   *   near:  array of k Sets, the neighbours of each district
   *   labels, area: per unit, the district (-1 outside) and the drawn size
   *   before: null, or per unit the color on screen now (-1 none)
   * Each district asks for the color that already covers most of it. Bigger claims go first, and neighbours never
   * share a color unless a district has every color around it and no neighbour can give one up. */
  function colors(near, labels, area, before, k, many) {
    var cover = new Float64Array(k * many), i, c;
    if (before) for (i = 0; i < labels.length; i++) if (labels[i] >= 0 && before[i] >= 0) cover[labels[i] * many + before[i]] += area[i];
    var color = new Int8Array(k).fill(-1), used = new Array(many).fill(0), claim = new Float64Array(k), order = [];
    for (i = 0; i < k; i++) { order.push(i); for (c = 0; c < many; c++) claim[i] = Math.max(claim[i], cover[i * many + c]); }
    order.sort(function (a, b) { return claim[b] - claim[a] || near[b].size - near[a].size || a - b; });
    var pick = function (i, not) {
      var taken = new Set(), best = -1;
      near[i].forEach(function (j) { taken.add(color[j]); });
      for (var c = 0; c < many; c++) {
        if (taken.has(c) || c === not) continue;
        if (best < 0 || cover[i * many + c] > cover[i * many + best] || (cover[i * many + c] === cover[i * many + best] && used[c] < used[best])) best = c;
      }
      return best;
    };
    order.forEach(function (i) {
      var best = pick(i, -1);
      for (var c = 0; best < 0 && c < many; c++) {
        // Every color is around it: take one that a single neighbour holds and can swap.
        var holds = Array.from(near[i]).filter(function (j) { return color[j] === c; });
        if (holds.length !== 1) continue;
        var other = pick(holds[0], c);
        if (other >= 0) { used[c]--; used[other]++; color[holds[0]] = other; best = c; }
      }
      color[i] = best < 0 ? i % many : best;
      used[color[i]]++;
    });
    return color;
  }

  /* Outline of each district by what it follows: [coast or national border, state line, river or lake, county line, none].
   *   segs: [from, to, unit, other unit or -1, length, kind 0..4]; area: per unit, drawn size */
  function outline(segs, labels, area, k) {
    var by = [], size = new Float64Array(k), near = [], i;
    for (i = 0; i < k; i++) { by.push([0, 0, 0, 0, 0]); near.push(new Map()); }
    for (i = 0; i < labels.length; i++) if (labels[i] >= 0) size[labels[i]] += area[i];
    segs.forEach(function (s) {
      var a = labels[s[2]], b = s[3] < 0 ? -1 : labels[s[3]];
      if (a === b) return;
      if (a >= 0) by[a][s[5]] += s[4];
      if (b >= 0) by[b][s[5]] += s[4];
      if (a >= 0 && b >= 0) { near[a].set(b, (near[a].get(b) || 0) + s[4]); near[b].set(a, (near[b].get(a) || 0) + s[4]); }
    });
    var length = by.map(function (r) { return r[0] + r[1] + r[2] + r[3] + r[4]; });
    // Polsby-Popper: 1 for a circle.
    var smooth = length.map(function (l, i) { return l ? 4 * Math.PI * size[i] / (l * l) : 0; });
    return { by: by, near: near, length: length, smooth: smooth };
  }

  // The most ragged tenth (at least one): the largest smoothness that still counts as odd.
  function oddLine(smooth) {
    var s = Array.from(smooth).sort(function (a, b) { return a - b; });
    return s[Math.max(0, Math.round(s.length / 10) - 1)];
  }

  /* Why district i has its shape, in plain sentences. rules: the weights that are on. around: name of a dense
   * district that this one wraps, or ''. */
  function reasons(out, i, rules, around) {
    var share = out.by[i].map(function (v) { return v / (out.length[i] || 1); }), say = [], pc = function (v) { return Math.round(100 * v) + '%'; };
    if (share[0] > .35) say.push('Coast or national border makes ' + pc(share[0]) + ' of its outline. No rule can smooth that.');
    if (share[1] > .3) say.push('State lines make ' + pc(share[1]) + ' of its outline.' + (rules.state ? ' You asked to keep them.' : ''));
    if (share[2] > .25) say.push('Rivers and lakes make ' + pc(share[2]) + ' of its outline.');
    if (share[3] > .35) say.push('County lines make ' + pc(share[3]) + ' of its outline, so it can look like stairs.' + (rules.county ? ' You asked to keep counties whole.' : ''));
    if (around) say.push('It wraps around ' + around + ', where a small area already holds a full district.');
    if (share[4] > .35) say.push(pc(share[4]) + ' of its outline follows no line you can name. The solver chose that part so that the people come out equal.');
    if (!say.length) say.push('No single line explains it. It is a mix of the lines below.');
    return { share: share, say: say };
  }

  var api = { colors: colors, outline: outline, oddLine: oddLine, reasons: reasons };
  root.PlayView = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof self !== 'undefined' ? self : typeof globalThis !== 'undefined' ? globalThis : this);
