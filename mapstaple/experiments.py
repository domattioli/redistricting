"""Real-state STAPLE analyses: district cores vs the contested band, their stability, families, and the enacted map
as a held-out rater. Used by ``scripts/staple_figures.py``; numbers land in ``docs/staple/summary.json``.

Definitions (all population-weighted):
- posterior W from ``core.fuse`` with tempered weights: each scheme's maps share one unit of weight (w = 1/m).
- core of district l = units with W[i, l] >= ``CORE`` (0.9); contested band = all other units.
- core stability under a perturbation (leave one family out, or another random start): share of full-fit core
  population that is still a core of the same district (after Hungarian renumbering) in the perturbed fit.
- core split by a map: for each core, the share of its population outside the map's district that holds most of
  that core; summed over cores / total core population. 0 = the map keeps every core whole.
"""
from __future__ import annotations

import numpy as np

from .core import align, fuse, majority, score_rater

CORE = 0.9


def weights(raters):
    per = {}
    for r in raters:
        per[r.scheme] = per.get(r.scheme, 0) + 1
    return np.array([1.0 / per[r.scheme] for r in raters])


def fit(S, raters, ref=None, method="staple", **kw):
    L = np.stack([r.labels for r in raters])
    return fuse(L, S.k, S.pop, w=weights(raters), ref=ref, method=method, **kw)


def relabel(W, ref_lab, pop):
    """Permute W's district columns to best match ``ref_lab`` (Hungarian on shared population)."""
    k = W.shape[1]
    lab = W.argmax(1)
    new = align(lab, ref_lab, pop, k)
    perm = np.zeros(k, np.int64)
    perm[lab] = new          # old column -> new column (columns with no argmax units fall back below)
    used = set(perm[np.unique(lab)].tolist())
    rest = [c for c in range(k) if c not in used]
    for c in range(k):
        if c not in set(np.unique(lab).tolist()):
            perm[c] = rest.pop(0)
    out = np.zeros_like(W)
    out[:, perm] = W
    return out


def conf(f, kind):
    """Confidence matrix of a fit: ``"vote"`` = weighted share of methods per district (calibrated, see
    ``calibrate``), ``"staple"`` = STAPLE posterior (overconfident on real maps)."""
    return f.vote if kind == "vote" else f.res.W


def core_mask(W, thr=CORE):
    return W.max(1) >= thr


def core_pop_share(W, pop, thr=CORE):
    return float(pop[core_mask(W, thr)].sum() / pop.sum())


def core_stability(W_ref, W_other, pop, thr=CORE):
    c = core_mask(W_ref, thr)
    same = c & core_mask(W_other, thr) & (W_ref.argmax(1) == W_other.argmax(1))
    return float(pop[same].sum() / max(pop[c].sum(), 1))


def core_split(lab, W, pop, thr=CORE):
    """Share of core population a map puts outside the district that holds most of each core."""
    c = core_mask(W, thr)
    cl = W.argmax(1)
    split = 0.0
    for l in np.unique(cl[c]):
        m = c & (cl == l)
        tot = np.bincount(lab[m], weights=pop[m])
        split += tot.sum() - tot.max()
    return float(split / max(pop[c].sum(), 1))


def split_units(lab, W, pop, thr=CORE):
    """Boolean per unit: core unit that the map puts outside its core's majority district."""
    c = core_mask(W, thr)
    cl = W.argmax(1)
    out = np.zeros(len(lab), bool)
    for l in np.unique(cl[c]):
        m = c & (cl == l)
        tot = np.bincount(lab[m], weights=pop[m])
        out |= m & (lab != tot.argmax())
    return out


