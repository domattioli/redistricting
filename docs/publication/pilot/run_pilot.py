"""Pilot: does the choice of neighbour graph move a neutral districting baseline? (see ../pilot-plan.md)

    python docs/publication/pilot/run_pilot.py graphs            # build the neighbour graphs, no sampling
    python docs/publication/pilot/run_pilot.py run --jobs 2      # sample every state, arm and chain (resumable)
    python docs/publication/pilot/run_pilot.py report            # tests and tables: results.json, results.md

Needs numpy, scipy and a C compiler (gcc or cc). Downloads official Census files once into the cache folder and checks
their sha256. Seeds are fixed, so a second run gives the same results.json. The sampler never sees votes: they are
only counted on plans it has already produced.
"""
from __future__ import annotations

import argparse
import csv
import ctypes
import hashlib
import io
import itertools
import json
import math
import os
import struct
import subprocess
import time
import urllib.request
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import sparse, stats as st_
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CACHE = Path(os.environ.get("PILOT_CACHE") or Path.home() / ".cache" / "redistricting" / "pilot")

# ---- fixed by the plan ----------------------------------------------------------------------------------------------
GROUPS = {"water": ["MI", "NC", "WA", "WI"], "reported": ["OR", "NJ", "MD"], "inland": ["CO", "MO", "TN"]}
STATES = [s for g in GROUPS.values() for s in g]
ARMS = {
    "border": "land borders in the cartographic boundary file, plus the fewest links that join islands (reference)",
    "again": "the reference again, with units in shuffled order and new seeds (a check that must show nothing)",
    "tiger": "borders in the TIGER/Line file, which runs out into the water, plus the fewest links for islands",
    "corner": "the reference plus pairs of units that touch only at a corner",
    "centres": "the site's triangulation of block-group centres",
    "county": "the reference, with county-internal edges favoured 20 to 1 (a rule change known to matter)",
}
CHOICES = ["tiger", "corner", "centres"]
CHAINS = 8
MOVES, BURN, KEEP = 12000, 2000, 10
TOLERANCE = 0.01
ELECTIONS = ["pres2020", "pres2016", "pres2024"]  # the first one is the primary outcome
MATERIAL = 0.10  # Kolmogorov-Smirnov distance between two seat distributions
ALPHA = 0.05
QUIET = 0.05     # the repeated reference must stay below this
RHAT = 1.05

# ---- public files ---------------------------------------------------------------------------------------------------
CENPOP = ("https://www2.census.gov/geo/docs/reference/cenpop2020/blkgrp/CenPop2020_Mean_BG.txt",
          "e4a7ebbf07a8a8d846cea9d2daeb600dea50b1ec2d7703909e40d45c013cd63a")
CARTO = ("https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_bg_500k.zip",
         "318e550249833310f32b4752961f3f557d19db5fb199aa9b4316b548dd5fee46")
TIGER = "https://www2.census.gov/geo/tiger/TIGER2020/BG/tl_2020_{fips}_bg.zip"
TIGER_SHA = {
    "MI": "5a12b8138c59f45fd836cb1119990f6f2c8910497b31def30639224fc0020e26",
    "NC": "179f5fa5af9299755914236a0220cc1c2d0b00e9266f594ae83640f6b240608d",
    "WA": "beb540635bd434ba3981e319d3b1971e606357d1397177fa00e2c596d9a29b3f",
    "WI": "d030d6926abbebd8d0fbf21e8732d2cbfa5386485c4d7e08a7a14e61bd6e0465",
    "OR": "48cf89b7dadf72b58fb7909b8029c7f58ffcae0b27c4f25244729a5e1cdef120",
    "NJ": "3ad3eaaaef92526ec7f34cc31512cb82c4e2848571bf003438ee7a71235ebf5c",
    "MD": "bf3f382aa58e0b402524c7e395653767874a0706e233184e2953761b01ac966b",
    "CO": "2af4939c5813b1ac7dadebc10ed0be16810c7bcbe8a5b264eabe24daf8973d63",
    "MO": "8526cf4098d4dee77d862b658f2348006e5d7a36f8de3f7589a3aa47950dfe67",
    "TN": "ef0b76c1898c9d1fbf012453d2e6b463c579fb45d358129c390ef4c385783425",
}


