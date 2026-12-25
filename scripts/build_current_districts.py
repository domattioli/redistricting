#!/usr/bin/env python3
"""Today's House districts on whole block groups, from the Census Bureau (public domain).

    python scripts/build_current_districts.py            # writes ``current`` and ``current_meta``
    python scripts/build_current_districts.py --check    # compares with the stored files, writes nothing

Input: TIGER/Line 2026, 120th Congressional Districts, one zip per state (sha256 pinned below), downloaded once into
the cache folder of redistricting/data.py. A block group belongs to the district whose polygon holds its 2020 centre of
population (the point the site draws it at); a centre in no district (water, mapped as "ZZ" or not at all) goes to the
nearest district. Writes site/data/<ST>.json, the same districts in site/data/regions/*.json (numbered on over the
states) and in the data set inside site/draw/index.html.

The map's name and date (``label``, ``as_of``) stay as stored: they are from rpivo/gerrymandering-map at 1ce47ff,
data/sources/states.csv (MIT License, Copyright (c) 2026 Ryan Pivovar; see site/data/SOURCES.md).

Run afterwards: build_state_maps.py, build_us_districts.py, build_play_graph.py, build_play_presets.js.
"""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import shapely

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from build_play_graph import locate, read_dbf, read_shp, zip_member  # noqa: E402
from redistricting.data import _fetch, cache_dir, load_units  # noqa: E402

DATA = ROOT / "site" / "data"
DRAW = ROOT / "site" / "draw" / "index.html"
URL = "https://www2.census.gov/geo/tiger/TIGER2026/CD/tl_2026_{}_cd120.zip"
SOURCE = ("U.S. Census Bureau TIGER/Line 2026, 120th Congressional Districts, tl_2026_{}_cd120.zip (public domain), "
          "by block-group centre of population; map name and date from rpivo/gerrymandering-map@1ce47ff "
          "data/sources/states.csv (MIT)")
SHA256 = {
    "01": "0c6742aa2cd407ad6b78b6931844ef7ce9774635c66042e7a0c148597c1c171b",
    "02": "cee427c42aef57c1cb4e8544d428d2573ab6c0a684b1a25e3f9057179dfdb394",
    "04": "f61791f53eef0bef40f2a097ab1bf887f83cf2f6b710733edac2ec744a45c25c",
    "05": "36de94bd19852dbff9b0c4b84ee1985ea992b106ccc1708c332da77a93c982cd",
    "06": "644e5a3f2468c882749ba51877917cea473f649be195cd3d0349f7b1c696ed1d",
    "08": "1b21a2bb6c0346279e28c89eeb2c60df861c335c3d6484588fc03b2bb1e92fdd",
    "09": "ff6c0d7cdbfc57590d3530e950aec68ab922778fbfaf0f69bbba0e1188816607",
    "10": "c2590068cb575a5e1027b7bba9008daf1c19fcfdf5b8040fe4ae085ad6c06dd2",
    "12": "d61eed23775e201110cde13d832822ee5e876b1f22fbbe29e1a55678c9882539",
    "13": "cb6a9f4ec4506af4c2ab41da7ddb0695fc01acffb9e8d994cf3660c278c1c660",
    "15": "0022a920573476ce24a62efcfff3ccbe820f472fc69239beeb195911833dbea1",
    "16": "31207667c451c4e57ac235ea3832fd826f7f9089a3794ba3fb76a1c83abfe243",
    "17": "bc639d82852ff84999d6d8f03f1a3dbf14f05a3ad1776b4cf88ec45783f2d037",
    "18": "5404f45662141db5278568945f181b90bef74dfcfe84437221a8f319dc70fa4f",
    "19": "55c6c8fc4a49b5a84d3d6d264dbff031924538ad8d3a2b5722bad852addf5d35",
    "20": "d90b44ee91d78457f9e950477cab52b33773b4abfc8f1cc27aa6f3927c670bbe",
    "21": "7c08197a87e3dd46a6a598226e49381451e265bab5cde079a713d180110f58c0",
    "22": "33be639ca87fe36785777ebfac96e06d930d3f1bb1cb883c594d820b25af4911",
    "23": "cf9e7be4419941b72df4dd47d87f3dc60e8fa38f474a0f479217c033b8d843ea",
    "24": "fec98d244ea42960bc61db901d275c28102a2ff0492135fa3e99f0fb27c6cfea",
    "25": "4aba13152154e7f126ae955a60e041b4b92efb23aabddfbc3a98db05d8155534",
    "26": "95c6de0f3953e213cf6f4ae80bca1512ab7c30100983893d87cf70edb00ffdaa",
    "27": "8e571b045ee7ebb33e851f6b4b9a44ca0d51a6deb3a456e9d17450f1f454614a",
    "28": "1da82064329f18839e13855236d07aa6096747ea2e81081eb284ce144b2e1a14",
    "29": "ad6d2f736622e0f3a7bc578737c424a9ec696419a49bde21877acc065fa11d1d",
    "30": "0c0a377c5bbd8a127569e4dcc4fe4dd52fe4fd44deeb0326f2461b49bb99f7c9",
    "31": "30d372d9604500e6131981417ae75dcea3c42366b07b2431f0533dcdfae79306",
    "32": "1ce5cd0f0bade416c688c9cf4a3f0ef60817cb4da7f0ef9d065ef3acaf217997",
    "33": "261622f644270573591c9a41e493551802ed5dbca4eaf77766d87a18c7b5d66f",
    "34": "e00cd037910fa16a408c82996e102744db47065d6d52bce79a968ded3bef07e2",
    "35": "0c430b0715a5b97521dbedd8b4e843914b484eedbe91a4f04b43e857057e5dbb",
    "36": "21e0e8133ad4f82901d94ec6d6becf2201f667e3fef456def1e1dd3f7be94225",
    "37": "6bb140687cf8e12e595f032f18a2773026c46f9a3b65b78467580cfa2b33d1ad",
    "38": "6474715ec8f22c562005e92d6adb041036396523e54e102cdb1e762ee81b34b7",
    "39": "91f135ea400821327aec466c4704c992ec8459dfae6dce12f2169003a2645a79",
    "40": "79542ca32cbf965439d7799fd5a6a1a350c31357963f39c0f31dd6fbe47db708",
    "41": "40de44b80bee95db2bed60fd770182fa75e02a61aadc966707b7f2234d6a3cd5",
    "42": "ccf9f286551642a2214cef8ffa15c4038adb67a713a8e85112b50ece52d9aa28",
    "44": "b05b8f7657a6ac7cfe27cdbed45932d66b9479fc94e864a178b2f1249da0c41a",
    "45": "29bbe933c4d7043dac7ac61d36fa7ed4c71c8b54d48e61ba3c201dc8ca1309f2",
    "46": "c10adabee4094a7d71f097c9e343947e409928c09c06184c27ead0c6f9c993b3",
    "47": "dab6788291ea57f5fa4ee2738f3b043726dc144f8f2dcdce7915b58e75d589dc",
    "48": "0d700a7f7845bc4580bf666db81cee7203d34d3dde16ecc195c1c9e525dc2ffd",
    "49": "a3a9aba9faa38f25e8ee641f081c9f7aec9099f6a26897e9bf2f1cc2ebfade10",
    "50": "01544c9880760a9ddf242ec3d731386c61e2f183d598543ac74069a9c14c59ab",
    "51": "4e6e2a313ec08688f817a579e4335eda4655c7d8982bb6dafc81a6e7e902b8d1",
    "53": "7a5fc7791e83bac478a2bf3e5109201e7b0498f0c5f18dfd36db23e6b912c42a",
    "54": "c0d10a3d6ff85770ce17ef66cfe83dc601ec9569f68d03439b300bd60a5678f2",
    "55": "e62e3685bfac448d439d51b046c322b1f4301c3b68842993203fdd5956610dd3",
    "56": "ac5814578066866654eb809084dd36df2b6076b03890c103721e895b2c0b2bfe",
}


