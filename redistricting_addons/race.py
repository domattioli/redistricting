"""Voting-age population by race and ethnicity, measured on every map (added 2026-12-11).

In short (for people): this adds 2020 Census counts of adults by race and Hispanic origin to each block group, so
every neutral map, consensus map and enacted map can report how many majority-minority districts it has. It
measures only: nothing here steers any map toward or away from a racial make-up (the owner's decision,
2026-12-11, see ``docs/PaperPlan.md``). ``python -m redistricting_addons.race fetch`` downloads and builds the
data, ``python -m redistricting_addons.race report`` measures the enacted and consensus maps.

For AI agents (detailed):
- Source: the 2020 Census Redistricting Data (P.L. 94-171) Summary File, legacy format, one zip per state from
  www2.census.gov (``<State_Name>/<st>2020.pl.zip``; the api.census.gov route now needs a key). The geo file gives
  LOGRECNO -> 12-digit GEOID for summary level 150 (block group, GEOCOMP 00); segment 2 holds tables P3 (race,
  18+) and P4 (Hispanic or Latino by race, 18+). Zips and extracted files are deleted after the build.
- Fields per unit, in ``site/data/<ST>.json`` order (``cenpop.geoids``): ``vap`` (P3_001), ``nhwhite`` (P4_005,
  non-Hispanic White alone), ``hisp`` (P4_002), ``black`` (any part Black: P3 cells whose race list includes
  Black, alone or with other races, Hispanic included; the usual "AP Black" count), ``asian`` and ``aian`` (any
  part, same way). Minority = vap - nhwhite. Written to ``site/data/race/<ST>.json``.
- ``attach(g, st)`` sets ``g.race`` (name -> float array) when the file exists; ``ensemble.plan_stats`` then adds
  ``race`` = {``mm_black``, ``mm_hisp``, ``mm_minority``: districts with that group above 50% of VAP; sorted share
  arrays ``black``, ``hisp``, ``minority``}. ``ensemble.summarize`` reports histograms and quantiles only when every
  sample has it (runs resumed from older checkpoints mix samples with and without it).
- Majority-minority is not the same as an opportunity district (which needs election-based, racially polarised
  voting analysis); that is a later step, not done here.
"""
from __future__ import annotations

import argparse
import io
import itertools
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "site" / "data" / "race"
BASE = "https://www2.census.gov/programs-surveys/decennial/2020/data/01-Redistricting_File--PL_94-171"
RACES = ("white", "black", "aian", "asian", "nhpi", "other")
GROUPS = ("black", "hisp", "minority")


def _p3_cells():
    """P3 cell number (1-based) -> tuple of races, following the Census table order (headers have no tuple)."""
    cells, n = {}, 2  # 1 = total, 2 = "one race" header
    for size in range(1, 7):
        if size == 2:
            n += 2  # "two or more races" and "two races" headers
        elif size > 2:
            n += 1  # "<size> races" header
        for combo in itertools.combinations(RACES, size):
            n += 1
            cells[n] = combo
    assert n == 71, n
    return cells


P3 = _p3_cells()


def build(st: str, cache: Path) -> dict:
    d = json.loads((ROOT / "site" / "data" / f"{st}.json").read_text(encoding="utf-8"))
    from .cenpop import geoids
    order = geoids(d["fips"])
    folder = d["name"].replace(" ", "_")
    zp = cache / f"{st.lower()}2020.pl.zip"
    if not zp.exists():
        req = urllib.request.Request(f"{BASE}/{folder}/{st.lower()}2020.pl.zip", headers={"User-Agent": "redistricting"})
        with urllib.request.urlopen(req, timeout=600) as r:
            data = r.read()
        zp.write_bytes(data)
    with zipfile.ZipFile(zp) as z:
        geo = z.read(f"{st.lower()}geo2020.pl").decode("latin-1")
        seg = z.read(f"{st.lower()}000022020.pl").decode("latin-1")
    rec = {}
    for line in geo.splitlines():
        f = line.split("|")
        if f[2] == "150" and f[4] == "00":
            rec[f[7]] = f[9]
    cols = {"vap": 5, "hisp": 76 + 1, "nhwhite": 76 + 4}
    anyp = {r: [5 + c - 1 for c, combo in P3.items() if r in combo] for r in ("black", "asian", "aian")}
    vals = {}
    for line in seg.splitlines():
        f = line.split("|")
        g = rec.get(f[4])
        if g is None:
            continue
        row = {k: int(f[i]) for k, i in cols.items()}
        for r, idx in anyp.items():
            row[r] = sum(int(f[i]) for i in idx)
        singles_and_combos = sum(int(f[5 + c - 1]) for c in P3)
        if singles_and_combos != row["vap"]:
            raise ValueError(f"{st} {g}: P3 cells sum to {singles_and_combos}, total {row['vap']}")
        vals[g] = row
    missing = [g for g in order if g not in vals]
    if missing:
        raise ValueError(f"{st}: {len(missing)} block groups missing from the P.L. file, e.g. {missing[:3]}")
    out = {"v": 1, "abbr": st, "source": f"{BASE}/{folder}/{st.lower()}2020.pl.zip (P3, P4; 18 and over)",
           "fields": ["vap", "nhwhite", "hisp", "black", "asian", "aian"]}
    for k in out["fields"]:
        out[k] = [vals[g][k] for g in order]
    zp.unlink()
    return out


