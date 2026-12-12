"""State legislative districts: neutral maps and a consensus map for a state senate (pilot, added 2026-12-03).

In short (for people): the same method as the congressional maps, used for a state senate instead. For each pilot
state the computer draws thousands of neutral senate maps (plain, counties whole, ZIP areas, towns, school
districts, rivers & ridges, watersheds), each district within 1% of equal population and in one piece on real Census
borders. Then the STAPLE consensus step merges them into one senate map that they agree on most, with an agreement
score per block group. Five state senates to start: Pennsylvania (50 seats), Michigan (38), Wisconsin (33),
Colorado (35) and North Carolina (50).

For AI agents (detailed):
- ``SENATE``: pilot state -> senate seats (2026). ``job`` mirrors ``batch.job`` for a ``*-census`` scheme but sets
  ``g.k`` to the senate size and drops the congressional plans (solver, official), so ``ensemble.run`` starts both chains from
  ``tree_seed`` plans. Default moves per chain ``max(50000, 2000 x seats)`` (as for congress; the
  chains' agreement is still checked with ``batch.check`` and stored in ``index.json``).
- Output under ``site/data/legislative/senate/``: ``ensembles/<ST><suffix>.json`` (summary, same format as
  ``site/data/ensembles``), ``ensembles/maps/<ST><suffix>.json`` (typical + each chain's final map),
  ``ensembles/index.json``, ``consensus/<ST>.staple.census.json`` (``consensus.consensus`` with ``k``, ``maps``,
  ``out_dir``). Suffixes are ``batch.ALL_VARIANTS`` ones, so file names match the congressional ones.
- ``python -m redistricting_addons.legislative [--states PA MI] [--workers N] [--steps N] [--consensus-only]``.
  Resumable: a scheme whose summary file exists is skipped unless ``--redo``. Below-normal process priority.
- Audit: ``audit_maps.py`` checks these maps against the senate size (``legislative_files``).
- Added 2026-12-04, all states and state houses: ``SEATS[chamber][st]`` (districts; ``NESTED_HOUSE`` states have
  multi-member house districts equal to the senate ones, so no house maps). ``--chamber house|senate --all``. Before
  drawing, ``plan_tols`` tries 1% then 5% (``TOLS``): a tree-seeded start plus 500 ReCom moves must work; the result
  is kept in ``site/data/legislative/chambers.json`` (``tol`` null = block groups too coarse, skipped: needs Census
  blocks). Samples every ``every_for(k)`` = max(10, k // 5) moves. Files store ``tol``; the consensus repair aims at
  0.9 x tol (``consensus(..., tol=)``). Output folders per chamber: ``site/data/legislative/<chamber>/``.
- Existing modules are unchanged apart from added optional arguments (``consensus.consensus``/``inputs``).
"""
from __future__ import annotations

import argparse
import json
import os  # added 2026-12-12 (checkpoints)
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np

from .ensemble import ROOT, load_state, run

SENATE = {"PA": 50, "MI": 38, "WI": 33, "CO": 35, "NC": 50}
BASE = ROOT / "site" / "data" / "legislative" / "senate"
ENS = BASE / "ensembles"
MAPS = ENS / "maps"
CONS = BASE / "consensus"
SCHEMES = ["plain-census", "county20-census", "zip20-census", "town20-census", "school20-census",
           "nature20-census", "huc20-census"]
# added 2026-12-04 (the owner: "move from a pilot to all states", houses too): districts per chamber (NCSL 2024 seat
# counts; WV senate 17 two-seat districts). Chambers with multi-member house districts that are the senate districts
# (AZ, ID, MD, NJ, ND, SD, WA) have no house entry; Nebraska is unicameral. VT's senate (16 multi-member districts)
# is drawn as 30 single-member districts. SENATE above stays the pilot list.
SEATS = {
    "senate": dict(AL=35, AK=20, AZ=30, AR=35, CA=40, CO=35, CT=36, DE=21, FL=40, GA=56, HI=25, ID=35, IL=59, IN=50,
                   IA=50, KS=40, KY=38, LA=39, ME=35, MD=47, MA=40, MI=38, MN=67, MS=52, MO=34, MT=50, NE=49, NV=21,
                   NH=24, NJ=40, NM=42, NY=63, NC=50, ND=47, OH=33, OK=48, OR=30, PA=50, RI=38, SC=46, SD=35, TN=33,
                   TX=31, UT=29, VT=30, VA=40, WA=49, WV=17, WI=33, WY=31),
    "house": dict(AL=105, AK=40, AR=100, CA=80, CO=65, CT=151, DE=41, FL=120, GA=180, HI=51, IL=118, IN=100, IA=100,
                  KS=125, KY=100, LA=105, ME=151, MA=160, MI=110, MN=134, MS=122, MO=163, MT=100, NV=42, NH=400,
                  NM=70, NY=150, NC=120, OH=99, OK=101, OR=60, PA=203, RI=75, SC=124, TN=99, TX=150, UT=75, VT=150,
                  VA=100, WV=100, WI=99, WY=62),
}
NESTED_HOUSE = ("AZ", "ID", "MD", "NJ", "ND", "SD", "WA")
# added 2026-12-09 (the owner: some houses are "half districts"): house districts drawn inside each senate district, by
# law: AK Const. VI 6, IL Const. IV 2, IA Code 42.4, MN Const. IV 3, MT Const. V 14, OH Const. XI 4, OR Const. IV 7,
# WI Const. IV 5 (NV and WY nest by practice only, the owner: "only split on states that require it"). A free map ignores
# that rule, so --all skips them for the house unless --free-nested; their house maps come from splitting senate maps.
NESTED_SPLIT = dict(AK=2, IL=2, IA=2, MN=2, MT=2, OR=2, OH=3, WI=3)
TOLS = (0.01, 0.05)  # tried in order: 1% like Congress, else 5% (the usual allowance for state legislatures)
PLAN = ROOT / "site" / "data" / "legislative" / "chambers.json"


