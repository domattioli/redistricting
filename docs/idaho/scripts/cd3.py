"""Idaho with 3 congressional districts (hypothetical), for the explainer doc (added 2026-12-08).

Same as legislative.job / consensus, but k = 3 and every output in idaho_explainer/cd3/ (nothing in site/data).
Run from the redistricting repo with PYTHONPATH=. ; one variant at a time, below-normal priority.
"""
import ctypes
import json
import sys
import time
from pathlib import Path

import numpy as np

from redistricting_addons.batch import ALL_VARIANTS, CENSUS_OF, GEO_VARIANTS, ZIP_VARIANTS, check
from redistricting_addons.ensemble import ROOT, load_state, run

HERE = Path(__file__).resolve().parent / "cd3"
ENS, MAPS = HERE / "ensembles", HERE / "ensembles" / "maps"
VARIANTS = ["plain-census", "county20-census", "town20-census", "school20-census", "zip20-census",
            "huc20-census", "nature20-census"]
K, STEPS, ST = 3, 50000, "ID"


def job(variant, seed=0):
    t0 = time.time()
    base = CENSUS_OF.get(variant, variant)
    g = load_state(ROOT / "site" / "data" / f"{ST}.json", graph="census")
    g.k, g.plans = K, {}
    if base in ZIP_VARIANTS:
        z = json.loads((ROOT / "site" / "data" / "sci" / "zcta" / f"{ST}.json").read_text(encoding="utf-8"))
        g.zcta = np.asarray(z["bg_zcta"], dtype="int64")
    if base in GEO_VARIANTS:
        from redistricting_addons.geo_layers import attach
        attach(g, ST, GEO_VARIANTS[base][2])
    res = run(g, K, STEPS, 2000, 10, 0.01, ALL_VARIANTS[variant][0], seed, chains=2, log=None, keep_maps=True)
    maps = res.pop("maps")
    name = f"{ST}{ALL_VARIANTS[variant][1]}.json"
    MAPS.mkdir(parents=True, exist_ok=True)
    (MAPS / name).write_text(json.dumps({"abbr": ST, "variant": variant, "districts": K, **maps},
                                        separators=(",", ":")), encoding="utf-8")
    (ENS / name).write_text(json.dumps(res, separators=(",", ":")), encoding="utf-8")
    ok, tv, sh = check(res, 0.10, 0.01)
    print(variant, {"passed": ok, "seats_tv": tv, "share_diff": sh, "seconds": round(time.time() - t0)}, flush=True)


if __name__ == "__main__":
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    for v in sys.argv[1:] or VARIANTS:
        if not (ENS / f"{ST}{ALL_VARIANTS[v][1]}.json").exists():
            job(v)
    from redistricting_addons.consensus import consensus
    (HERE / "consensus").mkdir(parents=True, exist_ok=True)
    c = consensus(ST, k=K, maps=MAPS, out_dir=HERE / "consensus", tol=0.01)
    print("consensus", {k: v for k, v in c.items() if k not in ("labels", "agree", "inputs")}, flush=True)
