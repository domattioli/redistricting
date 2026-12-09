"""Synthetic check: a planted "true" map, raters of known quality, and whether STAPLE recovers the truth better
than a majority vote.

In short (for people): we draw a true district map on a grid, then make imitation "methods" that copy it badly
(their district centres are nudged at random, more for worse methods; or a group of methods all share the same
nudge, the way several maps from one sampler share its habits). STAPLE and a plain vote each try to recover the
true map from the imitations alone; we count how many cells each gets wrong.

For AI agents: ``truth(seed)`` = Voronoi (Lloyd-relaxed) of ``k`` centres on an ``N x N`` grid; ``rater`` =
Voronoi of centres + Gaussian offsets (``sigma`` cells) + optional per-cell flip noise. ``scenario_quality`` (3 good
raters at sigma 1.5, 6 poor at sigma s), ``scenario_correlated`` (m raters share one offset of size ``bias``).
Results are fractions of cells misassigned after Hungarian alignment to the truth.
"""
from __future__ import annotations

import numpy as np

from .core import align, fuse, majority, staple

N, K = 48, 6


def _grid(n=N):
    yy, xx = np.mgrid[0:n, 0:n]
    return np.column_stack([xx.ravel(), yy.ravel()]).astype(float)


def _voronoi(P, C):
    return ((P[:, None, :] - C[None]) ** 2).sum(2).argmin(1)


def truth(seed, n=N, k=K):
    rng = np.random.default_rng(seed)
    P = _grid(n)
    C = rng.uniform(4, n - 4, (k, 2))
    for _ in range(30):  # Lloyd: roughly equal-size districts
        lab = _voronoi(P, C)
        C = np.array([P[lab == d].mean(0) if np.any(lab == d) else C[d] for d in range(k)])
    return P, C, _voronoi(P, C)


def rater(P, C, sigma, rng, flip=0.0, shared=None):
    off = rng.normal(0, sigma, C.shape) if sigma > 0 else 0
    if shared is not None:
        off = off + shared
    lab = _voronoi(P, C + off)
    if flip > 0:
        m = rng.random(len(lab)) < flip
        lab[m] = rng.integers(0, C.shape[0], m.sum())
    lab = rng.permutation(C.shape[0])[lab]  # each method numbers its districts its own way
    return lab


def error(lab, tru, k=K):
    pop = np.ones(len(tru))
    return float(np.mean(align(lab, tru, pop, k) != tru))


def _methods(L, tru, k, w_group=None):
    pop = np.ones(len(tru))
    out = {}
    fv = fuse(L, k, pop, method="vote")
    out["vote"] = error(fv.vote.argmax(1), tru, k)
    fs = fuse(L, k, pop, method="staple")
    out["staple"] = error(fs.res.labels, tru, k)
    out["mean_rater"] = float(np.mean([error(l, tru, k) for l in L]))
    out["best_rater"] = float(np.min([error(l, tru, k) for l in L]))
    if w_group is not None:
        out["vote_grouped"] = error(fuse(L, k, pop, w=w_group, method="vote").vote.argmax(1), tru, k)
        out["staple_grouped"] = error(fuse(L, k, pop, w=w_group, method="staple").res.labels, tru, k)
    return out, fs


def scenario_quality(poor_sigma, trials=20, n_good=3, n_poor=6, good_sigma=1.5, flip=0.0, seed0=0):
    rows = []
    for t in range(trials):
        rng = np.random.default_rng(1000 + seed0 + t)
        P, C, tru = truth(seed0 + t)
        L = [rater(P, C, good_sigma, rng) for _ in range(n_good)] + \
            [rater(P, C, poor_sigma, rng, flip=flip) for _ in range(n_poor)]
        r, _ = _methods(np.stack(L), tru, K)
        rows.append(r)
    return {m: np.array([r[m] for r in rows]) for m in rows[0]}


def scenario_correlated(m, trials=20, M=9, bias=7.0, own=1.0, indep_sigma=3.0, seed0=0):
    rows = []
    for t in range(trials):
        rng = np.random.default_rng(5000 + seed0 + t)
        P, C, tru = truth(seed0 + t)
        shared = rng.normal(0, 1, C.shape)
        shared *= bias / np.sqrt((shared ** 2).sum(1, keepdims=True))   # every centre moved ``bias`` cells
        L = [rater(P, C, own, rng, shared=shared) for _ in range(m)] + \
            [rater(P, C, indep_sigma, rng) for _ in range(M - m)]
        w = np.array([1.0 / m] * m + [1.0] * (M - m)) if m else None
        r, _ = _methods(np.stack(L), tru, K, w_group=w if m else np.ones(M))
        rows.append(r)
    return {k_: np.array([r[k_] for r in rows]) for k_ in rows[0]}


def calibration(poor_sigma=6.0, trials=20, bins=np.linspace(0, 1, 11)):
    """Per confidence bin: (mean confidence, observed accuracy, unit count) for STAPLE posterior and vote share."""
    acc = {"staple": [[], []], "vote": [[], []]}
    for t in range(trials):
        rng = np.random.default_rng(9000 + t)
        P, C, tru = truth(t)
        L = np.stack([rater(P, C, 1.5, rng) for _ in range(3)] + [rater(P, C, poor_sigma, rng) for _ in range(6)])
        pop = np.ones(len(tru))
        fs = fuse(L, K, pop)
        perm = align(fs.res.labels, tru, pop, K)  # map fused numbering onto truth numbering
        mp = np.zeros(K, int)
        for a, b in zip(fs.res.labels, perm):
            mp[a] = b
        for name, S in (("staple", fs.res.W), ("vote", fs.vote)):
            conf = S.max(1)
            right = mp[S.argmax(1)] == tru
            acc[name][0].append(conf)
            acc[name][1].append(right)
    out = {}
    for name, (c, r) in acc.items():
        c = np.concatenate(c)
        r = np.concatenate(r)
        idx = np.clip(np.digitize(c, bins) - 1, 0, len(bins) - 2)
        out[name] = [(float(c[idx == b].mean()), float(r[idx == b].mean()), int((idx == b).sum()))
                     for b in range(len(bins) - 1) if np.any(idx == b)]
    return out
