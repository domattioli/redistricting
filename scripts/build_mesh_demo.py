#!/usr/bin/env python3
"""Mesh maps of the page site/state/: python scripts/build_mesh_demo.py [ST ...]

For every state with two or more districts and each kind of mesh: the block of every block group, the district of every
block (the first map) and the district of every block group in the finished map. The first seed that ends in one piece with equal people (0.1%) is taken, not the best of several.
The study is docs/mesh-size/result.md. These maps are pictures of the method. Nothing in the study was computed from them.
"""
import base64
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from research.mesh_size import common, elements, fields  # noqa: E402

OUT = ROOT / "site" / "data" / "mesh"
KINDS = {"30c": (30, True)}                                          # blocks per district, and whether blocks stay inside a county


def pack(values, kind):
    return base64.b64encode(np.asarray(values, kind).tobytes()).decode()


def numbers(state, labels):
    s = common.score(state, labels)
    return {"km": round(float(s["border_km"])), "gap": round(float(s["worst_deviation_pct"]), 2),
            "split": int(s["counties_split"]), "whole": bool(s["all_whole"])}


def same_numbers(first, done, state):
    """The finished map with the district numbers that keep the most people where the first map had them."""
    both = np.zeros((state.k, state.k))
    np.add.at(both, (done, first), state.pop)
    old, new = linear_sum_assignment(-both)
    return new[np.argsort(old)][done]


def build(abbr):
    state = common.load(abbr)
    out = {"v": 1, "abbr": abbr, "n": state.n, "k": state.k, "kinds": {}}
    for name, (per_district, county) in KINDS.items():
        h = fields.size_field(state, None, per_district=per_district, g=None)
        for seed in range(20):
            block = elements.build_elements(state, elements.loads(state, h), seed, county_lines=county, least=0.35)
            first = np.asarray(elements.start(state, seed, h, county_lines=county))
            done = np.asarray(common.polish(state, [common.finish(state, first, seed)], [seed])[0]["labels"])
            end = common.score(state, done)
            if end["all_whole"] and end["worst_deviation_pct"] <= 100 * common.TOL + 1e-9:
                break
        else:
            raise RuntimeError(f"{abbr} {name}: no balanced map in 20 tries")
        done = same_numbers(first, done, state)
        of_block = np.zeros(block.max() + 1, int)
        of_block[block] = first
        assert (of_block[block] == first).all(), f"{abbr} {name}: a block lies in two districts"
        out["kinds"][name] = {
            "seed": seed, "blocks": len(of_block), "block": pack(block, "<u2"), "first": of_block.tolist(), "done": pack(done, "u1"),
            "first_numbers": numbers(state, first), "done_numbers": numbers(state, done),
            "moved": round(100 * float(state.pop[first != done].sum() / state.pop.sum()), 1)}
    OUT.mkdir(exist_ok=True)
    (OUT / f"{abbr}.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    return abbr, {k: (v["blocks"], v["done_numbers"], v["moved"]) for k, v in out["kinds"].items()}


def main():
    files = sorted((ROOT / "site" / "data").glob("[A-Z][A-Z].json"), key=lambda p: -p.stat().st_size)
    states = sys.argv[1:] or [p.stem for p in files if json.loads(p.read_text(encoding="utf-8"))["seats"] > 1]
    with ProcessPoolExecutor(4) as pool:
        for abbr, said in pool.map(build, states):
            print(abbr, said, flush=True)


if __name__ == "__main__":
    main()
