"""STAPLE for district maps: every map-drawing method is a rater annotating one hidden "true" map.

In short (for people): STAPLE (Warfield, Zou & Wells 2004, IEEE TMI 23(7)) was made to merge several doctors'
outlines of the same organ into one best estimate, while also estimating how reliable each doctor is. Here the
"doctors" are map-drawing methods (neutral ReCom samplers, the mesh solver, social-ties maps, ...), the "organ" is
the district each block group belongs to, and the output is, for every block group, a probability of belonging to
each district (``W[unit, district]``) plus, for every method, a confusion matrix ``theta[true, said]``. A map that
was left out of the fit (e.g. the enacted map) can then be scored against the fused estimate.

For AI agents (detailed):
- ``align``: district numbers are arbitrary, so every map is renumbered to a reference by the population-weighted
  Hungarian matching (``scipy.optimize.linear_sum_assignment``). The fused truth is therefore defined only up to a
  permutation of district numbers and is conditional on the reference (see ``fuse`` and ``stability`` in
  ``mapstaple.experiments``).
- ``staple``: multi-label EM. E-step ``W[i,l] ~ prior[l] * prod_j theta_j[l, D_ji] ** w_j``; M-step
  ``theta_j[l,s] = sum_i p_i W[i,l] [D_ji = s] / sum_i p_i W[i,l]`` (p = population weight, or 1). ``w_j`` are
  exponents (1 = classic STAPLE; 1/m for each of m maps from one scheme = tempered, to blunt correlated raters).
  Returns posterior ``W`` (soft labels, the object of interest), ``theta``, ``prior`` and the log-likelihood trace.
- ``score_rater``: one M-step for a rater that was NOT in the fit, against a fixed ``W`` (held-out scoring).
- ``edge_staple``: label-free version. Each map says, for each pair of neighbouring units, "same district" or
  "different district"; binary STAPLE (sensitivity p_j, specificity q_j per map) gives P(boundary) per edge. It needs
  no alignment, so it is immune to label switching.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import linear_sum_assignment

__all__ = ["align", "agreement", "majority", "staple", "fuse", "score_rater", "entropy", "edge_staple",
           "StapleResult", "FuseResult"]


def align(lab, ref, pop, k):
    """Renumber ``lab`` so its districts match ``ref``'s by most shared population (Hungarian)."""
    lab = np.asarray(lab, np.int64)
    ov = np.zeros((k, k))
    np.add.at(ov, (lab, np.asarray(ref, np.int64)), pop)
    r, c = linear_sum_assignment(-ov)
    m = np.empty(k, np.int64)
    m[r] = c
    return m[lab]


def agreement(a, b, pop, k):
    """Population share placed in the same district by two maps after optimal renumbering (label-free in effect)."""
    return float(pop[align(a, b, pop, k) == b].sum() / pop.sum())


def majority(D, k, w=None):
    """Weighted vote shares V[unit, district] for aligned maps ``D`` (maps x units)."""
    M, n = D.shape
    w = np.ones(M) if w is None else np.asarray(w, float)
    V = np.zeros((n, k))
    for j in range(M):
        V[np.arange(n), D[j]] += w[j]
    return V / w.sum()


def entropy(W, k=None):
    """Normalised Shannon entropy per unit, 0 = certain, 1 = uniform over all ``k`` districts."""
    k = W.shape[1] if k is None else k
    if k < 2:
        return np.zeros(len(W))     # one district: nothing to be unsure about, and log(1) = 0 cannot divide
    P = np.clip(W, 1e-300, 1)
    return -(W * np.log(P)).sum(1) / np.log(k)


@dataclass
class StapleResult:
    W: np.ndarray            # (n, k) posterior P(true district = l | all maps)
    theta: np.ndarray        # (M, k, k) theta[j, true, said]
    prior: np.ndarray        # (k,)
    loglik: list = field(default_factory=list)
    iters: int = 0

    @property
    def labels(self):
        return self.W.argmax(1)

    def sensitivity(self):
        """(M, k) diag of each confusion matrix: P(rater says l | truth is l)."""
        return np.einsum("jll->jl", self.theta)


def _m_step(D, W, uw, k, eps):
    M = D.shape[0]
    th = np.full((M, k, k), eps)
    Wu = W * uw[:, None]
    for j in range(M):
        np.add.at(th[j].T, D[j], Wu)           # th[j][:, said] += W[i, :] * uw_i
    th /= th.sum(2, keepdims=True)
    return th