def held_out(S, raters, full, kind="vote"):
    """Score the enacted map against the full fit, and each method's map against a fit without its whole family
    (leaving out only its scheme would keep near-twins in, e.g. solver compact vs solver balance).
    ``support`` = expected agreement = population share of the confidence matrix the map's labels pick."""
    pop = S.pop
    W = conf(full, kind)
    ref = full.res.labels
    off = align(S.official, ref, pop, S.k)
    so = score_rater(off, W, pop)
    rows = [{"name": "enacted map", "scheme": "enacted", "family": "enacted",
             "expected_accuracy": so["expected_accuracy"], "core_split": core_split(off, W, pop),
             "sensitivity": so["sensitivity"].tolist()}]
    by_fam = {}
    for r in raters:
        by_fam.setdefault(r.family, []).append(r)
    for fam, rs in by_fam.items():
        if kind == "vote":   # cheap: same alignment, drop the family from the vote
            keep = np.array([r.family != fam for r in raters])
            Wo = majority(full.D[keep], S.k, weights(raters)[keep])
        else:
            others = [r for r in raters if r.family != fam]
            Wo = relabel(fit(S, others).res.W, ref, pop)
        for r in rs:
            a = align(r.labels, ref, pop, S.k)
            sc = score_rater(a, Wo, pop)
            rows.append({"name": r.name, "scheme": r.scheme, "family": r.family,
                         "expected_accuracy": sc["expected_accuracy"], "core_split": core_split(a, Wo, pop),
                         "sensitivity": sc["sensitivity"].tolist()})
    return rows


def stability(S, raters, full, starts=5, seed=0, kind="vote"):
    """Core stability: (a) other random starts (reference map + order), (b) leave one family out,
    (c) each family alone (only families with >= 2 maps). Returns dict of lists + family x family matrix."""
    pop = S.pop
    W = conf(full, kind)
    ref = full.res.labels
    rng = np.random.default_rng(seed)
    rl = (lambda f: relabel(conf(f, kind), ref, pop))
    out = {"starts": [], "lofo": {}, "family_alone": {}}
    for s in range(starts):
        idx = rng.permutation(len(raters))
        rs = [raters[i] for i in idx]
        f = fit(S, rs, ref=int(rng.integers(len(rs))))
        Wo = rl(f)
        out["starts"].append({"core_stability": core_stability(W, Wo, pop), "core_pop": core_pop_share(Wo, pop),
                              "label_agreement": float(pop[Wo.argmax(1) == ref].sum() / pop.sum())})
    fams = [f for f in dict.fromkeys(r.family for r in raters)]
    alone = {}
    for fam in fams:
        rest = [r for r in raters if r.family != fam]
        Wo = rl(fit(S, rest))
        out["lofo"][fam] = {"core_stability": core_stability(W, Wo, pop), "core_pop": core_pop_share(Wo, pop)}
        own = [r for r in raters if r.family == fam]
        if len(own) >= 2:
            Wa = rl(fit(S, own))
            alone[fam] = Wa
            out["family_alone"][fam] = {"core_pop": core_pop_share(Wa, pop),
                                        "core_stability_vs_all": core_stability(W, Wa, pop)}
    names = list(alone)
    M = np.zeros((len(names), len(names)))
    Sh = np.zeros_like(M)
    for i, a in enumerate(names):
        for j, b in enumerate(names):
            # of the population that is core in both families' own fits, share assigned to the same district
            ca, cb = core_mask(alone[a]), core_mask(alone[b])
            both = ca & cb
            sb = pop[both].sum()
            M[i, j] = pop[both & (alone[a].argmax(1) == alone[b].argmax(1))].sum() / sb if sb > 0 else np.nan
            Sh[i, j] = sb / pop.sum()
    out["family_matrix"] = {"names": names, "same_district_on_shared_cores": M.tolist(), "shared_core_pop": Sh.tolist()}
    out["_alone_W"] = alone
    return out


def pairwise_agreement(S, raters):
    from .core import agreement
    L = [r.labels for r in raters] + [S.official]
    n = len(L)
    A = np.eye(n)
    for i in range(n):
        for j in range(i + 1, n):
            A[i, j] = A[j, i] = agreement(L[i], L[j], S.pop, S.k)
    return A


# --------------------------------------------------------------------------- calibration against held-out methods