def fetch(url: str, sha: str | None) -> Path:
    dest = CACHE / url.rsplit("/", 1)[1]
    if not dest.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "python"}), timeout=900) as r:
            part = dest.with_suffix(".part")
            part.write_bytes(r.read())
        part.replace(dest)
    got = hashlib.sha256(dest.read_bytes()).hexdigest()
    if sha and got != sha:
        raise RuntimeError(f"{dest.name}: sha256 is {got}, expected {sha}")
    if not sha:
        print(f"{dest.name}: sha256 {got} (not pinned)")
    return dest


def polygons(zip_path: Path, fips: str) -> dict[str, list[np.ndarray]]:
    """Rings (lon, lat) of every block group of one state in a zipped shapefile, by GEOID."""
    with zipfile.ZipFile(zip_path) as z:
        stem = next(n[:-4] for n in z.namelist() if n.endswith(".shp"))
        dbf, shp, shx = (z.read(stem + e) for e in (".dbf", ".shp", ".shx"))
    nrec, hlen, rlen = struct.unpack("<IHH", dbf[4:12])
    cols, off, pos = {}, 1, 32
    while dbf[pos] != 0x0D:
        cols[dbf[pos:pos + 11].split(b"\0")[0].decode()] = (off, dbf[pos + 16])
        off += dbf[pos + 16]
        pos += 32
    o, size = cols["GEOID"]
    index = np.frombuffer(shx, ">i4", offset=100).reshape(-1, 2)[:, 0].astype(np.int64) * 2 + 8
    out = {}
    for i in range(nrec):
        geoid = dbf[hlen + i * rlen + o:hlen + i * rlen + o + size].decode().strip()
        if not geoid.startswith(fips):
            continue
        at = int(index[i])
        if struct.unpack("<i", shp[at:at + 4])[0] == 0:
            continue
        parts, npts = struct.unpack("<ii", shp[at + 36:at + 44])
        first = list(np.frombuffer(shp, "<i4", parts, at + 44)) + [npts]
        pts = np.frombuffer(shp, "<f8", 2 * npts, at + 44 + 4 * parts).reshape(npts, 2)
        out[geoid] = [pts[first[j]:first[j + 1]] for j in range(parts)]
    return out


def touching(polys: dict[int, list[np.ndarray]], corners: bool) -> set[tuple[int, int]]:
    """Pairs of units that share a stretch of border or, with ``corners``, at least one border point.

    Both Census files draw a shared border with the same points on both sides, so equal coordinates are enough.
    """
    keys, owner = [], []
    for u, rings in polys.items():
        for ring in rings:
            q = np.round(ring * 1e7).astype(np.int64)
            p = (q[:, 0] + 2_000_000_000) * 4_000_000_000 + (q[:, 1] + 2_000_000_000)
            if corners:
                keys.append(p)
                owner.append(np.full(len(p), u))
            else:
                a, b = np.minimum(p[:-1], p[1:]), np.maximum(p[:-1], p[1:])
                keys.append(np.column_stack([a, b])[a != b])
                owner.append(np.full(int((a != b).sum()), u))
    k, own = np.concatenate(keys), np.concatenate(owner)
    k = k.reshape(len(k), -1)
    order = np.lexsort([own] + [k[:, c] for c in range(k.shape[1])])
    k, own = k[order], own[order]
    start = np.flatnonzero(np.r_[True, np.any(k[1:] != k[:-1], axis=1)])
    out = set()
    for s, e in zip(start, np.r_[start[1:], len(own)]):
        if e - s > 1:
            out.update(itertools.combinations(sorted(set(own[s:e].tolist())), 2))
    return out


