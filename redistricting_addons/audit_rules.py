"""Check stored maps against each state's own rules, not one global tolerance (added 2026-12-18).

In short (for people): ``audit_maps.py`` checks that every map is in one piece per district and within the tolerance it
was drawn to. This audit asks the legal question instead: does the map meet the population rule of the state it is
for? Congressional maps must be equal to within about one person, which block-group maps never reach; they pass only
when a block-level version exists (``blocks_consensus.py``). Legislative maps are checked against the state's numbers
(for example Iowa's 1% mean deviation and 5% range, Ohio's +/-5%, Montana's +/-1%) and the federal 10% range. Every
state's other rules (county splits, compactness, partisan and race rules) are listed as "not checked yet" so nobody
mistakes a pass here for full compliance. Writes docs/RULES_AUDIT.md and site/data/rules/audit.json.

For AI agents (detailed):
- Rules: ``state_rules.rules(st)``. Maps: congressional ``site/data/consensus/<ST>.staple.census.json`` and
  ``site/data/plans/<ST>.{official,solver}.census.json``; legislative ``site/data/legislative/<ch>/consensus/*.json``.
  ``--ensembles`` adds every stored ensemble map (typical and final) too.
- Population per district from ``load_state(graph="census")`` block-group populations; deviations in % of ideal:
  ``max_abs_pct``, ``range_pct`` (max - min), ``mean_abs_pct``. Congress: ``range_persons`` from block groups, then the
  block-level file ``site/data/blocks/<ST>.<plan>.json`` (``after.range_persons``) if present.
- Verdicts per map: ``federal`` (congress: block-level range <= 1 person; legislature: range < 10%) and ``state``
  (each numeric state limit; "law"/"rule" limits decide pass/fail, "guideline"/"practice" limits are reported as
  warnings). ``python -m redistricting_addons.audit_rules [--ensembles]``; exit 0 always (it is a report).
"""
from __future__ import annotations

import argparse
import json
from collections import Counter

import numpy as np

from .ensemble import ROOT, load_state
from .state_rules import RULES, rules

DATA = ROOT / "site" / "data"
HARD = ("law", "rule")


def _maps(ensembles=False):
    for st in sorted(RULES):
        for name in ("consensus/{st}.staple.census.json", "plans/{st}.official.census.json", "plans/{st}.solver.census.json"):
            p = DATA / name.format(st=st)
            if p.exists():
                plan = {"consensus": "consensus", "plans": p.name.split(".")[1]}[name.split("/")[0]]
                yield st, "congress", plan, p, None
        for ch in ("senate", "house"):
            for p in sorted((DATA / "legislative" / ch / "consensus").glob(f"{st}.*.json")):
                yield st, ch, p.name.split(".")[1], p, None
            if ensembles:
                for p in sorted((DATA / "legislative" / ch / "ensembles" / "maps").glob(f"{st}.*.json")):
                    yield st, ch, p.name[3:-5], p, "ensemble"
        if ensembles:
            for p in sorted((DATA / "ensembles" / "maps").glob(f"{st}.*.json")):
                yield st, "congress", p.name[3:-5], p, "ensemble"


def _labels(p, kind):
    d = json.loads(p.read_text(encoding="utf-8"))
    if kind == "ensemble":
        yield "typical", d["typical"], d.get("districts")
        for i, f in enumerate(d.get("final", []), 1):
            yield f"final {i}", f, d.get("districts")
    else:
        yield "map", d["labels"], d.get("districts")


def deviations(pop, lab, k):
    dp = np.bincount(lab, weights=pop, minlength=k)
    ideal = pop.sum() / k
    rel = dp / ideal - 1
    return {"max_abs_pct": round(float(np.max(np.abs(rel))) * 100, 3), "range_pct": round(float(rel.max() - rel.min()) * 100, 3),
            "mean_abs_pct": round(float(np.mean(np.abs(rel))) * 100, 3), "range_persons": int(round(dp.max() - dp.min()))}


def check_limits(dev, lim, chamber):
    """List of (limit name, value, allowed, hard) that the map breaks."""
    out = []
    for key, val in (("max_abs_pct", dev["max_abs_pct"]), ("max_range_pct", dev["range_pct"]), ("mean_abs_pct", dev["mean_abs_pct"])):
        allowed = lim.get(key)
        if key == "max_abs_pct" and chamber == "senate" and "senate_max_abs_pct" in lim:
            allowed = lim["senate_max_abs_pct"]
        if allowed is not None and val > allowed + 1e-9:
            out.append((key, val, allowed, lim.get("binding") in HARD))
    return out