def attach(g, st: str) -> bool:
    """Set ``g.race`` from ``site/data/race/<ST>.json`` (statistics only). Returns False when there is no file."""
    p = OUT / f"{st}.json"
    if not p.exists():
        return False
    r = json.loads(p.read_text(encoding="utf-8"))
    if len(r["vap"]) != len(g.pop):
        raise ValueError(f"{st}: race file has {len(r['vap'])} units, graph {len(g.pop)}")
    vap = np.asarray(r["vap"], float)
    g.race = {"vap": vap, "black": np.asarray(r["black"], float), "hisp": np.asarray(r["hisp"], float),
              "minority": vap - np.asarray(r["nhwhite"], float)}
    return True


def district_stats(race: dict, labels, k: int) -> dict:
    """Majority-minority counts and sorted shares of VAP per district (used by ``ensemble.plan_stats``)."""
    labels = np.asarray(labels, np.int64)
    vap = np.bincount(labels, weights=race["vap"], minlength=k)
    out = {}
    for grp in GROUPS:
        s = np.divide(np.bincount(labels, weights=race[grp], minlength=k), vap, out=np.zeros(k), where=vap > 0)
        out[f"mm_{grp}"] = int(np.sum(s > 0.5))
        out[grp] = np.sort(s)
    return out


def report(chambers=("congress", "senate")) -> dict:
    """Majority-minority counts of the enacted congressional map and every consensus map present."""
    from .ensemble import load_state
    res = {}
    for p in sorted(OUT.glob("??.json")):
        st = p.stem
        g = load_state(ROOT / "site" / "data" / f"{st}.json", sci=False)
        attach(g, st)
        row = {}
        if "congress" in chambers and g.k > 1:
            if "official" in g.plans:
                row["congress_official"] = _counts(g.race, g.plans["official"])
            c = ROOT / "site" / "data" / "consensus" / f"{st}.staple.census.json"
            if c.exists():
                row["congress_consensus"] = _counts(g.race, json.loads(c.read_text(encoding="utf-8"))["labels"])
        for ch in chambers:
            if ch == "congress":
                continue
            c = ROOT / "site" / "data" / "legislative" / ch / "consensus" / f"{st}.staple.census.json"
            if c.exists():
                row[f"{ch}_consensus"] = _counts(g.race, json.loads(c.read_text(encoding="utf-8"))["labels"])
        res[st] = row
    return res


def _counts(race, labels):
    labels = np.asarray(labels, np.int64)
    k = int(labels.max()) + 1
    s = district_stats(race, labels, k)
    return {"districts": k, **{f"mm_{g}": s[f"mm_{g}"] for g in GROUPS},
            "max_black": round(float(s["black"][-1]), 3), "max_hisp": round(float(s["hisp"][-1]), 3)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("fetch", "report"))
    ap.add_argument("--states", nargs="*")
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        from .cenpop import cache_dir
        cache = cache_dir() / "pl94"
        cache.mkdir(parents=True, exist_ok=True)
        OUT.mkdir(parents=True, exist_ok=True)
        sts = a.states or sorted(p.stem for p in (ROOT / "site" / "data").glob("??.json"))
        for st in sts:
            if (OUT / f"{st}.json").exists():
                continue
            try:
                r = build(st, cache)
            except Exception as e:  # one state's failure must not stop the rest
                print(st, "failed:", e, flush=True)
                continue
            (OUT / f"{st}.json").write_text(json.dumps(r, separators=(",", ":")), encoding="utf-8")
            print(st, len(r["vap"]), "units, VAP", sum(r["vap"]), flush=True)
    else:
        res = report()
        (OUT / "report.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
        print(json.dumps(res)[:2000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