def compact(obj) -> str:
    return json.dumps(obj, separators=(",", ":"))


def assign(state: dict) -> list[int]:
    """District index (into the sorted district ids) of each unit of one state file."""
    fips = state["fips"]
    path = _fetch(URL.format(fips), cache_dir() / "cd120" / f"tl_2026_{fips}_cd120.zip", "sha256", SHA256[fips])
    with zipfile.ZipFile(path) as z:
        geoms = read_shp(zip_member(z, ".shp"))
        codes = read_dbf(zip_member(z, ".dbf"), ["CD120FP"])[0]
    keep = sorted((c, i) for i, c in enumerate(codes) if c != "ZZ")
    if [c for c, _ in keep] != state["current_meta"]["district_ids"]:
        raise SystemExit(f"{state['abbr']}: the Census file has districts {[c for c, _ in keep]}")
    units = load_units(state["abbr"])
    if units.pop.tolist() != state["pop"]:
        raise SystemExit(f"{state['abbr']}: the state file does not have the units of the Census file")
    lab = locate(shapely.points(units.lon, units.lat), [geoms[i] for _, i in keep], nearest=True)
    if len(np.unique(lab)) != state["seats"]:
        raise SystemExit(f"{state['abbr']}: a district holds no block group")
    return lab.tolist()


def build() -> dict[Path, str]:
    """The new text of every file that holds today's districts."""
    out, states = {}, {}
    for path in sorted(DATA.glob("[A-Z][A-Z].json")):
        s = json.loads(path.read_text())
        s["current"] = assign(s)
        s["current_meta"]["source"] = SOURCE.format(s["fips"])
        states[s["abbr"]] = s
        out[path] = compact(s)

    def join(region: dict) -> list[int]:
        """``current`` of a map of several states: each state's units in order, numbers running on."""
        current, owner, first = np.full(region["n"], -1), np.asarray(region["ustate"]), 0
        for i, abbr in enumerate(region["states"]):
            current[owner == i] = np.asarray(states[abbr]["current"]) + first
            first += states[abbr]["seats"]
        return current.tolist()

    for path in sorted((DATA / "regions").glob("*.json")):
        region = json.loads(path.read_text())
        region["current"] = join(region)
        out[path] = compact(region)

    page = DRAW.read_text(encoding="utf-8")
    head = 'id="state-data" type="application/json">'
    a = page.index(head) + len(head)
    b = page.index("</script>", a)
    inside = json.loads(page[a:b])
    own = states[inside["abbr"]]
    inside["current"] = own["current"]
    inside["current_meta"] = {k: own["current_meta"][k] for k in inside["current_meta"]}
    lead = page[a:b][:len(page[a:b]) - len(page[a:b].lstrip())]
    tail = page[a:b][len(page[a:b].rstrip()):]
    out[DRAW] = page[:a] + lead + compact(inside) + tail + page[b:]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="compare with the stored files, write nothing")
    args = ap.parse_args()
    texts = build()
    changed = [p for p, text in texts.items() if p.read_text(encoding="utf-8") != text]
    if args.check:
        print("differ from stored:", [str(p.relative_to(ROOT)) for p in changed] or "none")
        return 1 if changed else 0
    for p in changed:
        p.write_text(texts[p], encoding="utf-8")
    print(f"{len(changed)} files written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