def _holdout_scores(P, lab, pop, floor=1e-3):
    """Population-weighted held-out log-likelihood, Brier score and the probability given to the map's label."""
    n, k = P.shape
    Pf = (P + floor) / (1 + k * floor)
    p = Pf[np.arange(n), lab]
    onehot = np.zeros_like(P)
    onehot[np.arange(n), lab] = 1
    brier = ((P - onehot) ** 2).sum(1)
    wsum = pop.sum()
    return float((pop * np.log(p)).sum() / wsum), float((pop * brier).sum() / wsum), P[np.arange(n), lab]


def calibrate(S, raters, full, taus=(1.0, 0.5, 0.3, 0.2, 0.12)):
    """Leave one method family out; fit STAPLE with exponents ``tau * w`` (and the weighted vote) on the rest of the
    already-aligned maps; ask how much probability each fit gives to what the held-out scheme's maps actually say.
    Returns per-tau held-out log-likelihood / Brier, the vote's, the best tau, and reliability-curve data."""
    from .core import staple
    pop = S.pop
    D = full.D
    w = weights(raters)
    schemes = list(dict.fromkeys(r.family for r in raters))   # held-out unit = a whole method family
    res = {"taus": list(taus), "staple_ll": [], "staple_brier": [], "vote_ll": 0.0, "vote_brier": 0.0,
           "pred_ll": 0.0, "pred_brier": 0.0}
    conf = {t: ([], [], []) for t in taus}
    vconf = ([], [], [])
    W0 = full.res.W
    for t in taus:
        ll = br = 0.0
        for s in schemes:
            keep = np.array([r.family != s for r in raters])
            out = ~keep
            fs = staple(D[keep], S.k, pop, w=w[keep] * t, init=W0, iters=150, tol=1e-6)
            for j in np.flatnonzero(out):
                a, b, pj = _holdout_scores(fs.W, D[j], pop)
                ll += a * w[j]
                br += b * w[j]
                conf[t][0].append(fs.W.max(1))
                conf[t][1].append(D[j] == fs.W.argmax(1))
                conf[t][2].append(pop * w[j])
            if t == taus[0]:
                V = majority(D[keep], S.k, w[keep])
                tb = np.tensordot(w[keep] / w[keep].sum(), fs.theta, 1)   # average rater's confusion matrix
                Pp = fs.W @ tb      # STAPLE posterior predictive: what a typical new method would say
                for j in np.flatnonzero(out):
                    a, b, _ = _holdout_scores(Pp, D[j], pop)
                    res["pred_ll"] += a * w[j]
                    res["pred_brier"] += b * w[j]
                for j in np.flatnonzero(out):
                    a, b, _ = _holdout_scores(V, D[j], pop)
                    res["vote_ll"] += a * w[j]
                    res["vote_brier"] += b * w[j]
                    vconf[0].append(V.max(1))
                    vconf[1].append(D[j] == V.argmax(1))
                    vconf[2].append(pop * w[j])
        res["staple_ll"].append(ll / w.sum())
        res["staple_brier"].append(br / w.sum())
    res["vote_ll"] /= w.sum()
    res["vote_brier"] /= w.sum()
    res["pred_ll"] /= w.sum()
    res["pred_brier"] /= w.sum()
    best = int(np.argmax(res["staple_ll"]))
    res["tau"] = taus[best]

    def curve(c):
        x, y, z = (np.concatenate(v) for v in c)
        bins = np.linspace(0, 1, 11)
        idx = np.clip(np.digitize(x, bins) - 1, 0, 9)
        return [(float((x * z)[idx == b].sum() / z[idx == b].sum()), float((y * z)[idx == b].sum() / z[idx == b].sum()),
                 float(z[idx == b].sum() / z.sum())) for b in range(10) if z[idx == b].sum() > 0]

    res["curve_raw"] = curve(conf[taus[0]])
    res["curve_tau"] = curve(conf[taus[best]])
    res["curve_vote"] = curve(vconf)
    return res