def seats(st, chamber="senate"):
    return SEATS[chamber][st] if chamber != "senate" or st not in SENATE else SENATE[st]


def dirs(chamber="senate"):
    """(ensembles, stored maps, consensus) folders of a chamber."""
    base = ROOT / "site" / "data" / "legislative" / chamber
    return base / "ensembles", base / "ensembles" / "maps", base / "consensus"


def every_for(k):
    """Keep one sample every max(10, k // 5) moves: chain statistics cost grows with k, samples stay plenty."""
    return max(10, k // 5)


def find_tol(args):
    """First tolerance in TOLS at which a balanced starting plan can be built and 500 ReCom moves run, else None."""
    st, chamber = args
    try:
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass
    from .ensemble import recom_chain, tree_seed
    g = load_state(ROOT / "site" / "data" / f"{st}.json", graph="census")
    k = seats(st, chamber)
    for tol in TOLS:
        try:
            lab = tree_seed(g, k, tol, 0)
            for lab in recom_chain(g, lab, k, 500, tol, 1.0, 1):
                pass
            return st, chamber, {"districts": k, "tol": tol, "units_per_district": round(g.n / k, 1)}
        except Exception:  # noqa: BLE001
            continue
    return st, chamber, {"districts": k, "tol": None, "units_per_district": round(g.n / k, 1),
                         "why": "block groups too coarse even at 5%; needs Census blocks"}


def plan_tols(chamber, states, workers=4):
    """Fill site/data/legislative/chambers.json for these states (kept between runs)."""
    plan = json.loads(PLAN.read_text(encoding="utf-8")) if PLAN.exists() else {}
    todo = [(st, chamber) for st in states if st not in plan.get(chamber, {})]
    if todo:
        with ProcessPoolExecutor(workers) as ex:
            for st, ch, r in ex.map(find_tol, todo):
                plan.setdefault(ch, {})[st] = r
                print(ch, st, json.dumps(r), flush=True)
        PLAN.parent.mkdir(parents=True, exist_ok=True)
        PLAN.write_text(json.dumps({c: dict(sorted(v.items())) for c, v in sorted(plan.items())}, indent=1),
                        encoding="utf-8")
    return plan[chamber]


def default_steps(k):
    return max(50000, 3000 * k)


def out_name(st, variant):
    from .batch import ALL_VARIANTS
    return f"{st}{ALL_VARIANTS[variant][1]}.json"


def job(st, variant, steps, seed=0, burn=2000, every=10, tol=0.01, chamber="senate"):
    try:
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass
    from .batch import ALL_VARIANTS, CENSUS_OF, GEO_VARIANTS, ZIP_VARIANTS, check
    t0 = time.time()
    base = CENSUS_OF.get(variant, variant)
    g = load_state(ROOT / "site" / "data" / f"{st}.json", graph="census")
    g.k = seats(st, chamber)
    ENS, MAPS, _ = dirs(chamber)
    g.plans = {}  # the congressional plans (solver, official) have the wrong number of districts
    if base in ZIP_VARIANTS:
        z = json.loads((ROOT / "site" / "data" / "sci" / "zcta" / f"{st}.json").read_text(encoding="utf-8"))
        g.zcta = np.asarray(z["bg_zcta"], dtype="int64")
    if base in GEO_VARIANTS:
        from .geo_layers import attach
        attach(g, st, GEO_VARIANTS[base][2])
    from .race import attach as race_attach  # added 2026-12-11: race measured only, never a rule
    race_attach(g, st)
    # added 2026-12-12: with REDISTRICTING_CHECKPOINTS=1, save every 30 minutes and resume after a restart (same
    # moves and output as without; the folder is deleted once the result files are written)
    ck = None
    if os.environ.get("REDISTRICTING_CHECKPOINTS") == "1":
        from .cenpop import cache_dir
        ck = cache_dir() / "checkpoints" / f"{chamber}.{st}.{variant}.{steps}.{seed}.{tol}"
    res = run(g, g.k, steps, burn, every, tol, ALL_VARIANTS[variant][0], seed, chains=2, log=None, keep_maps=True,
              **({"checkpoint": ck} if ck else {}))
    maps = res.pop("maps")
    res["chamber"], res["districts"], res["tol"] = chamber, g.k, tol
    MAPS.mkdir(parents=True, exist_ok=True)
    (MAPS / out_name(st, variant)).write_text(json.dumps({"abbr": st, "variant": variant, "chamber": chamber,
                                                          "districts": g.k, "tol": tol, **maps}, separators=(",", ":")),
                                              encoding="utf-8")
    (ENS / out_name(st, variant)).write_text(json.dumps(res, separators=(",", ":")), encoding="utf-8")
    if ck is not None:  # added 2026-12-12, see above
        import shutil
        shutil.rmtree(ck, ignore_errors=True)
    ok, tv, sh = check(res, 0.10, 0.01)
    return st, variant, {"passed": ok, "seats_tv": tv, "share_diff": sh, "moves_per_chain": steps,
                         "seconds": round(time.time() - t0)}


def cons_job(st, chamber="senate", tol=0.01):
    try:
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass
    from .consensus import consensus
    _, maps, cons = dirs(chamber)
    try:
        return st, consensus(st, k=seats(st, chamber), maps=maps, out_dir=cons, tol=tol)
    except Exception as e:  # noqa: BLE001
        return st, {"error": repr(e)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m redistricting_addons.legislative", description=__doc__.split("\n\n")[0])
    ap.add_argument("--chamber", default="senate", choices=list(SEATS), help="added 2026-12-04")
    ap.add_argument("--states", nargs="*", help="default: the pilot states for senate, every state with that chamber "
                                                  "when --all")
    ap.add_argument("--all", action="store_true", help="added 2026-12-04: every state that has the chamber")
    ap.add_argument("--schemes", nargs="*", default=SCHEMES, choices=SCHEMES)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--steps", type=int, help="moves per chain (default max(50000, 3000 x seats))")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--redo", action="store_true")
    ap.add_argument("--consensus-only", action="store_true")
    # added 2026-12-04: redo only the schemes whose two chains disagreed, with longer chains
    ap.add_argument("--failed", action="store_true", help="redo only schemes that failed the two-chain check")
    ap.add_argument("--longer", type=float, default=1.0, help="multiply the default moves per chain (with --failed)")
    ap.add_argument("--free-nested", action="store_true",
                    help="added 2026-12-09: with --all, also draw free house maps for the NESTED_SPLIT states")
    a = ap.parse_args(argv)
    if not a.states:
        a.states = sorted(SEATS[a.chamber]) if a.all or a.chamber != "senate" else list(SENATE)
    if a.chamber == "house" and a.all and not a.free_nested:  # added 2026-12-09, see NESTED_SPLIT
        a.states = [st for st in a.states if st not in NESTED_SPLIT]
    plan = plan_tols(a.chamber, a.states, a.workers)
    tol_of = {st: plan[st]["tol"] for st in a.states}
    skipped = [st for st in a.states if tol_of[st] is None]
    if skipped:
        print("skipped (too coarse):", " ".join(skipped), flush=True)
    a.states = [st for st in a.states if tol_of[st] is not None]
    ENS, _, _ = dirs(a.chamber)
    ENS.mkdir(parents=True, exist_ok=True)
    idx_p = ENS / "index.json"
    idx = json.loads(idx_p.read_text(encoding="utf-8")) if idx_p.exists() else {}
    if a.failed:
        bad = [(st, v) for st in a.states for v in a.schemes if not idx.get(st, {}).get(v, {}).get("passed", True)]
        a.states = sorted({st for st, _ in bad}, key=lambda s: a.states.index(s))
        a.schemes = sorted({v for _, v in bad}, key=SCHEMES.index)
        a.redo = True
    if not a.consensus_only:
        todo = [(st, v) for st in a.states for v in a.schemes if a.redo or not (ENS / out_name(st, v)).exists()]
        if a.failed:
            todo = [x for x in todo if x in bad]
        todo.sort(key=lambda x: -seats(x[0], a.chamber))
        with ProcessPoolExecutor(a.workers) as ex:
            futs = {ex.submit(job, st, v, a.steps or int(default_steps(seats(st, a.chamber)) * a.longer), a.seed,
                              2000, 10 if st in SENATE and a.chamber == "senate" else every_for(seats(st, a.chamber)),
                              tol_of[st], a.chamber): (st, v)
                    for st, v in todo}
            for f in as_completed(futs):
                st, v = futs[f]
                try:
                    _, _, r = f.result()
                except Exception as e:  # noqa: BLE001
                    print(st, v, "error", repr(e), flush=True)
                    continue
                idx.setdefault(st, {})[v] = {"file": out_name(st, v), **r}
                idx_p.write_text(json.dumps(dict(sorted(idx.items())), indent=1), encoding="utf-8")
                print(st, v, json.dumps(r), flush=True)
    with ProcessPoolExecutor(min(a.workers, len(a.states))) as ex:
        for st, r in ex.map(cons_job, a.states, [a.chamber] * len(a.states), [tol_of[st] for st in a.states]):
            print(st, "consensus", json.dumps(r), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
