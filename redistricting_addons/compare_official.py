"""How far is each official congressional map from what the neutral maps agree on? (added 2026-12-04)

In short (for people): for every state, the enacted congressional map is lined up with the consensus map (the one
the 21 computer-drawn neutral maps agree on most). Two numbers come out. "Same district" is the share of people the
official map puts in the same district as the consensus. "Neutral support" is, for the average person, the share
of neutral maps that agree with the official map about which district they are in; the same number is worked out
for each neutral map (against the other 20), so the official map gets a rank: 0% means it is less like the neutral
maps than every one of them, 50% means it is a typical neutral map. Seats (2020 president vote) are listed next to
the consensus and the neutral range. A low rank says the map is unusual, not why: courts, communities and the
Voting Rights Act all shape real maps.

For AI agents (detailed):
- Official labels: ``load_state(...).plans["official"]`` (the enacted map, ``current`` in ``site/data/<ST>.json``;
  not the Census-graph repair in ``plans/``). Neutral maps: ``consensus.inputs`` (7 schemes x typical + 2 finals,
  equal weight per scheme). Consensus: ``site/data/consensus/<ST>.staple.census.json``.
- Every map is Hungarian-aligned (``consensus.align``) to the consensus. Votes v[i, d] = weighted share of neutral
  maps putting unit i in district d. ``support(lab) = sum_i pop_i v[i, lab_i] / sum pop``. For neutral map j the
  votes leave j out (weights renormalised). ``rank`` = share of neutral maps with lower support than the official.
- Output ``site/data/consensus_compare/<ST>.json`` and ``docs/OFFICIAL_VS_CONSENSUS.md`` (table, lowest rank first).
  ``python -m redistricting_addons.compare_official [--states ..]``. Single process; a few minutes for all states.
"""
from __future__ import annotations

import argparse
import json

import numpy as np

from .consensus import align, inputs
from .ensemble import ROOT, load_state

OUT = ROOT / "site" / "data" / "consensus_compare"
CONS = ROOT / "site" / "data" / "consensus"


def seats(g, lab, k):
    e = g.elections.get("pres2020")
    if e is None:
        return None
    return int(np.sum(np.bincount(lab, weights=e["d"], minlength=k) > np.bincount(lab, weights=e["r"], minlength=k)))


def compare(st):
    p = CONS / f"{st}.staple.census.json"
    if not p.exists():
        return None
    c = json.loads(p.read_text(encoding="utf-8"))
    g = load_state(ROOT / "site" / "data" / f"{st}.json", graph="census", sci=False)
    k = g.k
    off = g.plans.get("official")
    if off is None or k < 2:
        return None
    cons = np.asarray(c["labels"], np.int64)
    pop = g.pop.astype(float)
    ins = [x for x in inputs(st) if len(x[2]) == g.n]
    per = {}
    for _, s, _ in ins:
        per[s] = per.get(s, 0) + 1
    w = np.array([1.0 / per[s] for _, s, _ in ins])
    D = np.stack([align(l, cons, pop, k) for _, _, l in ins])
    V = np.zeros((g.n, k))
    for j in range(len(D)):
        V[np.arange(g.n), D[j]] += w[j]
    tot = w.sum()

    def support(lab, leave=None):
        v = V[np.arange(g.n), lab]
        t = tot
        if leave is not None:
            v = v - w[leave] * (D[leave] == lab)
            t = tot - w[leave]
        return float((pop * v).sum() / pop.sum() / t)

    offa = align(np.asarray(off, np.int64), cons, pop, k)
    s_off = support(offa)
    s_neu = np.array([support(D[j], leave=j) for j in range(len(D))])
    neu_seats = [seats(g, l, k) for _, _, l in ins]
    out = {"abbr": st, "districts": k,
           "same_district_pop": round(float(pop[offa == cons].sum() / pop.sum()), 3),
           "support_official": round(s_off, 3), "support_neutral_median": round(float(np.median(s_neu)), 3),
           "support_neutral_min": round(float(s_neu.min()), 3), "rank": round(float(np.mean(s_neu < s_off)), 3),
           "seats_official": seats(g, offa, k), "seats_consensus": seats(g, cons, k),
           "seats_neutral": [min(neu_seats), int(np.median(neu_seats)), max(neu_seats)] if neu_seats[0] is not None
           else None,
           "support_by_district": [round(float((pop * V[np.arange(g.n), offa] / tot)[offa == d].sum()
                                               / max(pop[offa == d].sum(), 1)), 3) for d in range(k)]}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{st}.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    return out


def write_report(rows):
    rows = sorted(rows, key=lambda r: (r["rank"], r["support_official"]))
    lines = ["# Official congressional maps vs the neutral consensus", "", "## In short (for people)", "",
             "How much each state's enacted map looks like the maps a neutral computer draws. **Same district**: share "
             "of people the official map puts in the same district as the consensus map. **Neutral support**: for the "
             "average person, the share of neutral maps that agree with the official map on their district. **Rank**: "
             "share of neutral maps that are less like the others than the official map is (0% = less typical than "
             "every neutral map). A low rank means unusual, not unlawful: courts, communities and the Voting Rights "
             "Act shape real maps. Seats are Democratic seats on the 2020 president vote.", "",
             "| State | Districts | Same district | Neutral support (official / neutral median) | Rank | Seats official"
             " / consensus / neutral min-median-max |", "| --- | --: | --: | --: | --: | --- |"]
    for r in rows:
        sn = r["seats_neutral"]
        lines.append(f"| {r['abbr']} | {r['districts']} | {r['same_district_pop']:.0%} | "
                     f"{r['support_official']:.2f} / {r['support_neutral_median']:.2f} | {r['rank']:.0%} | "
                     f"{r['seats_official']} / {r['seats_consensus']} / "
                     f"{'-'.join(map(str, sn)) if sn else 'n/a'} |")
    lines += ["", "---", "", "## For AI agents (detailed)", "",
              "`python -m redistricting_addons.compare_official` (module docstring). Per-state JSON with "
              "`support_by_district` (official district order after alignment) in `site/data/consensus_compare/`."]
    (ROOT / "docs" / "OFFICIAL_VS_CONSENSUS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m redistricting_addons.compare_official",
                                 description=__doc__.split("\n\n")[0])
    ap.add_argument("--states", nargs="*")
    a = ap.parse_args(argv)
    sts = a.states or sorted(p.name[:2] for p in CONS.glob("[A-Z][A-Z].staple.census.json"))
    rows = []
    for st in sts:
        r = compare(st)
        if r:
            rows.append(r)
            print(st, {k: v for k, v in r.items() if k != "support_by_district"}, flush=True)
    if not a.states:
        write_report(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