def join_islands(n: int, edges: set[tuple[int, int]], xy: np.ndarray) -> set[tuple[int, int]]:
    """Link the smallest separate piece to its nearest unit outside, again and again, until one piece is left."""
    links: set[tuple[int, int]] = set()
    while True:
        e = np.array(sorted(edges | links))
        count, comp = connected_components(
            sparse.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)), directed=False)
        if count == 1:
            return links
        small = int(np.argmin(np.bincount(comp)))
        inside, outside = np.flatnonzero(comp == small), np.flatnonzero(comp != small)
        d, j = cKDTree(xy[outside]).query(xy[inside])
        i = int(np.argmin(d))
        links.add(tuple(sorted((int(inside[i]), int(outside[j[i]])))))


def site(st: str) -> dict:
    return json.loads((ROOT / "site" / "data" / f"{st}.json").read_text(encoding="utf-8"))


def build_graphs(st: str) -> dict:
    """Edge sets of the four neighbour graphs of one state (site unit numbers, i < j)."""
    saved = CACHE / f"{st}.graphs.json"
    if saved.exists():
        return json.loads(saved.read_text())
    d = site(st)
    rows = [r for r in csv.reader(io.StringIO(fetch(*CENPOP).read_text(encoding="utf-8-sig"))) if r[0] == d["fips"]]
    if [int(r[4]) for r in rows] != d["pop"]:
        raise RuntimeError(f"{st}: the site's units are not in the order of the Census file")
    unit = {"".join(r[:4]): i for i, r in enumerate(rows)}
    xy = np.column_stack([d["x"], d["y"]])
    carto = {unit[g]: p for g, p in polygons(fetch(*CARTO), d["fips"]).items() if g in unit}
    tiger = {unit[g]: p for g, p in polygons(
        fetch(TIGER.format(fips=d["fips"]), TIGER_SHA.get(st)), d["fips"]).items() if g in unit}
    land = touching(carto, corners=False)
    links = join_islands(d["n"], land, xy)
    legal = touching(tiger, corners=False)
    flat = d["edges"] + d["bridges"]
    out = {
        "border": land | links,
        "corner": land | links | touching(carto, corners=True),
        "tiger": legal | join_islands(d["n"], legal, xy),
        "centres": {tuple(sorted(p)) for p in zip(flat[::2], flat[1::2])},
    }
    out = {k: sorted([int(a), int(b)] for a, b in v) for k, v in out.items()}
    out["island_links"] = sorted([int(a), int(b)] for a, b in links)
    saved.write_text(json.dumps(out))
    return out


# ---- sampling -------------------------------------------------------------------------------------------------------

def library() -> ctypes.CDLL:
    src = HERE / "recom.c"
    lib = CACHE / f"recom-{hashlib.sha256(src.read_bytes()).hexdigest()[:12]}.so"
    if not lib.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        tmp = lib.with_suffix(f".{os.getpid()}")
        subprocess.run([os.environ.get("CC", "cc"), "-O2", "-ffp-contract=off", "-shared", "-fPIC", "-o", str(tmp),
                        str(src)], check=True)
        tmp.replace(lib)
    dll = ctypes.CDLL(str(lib))
    dll.run_chain.restype = ctypes.c_long
    return dll