def audit(ensembles=False):
    graphs, res = {}, []
    for st, chamber, plan, p, kind in _maps(ensembles):
        if st not in graphs:
            graphs[st] = load_state(DATA / f"{st}.json", graph="census", sci=False)
        g, r = graphs[st], rules(st)
        for which, lab, k in _labels(p, kind):
            lab = np.asarray(lab, np.int64)
            k = int(k or (lab.max() + 1))
            dev = deviations(g.pop, lab, k)
            row = {"st": st, "chamber": chamber, "plan": plan, "map": which, "districts": k, **dev}
            if chamber == "congress":
                b = DATA / "blocks" / f"{st}.{plan}.json"
                blk = json.loads(b.read_text(encoding="utf-8"))["after"]["range_persons"] if b.exists() else None
                row["block_range_persons"] = blk
                row["federal_ok"] = blk is not None and blk <= r["congress_target_range_persons"]
                row["state_breaks"] = []
            else:
                row["federal_ok"] = dev["range_pct"] < 10
                row["state_breaks"] = [{"limit": a, "value": v, "allowed": al, "binding": "hard" if h else "soft"}
                                       for a, v, al, h in check_limits(dev, r["legislative_limits"], chamber)]
            row["state_ok"] = not any(b["binding"] == "hard" for b in row["state_breaks"])
            res.append(row)
    return res


def report(res):
    OUT = DATA / "rules" / "audit.json"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=0), encoding="utf-8")
    cong = [r for r in res if r["chamber"] == "congress" and r["map"] in ("map", "typical")]
    leg = [r for r in res if r["chamber"] != "congress"]
    c_ok = sum(r["federal_ok"] for r in cong)
    l_fed = [r for r in leg if not r["federal_ok"]]
    l_hard = [r for r in leg if not r["state_ok"]]
    l_soft = [r for r in leg if r["state_ok"] and r["state_breaks"]]
    lines = ["# Rules audit: stored maps against each state's own population rules", "",
             "## In short (for people)", "",
             f"- **Congress:** {c_ok} of {len(cong)} congressional maps meet the federal standard of districts equal to within "
             "about one person. Maps drawn on block groups cannot get closer than a few hundred to a few thousand people, so "
             "a map passes only once a block-level version exists (`python -m redistricting_addons.blocks_consensus`).",
             f"- **Legislatures:** {len(leg)} maps checked. {len(l_fed)} break the federal 10% range presumption; "
             f"{len(l_hard)} break a binding state number; {len(l_soft)} more break only a state guideline.",
             "- **Only population is checked here.** County-split rules, compactness, nesting, partisan and race rules are "
             "listed per state in `site/data/rules/state_rules.json` and are not checked yet. A pass here is not compliance.",
             "- Rules come from `docs/StateRules2032.md` (drafted by Claude, open to critique, not legal advice).", "",
             "---", "", "## For AI agents (detailed)", "",
             "`python -m redistricting_addons.audit_rules [--ensembles]` (module docstring). Full rows: `site/data/rules/audit.json`.",
             "", "### Legislative maps breaking a state or federal number", "",
             "| State | Chamber | Plan | Map | Max abs % | Range % | Mean abs % | Breaks |", "| --- | --- | --- | --- | --: | --: | --: | --- |"]
    for r in sorted({id(r): r for r in l_fed + l_hard + l_soft}.values(), key=lambda r: (r["st"], r["chamber"], r["plan"], r["map"])):
        br = "; ".join(f"{b['limit']} {b['value']} > {b['allowed']} ({b['binding']})" for b in r["state_breaks"])
        if not r["federal_ok"]:
            br = ("federal range >= 10%; " + br).strip("; ")
        lines.append(f"| {r['st']} | {r['chamber']} | {r['plan']} | {r['map']} | {r['max_abs_pct']} | {r['range_pct']} | "
                     f"{r['mean_abs_pct']} | {br} |")
    lines += ["", "### Congressional maps", "", "| State | Plan | Block-group range (persons) | Block-level range | Federal |",
              "| --- | --- | --: | --: | --- |"]
    for r in sorted(cong, key=lambda r: (r["st"], r["plan"])):
        lines.append(f"| {r['st']} | {r['plan']} | {r['range_persons']} | {'' if r['block_range_persons'] is None else r['block_range_persons']} | "
                     f"{'pass' if r['federal_ok'] else 'not yet'} |")
    (ROOT / "docs" / "RULES_AUDIT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"congress_ok": c_ok, "congress": len(cong), "leg": len(leg), "leg_federal_fail": len(l_fed),
            "leg_state_hard": len(l_hard), "leg_state_soft": len(l_soft)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m redistricting_addons.audit_rules", description=__doc__.split("\n\n")[0])
    ap.add_argument("--ensembles", action="store_true", help="also check every stored ensemble map")
    a = ap.parse_args(argv)
    s = report(audit(a.ensembles))
    print(json.dumps(s))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
