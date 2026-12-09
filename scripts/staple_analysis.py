#!/usr/bin/env python3
"""Run the STAPLE analyses (``mapstaple``) and cache results for ``scripts/staple_figures.py``.

    python scripts/staple_analysis.py --data-root ../pr4 --featured PA NC TX WI --national --workers 4

``--data-root``: a checkout with PR #4's ``site/data`` (neutral maps, social-ties maps, Census graphs).
Featured states get the full analysis (calibration, stability, family fits, edges); ``--national`` runs the cheap
per-method scores for every state with 2+ districts. Pickles go to ``--cache``; numbers to docs/staple/summary.json.
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mapstaple import experiments as E  # noqa: E402
from mapstaple.core import align, edge_staple, majority  # noqa: E402
from mapstaple.data import load  # noqa: E402


def featured(args):
    st, root, cache = args
    t0 = time.time()
    S = load(st, root)
    full = E.fit(S, S.raters)
    pop = S.pop
    out = {"st": st, "k": S.k, "official_label": S.official_label,
           "raters": [(r.name, r.scheme, r.family) for r in S.raters]}
    out["labels"] = full.res.labels
    out["D"] = full.D
    out["W"] = full.res.W.astype(np.float32)
    out["vote"] = full.vote.astype(np.float32)
    out["theta_diag"] = full.res.sensitivity()
    out["official"] = align(S.official, full.res.labels, pop, S.k)
    out["core_vote"] = E.core_pop_share(full.vote, pop)
    out["core_staple"] = E.core_pop_share(full.res.W, pop)
    out["calib"] = E.calibrate(S, S.raters, full)
    out["held_out"] = E.held_out(S, S.raters, full, kind="vote")
    stab = E.stability(S, S.raters, full, starts=5, kind="vote")
    out["alone_W"] = {k: v.astype(np.float32) for k, v in stab.pop("_alone_W").items()}
    out["stability"] = stab
    out["pairwise"] = E.pairwise_agreement(S, S.raters)
    # label-free check: binary STAPLE on Census shared-border pairs
    e = S.edges
    C = (full.D[:, e[:, 0]] != full.D[:, e[:, 1]]).astype(np.uint8)
    w = E.weights(S.raters)
    es = edge_staple(C, w=w)
    V = full.vote
    implied = 1 - (V[e[:, 0]] * V[e[:, 1]]).sum(1)
    vote_cut = (w[:, None] * C).sum(0) / w.sum()
    out["edges"] = {"e": e, "P": es["P"].astype(np.float32), "vote_cut": vote_cut.astype(np.float32),
                    "implied_from_labels": implied.astype(np.float32), "p": es["p"], "q": es["q"],
                    "official_cut": (out["official"][e[:, 0]] != out["official"][e[:, 1]])}
    out["seconds"] = time.time() - t0
    with open(Path(cache) / f"{st}.featured.pkl", "wb") as f:
        pickle.dump(out, f)
    return st, out["seconds"]


def national(args):
    st, root = args
    S = load(st, root)
    if S.k < 2 or len(S.raters) < 4:
        return st, None
    full = E.fit(S, S.raters)
    pop = S.pop
    ho = E.held_out(S, S.raters, full, kind="vote")
    V = full.vote
    w = E.weights(S.raters)
    lofo = {}
    for fam in dict.fromkeys(r.family for r in S.raters):
        keep = np.array([r.family != fam for r in S.raters])
        lofo[fam] = E.core_stability(V, majority(full.D[keep], S.k, w[keep]), pop)
    return st, {"k": S.k, "n_raters": len(S.raters), "schemes": sorted({r.scheme for r in S.raters}),
                "core_vote": E.core_pop_share(V, pop), "core_staple": E.core_pop_share(full.res.W, pop),
                "staple_vs_vote_same_label": float(pop[full.res.labels == V.argmax(1)].sum() / pop.sum()),
                "lofo_core_stability": lofo,
                "held_out": [{k_: v for k_, v in r.items() if k_ != "sensitivity"} for r in ho],
                "official_label": S.official_label}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--featured", nargs="*", default=[])
    ap.add_argument("--national", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--cache", default="/tmp/mapstaple")
    a = ap.parse_args(argv)
    Path(a.cache).mkdir(parents=True, exist_ok=True)
    with Pool(a.workers) as pool:
        if a.featured:
            for st, s in pool.imap_unordered(featured, [(s, a.data_root, a.cache) for s in a.featured]):
                print(st, "featured done", round(s), "s", flush=True)
        if a.national:
            sts = sorted(p.stem for p in (Path(a.data_root) / "site" / "data").glob("[A-Z][A-Z].json"))
            res = {}
            for st, r in pool.imap_unordered(national, [(s, a.data_root) for s in sts]):
                if r:
                    res[st] = r
                    print(st, "national", round(r["core_vote"], 3), flush=True)
            with open(Path(a.cache) / "national.pkl", "wb") as f:
                pickle.dump(res, f)


if __name__ == "__main__":
    main()