def sample(edges, pop, districts, *, weight=None, votes=None, county=None, reference=None, moves=MOVES, burn=BURN,
           keep=KEEP, tol=TOLERANCE, seed=1):
    """One chain. Returns (shares per district, seats per election, plan statistics, last plan)."""
    e = np.asarray(edges, np.int32)
    ref = np.asarray(reference if reference is not None else edges, np.int32)
    pop = np.asarray(pop, float)
    n = len(pop)
    votes = votes or [(np.ones(n), np.zeros(n))]
    county = np.zeros(n, np.int32) if county is None else np.asarray(county, np.int32)
    va, vb = (np.concatenate([np.asarray(v[i], float) for v in votes]) for i in (0, 1))
    w = np.ones(len(e)) if weight is None else np.asarray(weight, float)
    rows = (moves - burn) // keep
    shares, seats = np.zeros((rows, districts)), np.zeros((rows, len(votes)), np.int32)
    stats, plan = np.zeros((rows, 4)), np.zeros(n, np.int32)
    cols = [np.ascontiguousarray(x) for x in (e[:, 0], e[:, 1], ref[:, 0], ref[:, 1])]
    p = [c.ctypes.data_as(ctypes.c_void_p) for c in cols]
    q = [a.ctypes.data_as(ctypes.c_void_p) for a in (w, pop, va, vb, county, shares, seats, stats, plan)]
    C, L = ctypes.c_int, ctypes.c_long
    used = library().run_chain(C(n), C(len(e)), p[0], p[1], q[0], q[1], C(districts), ctypes.c_double(tol), L(moves),
                               L(burn), L(keep), ctypes.c_uint64(seed), C(len(votes)), q[2], q[3],
                               C(int(county.max()) + 1), q[4], C(len(ref)), p[2], p[3], *q[5:])
    if used < 0:
        raise RuntimeError(f"the chain stopped with code {used}")
    return shares, seats, stats, plan


def seed_for(st: str, arm: str, chain: int) -> int:
    return int.from_bytes(hashlib.sha256(f"{st}/{arm}/{chain}".encode()).digest()[:8], "little")


def one_chain(job):
    st, arm, chain, moves = job
    saved = CACHE / f"{st}.{arm}.{chain}.{moves}.npz"
    if saved.exists():
        return job, 0.0
    began = time.time()
    d, g = site(st), build_graphs(st)
    ref = np.array(g["border"])
    pop, county = np.array(d["pop"], float), np.array(d["cty"])
    votes = [(np.array(d["elections"][e]["d"], float), np.array(d["elections"][e]["r"], float)) for e in ELECTIONS]
    edges = np.array(g["border" if arm in ("again", "county") else arm])
    seed = seed_for(st, arm, chain)
    if arm == "again":  # renumber the units, so that nothing but the plans can agree
        perm = np.random.default_rng(seed).permutation(len(pop))
        back = np.argsort(perm)
        edges, ref, pop, county = back[edges], back[ref], pop[perm], county[perm]
        votes = [(a[perm], b[perm]) for a, b in votes]
    weight = np.where(county[edges[:, 0]] == county[edges[:, 1]], 20.0, 1.0) if arm == "county" else None
    shares, seats, stats, plan = sample(edges, pop, d["seats"], weight=weight, votes=votes, county=county,
                                        reference=ref, moves=moves, seed=seed)
    np.savez_compressed(saved, shares=np.sort(shares, axis=1).astype(np.float32), seats=seats.astype(np.int16),
                        stats=stats.astype(np.float32), plan=plan.astype(np.int16))
    return job, time.time() - began


# ---- tests and tables -----------------------------------------------------------------------------------------------

def load(st: str, arm: str, moves: int = MOVES) -> list[dict]:
    return [dict(np.load(CACHE / f"{st}.{arm}.{c}.{moves}.npz")) for c in range(CHAINS)]


def ks(a: np.ndarray, b: np.ndarray) -> float:
    """Kolmogorov-Smirnov distance between two samples: the widest gap between their cumulative shares."""
    x = np.unique(np.concatenate([a, b]))
    fa, fb = (np.searchsorted(np.sort(v), x, side="right") / len(v) for v in (a, b))
    return float(np.abs(fa - fb).max())