def staple(D, k, pop=None, w=None, init=None, iters=200, tol=1e-7, eps=1e-6, fixed_prior=None):
    """Multi-label STAPLE on aligned maps ``D`` (M x n). ``pop`` weights units in the M-step (None = unweighted).
    ``init``: initial W (n x k) or hard labels; default = weighted vote. Returns ``StapleResult``."""
    D = np.asarray(D, np.int64)
    M, n = D.shape
    w = np.ones(M) if w is None else np.asarray(w, float)
    uw = np.ones(n) if pop is None else np.asarray(pop, float) / np.mean(pop)
    if init is None:
        W = majority(D, k, w)
    elif np.ndim(init) == 1:
        W = np.full((n, k), 1e-3 / k)
        W[np.arange(n), np.asarray(init)] += 1
        W /= W.sum(1, keepdims=True)
    else:
        W = np.asarray(init, float).copy()
    ll = []
    for it in range(iters):
        th = _m_step(D, W, uw, k, eps)
        prior = fixed_prior if fixed_prior is not None else (W * uw[:, None]).sum(0) / uw.sum() + 1e-12
        logW = np.tile(np.log(prior), (n, 1))
        for j in range(M):
            logW += w[j] * np.log(th[j][:, D[j]]).T
        mx = logW.max(1, keepdims=True)
        Z = np.exp(logW - mx)
        s = Z.sum(1, keepdims=True)
        ll.append(float((uw * (np.log(s[:, 0]) + mx[:, 0])).sum()))
        Wn = Z / s
        delta = np.max(np.abs(Wn - W))
        W = Wn
        if it > 2 and delta < tol:
            break
    th = _m_step(D, W, uw, k, eps)
    prior = fixed_prior if fixed_prior is not None else (W * uw[:, None]).sum(0) / uw.sum()
    return StapleResult(W=W, theta=th, prior=prior, loglik=ll, iters=it + 1)


def score_rater(lab, W, pop=None, eps=1e-6):
    """Held-out scoring: the STAPLE confusion matrix of one map against a fixed posterior ``W`` (one M-step), plus
    expected accuracy = population share whose (soft) true district the map gets right, and per-district
    sensitivity. ``lab`` must already be aligned to ``W``'s numbering."""
    n, k = W.shape
    uw = np.ones(n) if pop is None else np.asarray(pop, float)
    th = _m_step(np.asarray(lab, np.int64)[None], W, uw, k, eps)[0]
    ea = float((uw * W[np.arange(n), lab]).sum() / uw.sum())
    return {"theta": th, "expected_accuracy": ea, "sensitivity": np.diag(th).copy()}


@dataclass
class FuseResult:
    res: StapleResult
    D: np.ndarray            # aligned maps
    vote: np.ndarray         # (n, k) weighted vote shares on the final alignment
    rounds: int
    ref_index: int


def fuse(L, k, pop, w=None, ref=None, rounds=10, method="staple", unit_weight=True, **kw):
    """Alternate (align every map to the current estimate) and (STAPLE / vote) until labels stop changing.
    ``ref``: index of the starting reference map (default: medoid = map most similar to all others)."""
    L = np.asarray(L, np.int64)
    M = len(L)
    if ref is None:
        sc = [sum(agreement(L[b], L[a], pop, k) for b in range(M) if b != a) for a in range(M)]
        ref = int(np.argmax(sc))
    cur = L[ref].copy()
    res = None
    for r in range(rounds):
        D = np.stack([align(l, cur, pop, k) for l in L])
        V = majority(D, k, w)
        if method == "staple":
            res = staple(D, k, pop if unit_weight else None, w=w, **kw)
            new = res.labels
        else:
            new = V.argmax(1)
        if np.array_equal(new, cur):
            break
        cur = new
    if res is None:  # vote only: wrap the vote shares so callers see one type
        res = StapleResult(W=V, theta=_m_step(D, V, pop / pop.mean(), k, 1e-6), prior=V.mean(0))
    return FuseResult(res=res, D=D, vote=V, rounds=r + 1, ref_index=ref)


def edge_staple(C, w=None, iters=300, tol=1e-8, ew=None, p0=0.9, q0=0.9):
    """Binary STAPLE over unit pairs. ``C``: (M, E) 0/1, 1 = the map puts the pair in different districts.
    Returns dict(P = P(true boundary) per edge, p = sensitivity, q = specificity per map, prior)."""
    C = np.asarray(C, float)
    M, E = C.shape
    w = np.ones(M) if w is None else np.asarray(w, float)
    ew = np.ones(E) if ew is None else np.asarray(ew, float)
    P = (w[:, None] * C).sum(0) / w.sum()
    # Maps that all agree on every pair leave one side empty. A tiny share on each side keeps 0/0 out of the sums.
    P = np.clip(P, 1e-9, 1 - 1e-9)
    p = np.full(M, p0)
    q = np.full(M, q0)
    for _ in range(iters):
        p = np.clip(((P * ew) * C).sum(1) / (P * ew).sum(), 1e-6, 1 - 1e-6)
        q = np.clip((((1 - P) * ew) * (1 - C)).sum(1) / ((1 - P) * ew).sum(), 1e-6, 1 - 1e-6)
        f = np.clip((P * ew).sum() / ew.sum(), 1e-6, 1 - 1e-6)
        la = np.log(f) + (w[:, None] * (C * np.log(p)[:, None] + (1 - C) * np.log(1 - p)[:, None])).sum(0)
        lb = np.log(1 - f) + (w[:, None] * ((1 - C) * np.log(q)[:, None] + C * np.log(1 - q)[:, None])).sum(0)
        Pn = 1 / (1 + np.exp(lb - la))
        d = np.max(np.abs(Pn - P))
        P = Pn
        if d < tol:
            break
    return {"P": P, "p": p, "q": q, "prior": f}