def exact_p(a: np.ndarray, b: np.ndarray) -> tuple[float, float]:
    """KS distance of the pooled seat counts (rows are chains) and its exact p value from swapping whole chains."""
    top = int(max(a.max(), b.max()))
    cum = np.array([[np.mean(row <= s) for s in range(top + 1)] for row in np.vstack([a, b])])
    k, n = len(a), len(a) + len(b)
    pick = np.zeros((math.comb(n, k), n))
    for i, c in enumerate(itertools.combinations(range(n), k)):
        pick[i, list(c)] = 1
    gap = np.abs(pick @ cum / k - (1 - pick) @ cum / (n - k)).max(axis=1)
    return float(gap[0]), float(np.mean(gap >= gap[0] - 1e-12))


def holm(p: dict) -> dict:
    out, worst = {}, 0.0
    for i, k in enumerate(sorted(p, key=p.get)):
        worst = max(worst, min(1.0, (len(p) - i) * p[k]))
        out[k] = worst
    return out


def shift(a: np.ndarray, b: np.ndarray) -> list[float]:
    """Change in mean seats from a to b with a 95% interval (Welch, chains as the units)."""
    x, y = a.mean(axis=1), b.mean(axis=1)
    vx, vy = x.var(ddof=1) / len(x), y.var(ddof=1) / len(y)
    d = float(y.mean() - x.mean())
    if vx + vy == 0:
        return [d, d, d]
    df = (vx + vy) ** 2 / (vx ** 2 / (len(x) - 1) + vy ** 2 / (len(y) - 1))
    h = float(st_.t.ppf(0.975, df) * math.sqrt(vx + vy))
    return [d, d - h, d + h]


def split_rhat(x: np.ndarray) -> float:
    half = x.shape[1] // 2
    y = np.vstack([x[:, :half], x[:, half:2 * half]]).astype(float)
    within = y.var(axis=1, ddof=1).mean()
    if within == 0:
        return 1.0 if np.ptp(y.mean(axis=1)) == 0 else math.inf
    return float(math.sqrt((half - 1) / half + y.mean(axis=1).var(ddof=1) / within))


def verdict(seats: np.ndarray, enacted: int) -> dict:
    """Where the enacted map sits. Ties count against calling it unusual."""
    low, high = float(np.mean(seats < enacted)), float(np.mean(seats > enacted))
    return {"fewer": low, "same": 1 - low - high, "more": high, "unusual": bool(1 - low <= ALPHA or 1 - high <= ALPHA)}


def report() -> dict:
    out = {"settings": {"chains": CHAINS, "moves": MOVES, "burn_in": BURN, "keep_every": KEEP, "tolerance": TOLERANCE,
                        "elections": ELECTIONS, "material": MATERIAL, "alpha": ALPHA, "arms": ARMS, "groups": GROUPS},
           "states": {}}
    p_main, p_again, p_county = {}, {}, {}
    for st in STATES:
        d, g = site(st), build_graphs(st)
        edges = {k: set(map(tuple, v)) for k, v in g.items()}
        runs = {a: load(st, a) for a in ARMS}
        seats = {a: np.array([c["seats"] for c in r]) for a, r in runs.items()}  # chain, plan, election
        shares = {a: np.concatenate([c["shares"] for c in r]) for a, r in runs.items()}
        enacted = []
        for e in ELECTIONS:
            v = d["elections"][e]
            a, b = (np.bincount(d["current"], weights=np.array(v[x], float), minlength=d["seats"]) for x in "dr")
            enacted.append(int((a > b).sum()))
        res = {"seats": d["seats"], "units": d["n"], "enacted_d_seats": enacted, "graphs": {}, "arms": {}}
        for a in ("tiger", "corner", "centres"):
            res["graphs"][a] = {"links": len(edges[a]), "added": len(edges[a] - edges["border"]),
                                "missing": len(edges["border"] - edges[a])}
        res["graphs"]["border"] = {"links": len(edges["border"]), "island_links": len(edges["island_links"])}
        for a in ARMS:
            s, q = seats[a], np.concatenate([c["stats"] for c in runs[a]])
            r = {"seat_counts": [[np.bincount(c[:, e], minlength=d["seats"] + 1).tolist() for c in s]
                                 for e in range(len(ELECTIONS))],
                 "mean_d_seats": [float(s[:, :, e].mean()) for e in range(len(ELECTIONS))],
                 "rhat": split_rhat(s[:, :, 0]),
                 "enacted": [verdict(s[:, :, e], enacted[e]) for e in range(len(ELECTIONS))],
                 "border_cut_edges": float(q[:, 0].mean()), "county_splits": float(q[:, 1].mean()),
                 "plans_not_in_one_piece": float(np.mean(q[:, 2] > 0)),
                 "plans_with_people_cut_off": float(np.mean(q[:, 3] > 0)),
                 "median_pct_people_cut_off": float(np.median(q[:, 3]))}
            if a != "border":
                r["ks"], r["p"] = exact_p(seats["border"][:, :, 0], s[:, :, 0])
                r["ks_other_elections"] = [ks(seats["border"][:, :, e].ravel(), s[:, :, e].ravel()) for e in (1, 2)]
                r["seat_shift"] = [shift(seats["border"][:, :, e], s[:, :, e]) for e in range(len(ELECTIONS))]
                close = [i for i in range(d["seats"])
                         if any(0.45 <= shares[x][:, i].mean() <= 0.55 for x in ("border", a))]
                r["ranked_share_ks"] = max([ks(shares["border"][:, i], shares[a][:, i]) for i in close], default=None)
                if a in CHOICES:
                    if edges[a] != edges["border"]:
                        p_main[st, a] = r["p"]
                else:
                    (p_again if a == "again" else p_county)[st, a] = r["p"]
            res["arms"][a] = r
        out["states"][st] = res
    for family in (p_main, p_again, p_county):
        for (st, a), p in holm(family).items():
            r = out["states"][st]["arms"][a]
            r["p_holm"] = p
            r["material"] = bool(p < ALPHA and r["ks"] >= MATERIAL)
    S = out["states"]
    hit = {a: [s for s in STATES if S[s]["arms"][a].get("material")] for a in ARMS if a != "border"}
    trouble = {}
    for s in STATES:
        bad = [f"{a}: R-hat {r['rhat']:.3f}" for a, r in S[s]["arms"].items() if r["rhat"] > RHAT]
        twin = S[s]["arms"]["again"]
        if twin["ks"] >= QUIET or twin["p_holm"] < ALPHA:
            bad.append(f"repeated reference differs: KS {twin['ks']:.3f}, adjusted p {twin['p_holm']:.3f}")
        if bad:
            trouble[s] = bad
    ordinary = [s for s in STATES if s not in trouble and (s in hit["tiger"] or s in hit["corner"])]
    out["decision"] = {"material_states": hit, "states_left_out": trouble,
                       "states_with_an_ordinary_choice_that_matters": ordinary,
                       "result": "not valid" if len(trouble) > 2 else "pass" if len(ordinary) >= 3 else "fail"}
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("step", choices=["graphs", "run", "report"])
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args()
    if a.step == "graphs":
        for s in STATES:
            g = {k: set(map(tuple, v)) for k, v in build_graphs(s).items()}
            print(s, f"border {len(g['border'])} (of these island links {len(g['island_links'])});", "; ".join(
                f"{k} +{len(g[k] - g['border'])} -{len(g['border'] - g[k])}" for k in CHOICES), flush=True)
    elif a.step == "run":
        for s in STATES:
            build_graphs(s)
        library()
        jobs = [(s, arm, c, MOVES) for c in range(CHAINS) for s in STATES for arm in ARMS]
        began, busy = time.time(), 0.0
        with ProcessPoolExecutor(a.jobs) as pool:
            for i, (job, sec) in enumerate(pool.map(one_chain, jobs), 1):
                busy += sec
                if i % 20 == 0:
                    print(f"{i}/{len(jobs)} chains, {time.time() - began:.0f} s, {busy:.0f} core-seconds", flush=True)
    else:
        out = report()
        (HERE / "results.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(out["decision"], indent=1))


if __name__ == "__main__":
    main()
