"""Consensus map: one district map agreed by many computer-drawn maps (STAPLE vote), made usable (added 2026-12-02).

In short (for people): every neutral scheme (plain ReCom, counties whole, ZIP areas whole, towns whole, school
districts whole, rivers & ridges, watersheds) has stored maps drawn by computer on real Census borders. Human-drawn
maps (the official ones) are left out. District numbers mean nothing from one map to the next, so each map is first
renumbered to line up with the others (the pairing that shares the most people). Then each block group goes to the
district most maps put it in. Maps that agree with the rest more often get a bigger say: this is STAPLE, the method
medical imaging uses to merge several doctors' outlines of the same organ into one. Finally the result is made
usable (each district one piece, within 1% of equal population), moving first the block groups the maps were least
sure of, and then tidied by re-splitting neighbouring pairs of districts whenever that makes more maps agree. Every
block group gets an agreement score: the share of the vote its district won.

For AI agents (detailed):
- Inputs per state: ``site/data/ensembles/maps/<ST><suffix>.json`` for each scheme in ``SCHEMES`` (Census-graph
  variants), maps ``typical`` and each ``final`` (3 per scheme). Optional ``--with solver sci`` adds the Fair Lines
  map (``plans/<ST>.solver.census.json``) and both social-ties maps; ``official`` is never used.
- Each scheme has the same total prior weight (its maps share it), so a scheme with more stored maps does not win
  by count.
- Alignment: Hungarian matching (``scipy.optimize.linear_sum_assignment``) of each map's districts to the current
  consensus by shared population; iterated with the vote until labels stop changing (at most ``rounds``).
- STAPLE (Warfield, Zou & Wells 2004, multi-label form): per map j a k x k confusion matrix theta_j[true, said],
  population-weighted, smoothed; E-step W_i(l) proportional to prior(l) x prod_j theta_j[l, D_ij]^(w_j) (w_j = the
  scheme weight share), M-step theta_j from W. Done in log space. Majority vote (plain weighted count) is also
  computed; ``method`` in the output says which labels were used (STAPLE by default, ``--vote`` for plain).
- Repair: ``seed_empty`` (a district number the vote left empty is regrown from the units that voted for it most),
  ``plans_census.make_contiguous``, ``balance_by_vote`` (tol 0.009; moves the units with the highest vote for the
  receiving district first), then ``resplit_pairs`` + ``balance_by_vote`` alternated up to 5 times while above 0.9%.
  Before that loop, ``flow_balance`` (pass the surplus along: re-split the worst district with a neighbour so it gets
  exactly an ideal share and the neighbour the rest) runs when single-unit moves leave a district above 0.9%.
  Two starts are repaired: the vote itself and ``priced_vote`` (a per-district price, raised while the district is too
  full, so the vote is near-balanced before repair); the usable one with more agreement is kept (``repair_start``,
  ``repair_tries``). If neither is usable, ``fallback_from`` names the aligned input map with the highest STAPLE
  accuracy, which is used instead (a stored, audited map; none needed as of 2026-12-03). ``repair_moved_units``/``repair_moved_pop`` say how
  much the repair changed.
- Polish (``polish``, 3000 steps): merge two neighbouring districts, re-split by a random spanning tree weighted
  1 + 20 x co-vote per link (``ensemble._bipartition``, tol 0.009), keep it only if population-weighted agreement
  rises. Contiguity and balance are kept by construction. ``polish_accepted`` counts kept steps.
- Output ``site/data/consensus/<ST>.staple.census.json``: ``labels``, ``agree`` (per unit, share of the weighted vote for its
  final district, 2 decimals), ``agree_mean_pop`` (population-weighted mean), ``inputs`` (name, scheme, STAPLE
  accuracy = population-weighted share of units where that map matches the consensus), seats (pres2020),
  ``max_dev_pct``, ``pieces``. ``python -m redistricting_addons.consensus [--states ..] [--workers N]``.
"""
from __future__ import annotations

import argparse
import json
from multiprocessing import Pool

import numpy as np
from scipy.optimize import linear_sum_assignment

from .ensemble import ROOT, contiguous, load_state
from .plans_census import _adj, balance, extra_pieces, make_contiguous, resplit_pairs

OUT = ROOT / "site" / "data" / "consensus"
MAPS = ROOT / "site" / "data" / "ensembles" / "maps"
SCHEMES = {  # scheme -> stored-maps suffix (Census graph)
    "recom": ".census", "counties": ".county20.census", "zip": ".zip20.census", "towns": ".town20.census",
    "schools": ".school20.census", "nature": ".nature20.census", "watersheds": ".huc20.census",
}


def inputs(st, extra=(), maps=None):
    """[(name, scheme, labels)] for one state; human-drawn official maps are never included.
    ``maps`` (added 2026-12-03): another stored-maps folder, e.g. state-senate maps (``legislative.py``)."""
    out = []
    for scheme, suf in SCHEMES.items():
        p = (maps or MAPS) / f"{st}{suf}.json"
        if not p.exists():
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        out.append((f"{scheme} typical", scheme, d["typical"]))
        for i, f in enumerate(d.get("final", []), 1):
            out.append((f"{scheme} final {i}", scheme, f))
    if "solver" in extra:
        p = ROOT / "site" / "data" / "plans" / f"{st}.solver.census.json"
        if p.exists():
            out.append(("Fair Lines", "solver", json.loads(p.read_text(encoding="utf-8"))["labels"]))
    if "sci" in extra:
        for v in ("adjusted.compact", "zcta"):
            p = ROOT / "site" / "data" / "sci" / "districts" / f"{st}.{v}.census.json"
            if p.exists():
                out.append((f"social ties {v}", "sci", json.loads(p.read_text(encoding="utf-8"))["labels"]))
    return [(n, s, np.asarray(l, np.int64)) for n, s, l in out]


def align(lab, ref, pop, k):
    """Renumber ``lab`` so its districts match ``ref``'s by most shared population."""
    ov = np.zeros((k, k))
    np.add.at(ov, (lab, ref), pop)
    r, c = linear_sum_assignment(-ov)
    m = np.empty(k, np.int64)
    m[r] = c
    return m[lab]


def staple(D, w, pop, k, init, iters=30, eps=1e-3):
    """Multi-label STAPLE. D: maps x units (aligned labels), w: weight per map. Returns (posterior W, accuracy)."""
    M, n = D.shape
    pw = pop / pop.sum()
    W = np.full((n, k), eps / k)
    W[np.arange(n), init] += 1.0
    W /= W.sum(1, keepdims=True)
    for _ in range(iters):
        prior = (W * pw[:, None]).sum(0) + 1e-12
        logW = np.log(prior)[None, :].repeat(n, 0)
        for j in range(M):
            th = np.full((k, k), eps)  # theta[true, said]
            np.add.at(th.T, D[j], W * pw[:, None])  # th[:, said] += W[i, :] for each unit i with D[j,i]=said
            th /= th.sum(1, keepdims=True)
            logW += w[j] * np.log(th[:, D[j]]).T
        logW -= logW.max(1, keepdims=True)
        Wn = np.exp(logW)
        Wn /= Wn.sum(1, keepdims=True)
        if np.max(np.abs(Wn - W)) < 1e-4:
            W = Wn
            break
        W = Wn
    lab = W.argmax(1)
    acc = [float(pw[D[j] == lab].sum()) for j in range(M)]
    return W, acc


def balance_by_vote(adj, lab, pop, k, votes, tol=0.009, max_moves=200000):
    """Like ``plans_census.balance`` but the unit moved is the one whose vote for the receiving district is highest
    (ties: most links into it), so the repair takes what the maps were least sure of. Returns labels, moves, pop."""
    from .plans_census import _stays_connected
    lab = lab.copy()
    ideal = pop.sum() / k
    dp = np.bincount(lab, weights=pop, minlength=k)
    moves = moved_p = 0
    blocked = set()
    while moves < max_moves:
        dev = dp / ideal - 1
        order = np.argsort(-np.abs(dev))
        if abs(dev[order[0]]) <= tol:
            break
        done = False
        for a in order:
            if abs(dev[a]) <= tol:
                break
            over = dev[a] > 0
            ua = np.flatnonzero(lab == a)
            sub = adj[ua]
            rows = np.repeat(ua, np.diff(sub.indptr))
            nb = lab[sub.indices]
            m = nb != a
            if not m.any():
                continue
            targets = np.unique(nb[m])
            if over:
                b = targets[np.argmin(dp[targets])]
                cand = rows[m][nb[m] == b]
                donor, recv = a, b
            else:
                b = targets[np.argmax(dp[targets])]
                ub = np.flatnonzero(lab == b)
                sb = adj[ub]
                rows_b = np.repeat(ub, np.diff(sb.indptr))
                cand = rows_b[lab[sb.indices] == a]
                donor, recv = b, a
            if (donor, recv) in blocked:
                continue
            uniq, cnt = np.unique(cand, return_counts=True)
            score = votes[uniq, recv] - votes[uniq, donor] + 1e-3 * cnt
            for u in uniq[np.argsort(-score)][:40]:
                if _stays_connected(adj, lab, donor, u):
                    lab[u] = recv
                    dp[donor] -= pop[u]
                    dp[recv] += pop[u]
                    moves += 1
                    moved_p += int(pop[u])
                    done = True
                    break
            if done:
                blocked.clear()
                break
            blocked.add((donor, recv))
        if not done:
            break
    return lab, moves, moved_p


def priced_vote(votes, pop, k, iters=400, eta=0.5):
    """Added: the vote with a population constraint built in. Each district gets a price that rises while it holds
    more than an ideal district's population and falls while it holds less; each unit goes to the district with the
    best log-vote minus price (a Lagrangian / auction step for the capacity-limited assignment). Returns labels; the
    districts are near-equal but not yet connected, so the usual repair follows."""
    ideal = pop.sum() / k
    s = np.log(votes + 1e-3)
    lam = np.zeros(k)
    best, best_dev = None, np.inf
    for it in range(iters):
        lab = (s - lam).argmax(1)
        d = np.bincount(lab, weights=pop, minlength=k) / ideal - 1
        md = float(np.max(np.abs(d)))
        if md < best_dev:
            best, best_dev = lab, md
        if md < 0.005:
            break
        lam += eta * d * (0.995 ** it)
    return best


def seed_empty(adj, lab, pop, k, votes):
    """Added: a district number the vote gave no unit to is regrown from the unit that voted for it most, adding the
    neighbouring unit with the highest vote for it until it holds an ideal district's population. Other districts may
    be left in pieces; ``make_contiguous`` and the balance after it repair that."""
    import heapq
    lab = lab.copy()
    ideal = pop.sum() / k
    for l in range(k):
        if np.any(lab == l):
            continue
        s = int(np.argmax(votes[:, l]))
        got, total, seen, heap = [], 0.0, {s}, [(-votes[s, l], s)]
        while heap and total < ideal:
            _, u = heapq.heappop(heap)
            if np.count_nonzero(lab == lab[u]) <= 1:
                continue  # never empty another district
            got.append(u)
            total += pop[u]
            lab[u] = l
            for v in adj.indices[adj.indptr[u]:adj.indptr[u + 1]]:
                if v not in seen:
                    seen.add(v)
                    heapq.heappush(heap, (-votes[v, l], int(v)))
    return lab


def flow_balance(g, lab, votes, tol=0.009, rounds=2000, seed=0, tries=8):
    """Added 2026-12-03 (CA and TX stuck at 7-11%): pass the surplus along. The district furthest from the ideal is
    merged with the neighbour that would end up closest to the ideal, and the pair is re-split by a co-vote-weighted
    random spanning tree so the first district gets exactly an ideal share (within ``tol``) and the neighbour takes
    whatever is left. Repeated, the error moves across the map until it evens out. Both stay one piece. Of ``tries``
    trees the cut with the most agreement is kept. Returns labels and the number of re-splits."""
    from .ensemble import _descendants, _region, _subtree_pops, _tree
    rng = np.random.default_rng(seed)
    lab = lab.copy()
    k = int(lab.max()) + 1
    pop = g.pop.astype(float)
    ideal = pop.sum() / k
    lo, hi = ideal * (1 - tol), ideal * (1 + tol)
    e0, e1 = g.edges[:, 0], g.edges[:, 1]
    wfull = 1.0 + 20.0 * (votes[e0] * votes[e1]).sum(1)
    done = 0
    last = {}
    for _ in range(rounds):
        dp = np.bincount(lab, weights=pop, minlength=k)
        dev = dp / ideal - 1
        if np.max(np.abs(dev)) <= tol:
            break
        moved = False
        for a in np.argsort(-np.abs(dev)):
            if abs(dev[a]) <= tol:
                break
            m = (lab[e0] == a) != (lab[e1] == a)
            m &= (lab[e0] == a) | (lab[e1] == a)
            nbs = np.unique(np.where(lab[e0[m]] == a, lab[e1[m]], lab[e0[m]]))
            nbs = [b for b in nbs if last.get(int(b)) != int(a)]  # do not hand it straight back
            for b in sorted(nbs, key=lambda b: abs(dp[a] + dp[b] - 2 * ideal)):
                mask = (lab == a) | (lab == b)
                nodes, eu, ev, em = _region(g, mask)
                pn = pop[nodes]
                best, best_s = None, -1.0
                for _t in range(tries):
                    tr = _tree(nodes.size, eu, ev, wfull[em], rng)
                    if tr is None:
                        break
                    order, pred, sub = _subtree_pops(tr, pn)
                    sub = np.asarray(sub)
                    other = sub[order[0]] - sub
                    for inside_is_a in (True, False):
                        part = sub if inside_is_a else other
                        cand = np.flatnonzero((part >= lo) & (part <= hi))
                        cand = cand[cand != order[0]]
                        for v in cand[rng.permutation(cand.size)[:5]]:
                            side = np.asarray(_descendants(order, pred, int(v), nodes.size), bool)
                            sa = side if inside_is_a else ~side
                            s = float((pn * np.where(sa, votes[nodes, a], votes[nodes, b])).sum())
                            if s > best_s:
                                best, best_s = sa, s
                if best is None:
                    continue
                lab[nodes[best]] = a
                lab[nodes[~best]] = b
                last[int(a)] = int(b)
                done += 1
                moved = True
                break
            if moved:
                break
        if not moved:
            break
    return lab, done


def polish(g, lab, votes, steps=3000, tol=0.009, seed=0, strength=20.0):
    """Hill-climb that keeps every district one piece and within ``tol``: pick two neighbouring districts, merge them,
    re-split by a random spanning tree that prefers to keep together units the maps put together (edge weight
    1 + strength x co-vote), keep the new pair only if more population sits in its voted district. Returns labels
    and the number of accepted steps."""
    from .ensemble import _bipartition, _region
    rng = np.random.default_rng(seed)
    lab = lab.copy()
    k = int(lab.max()) + 1
    pop = g.pop.astype(float)
    ideal = pop.sum() / k
    e0, e1 = g.edges[:, 0], g.edges[:, 1]
    co = (votes[e0] * votes[e1]).sum(1)  # chance the maps put both ends of each link together
    wfull = 1.0 + strength * co
    gain = 0
    for _ in range(steps):
        cut = np.flatnonzero(lab[e0] != lab[e1])
        if not cut.size:
            break
        i = cut[rng.integers(cut.size)]  # random cut link: pairs with long shared borders come up more often
        a, b = int(lab[e0[i]]), int(lab[e1[i]])
        mask = (lab == a) | (lab == b)
        nodes, eu, ev, em = _region(g, mask)
        side = _bipartition(nodes.size, eu, ev, wfull[em], pop[nodes], ideal, tol, rng, tries=20)
        if side is None:
            continue
        old = (pop[nodes] * votes[nodes, lab[nodes]]).sum()
        s1 = (pop[nodes] * np.where(side, votes[nodes, a], votes[nodes, b])).sum()
        s2 = (pop[nodes] * np.where(side, votes[nodes, b], votes[nodes, a])).sum()
        if max(s1, s2) > old + 1e-9:
            x, y = (a, b) if s1 >= s2 else (b, a)
            lab[nodes[side]] = x
            lab[nodes[~side]] = y
            gain += 1
    return lab, gain


def consensus(st, extra=(), use_vote=False, rounds=10, repair="vote", polish_steps=10000, k=None, maps=None, out_dir=None,
              tol=0.01):
    """``k``, ``maps``, ``out_dir`` (added 2026-12-03, defaults unchanged): another number of districts, stored-maps
    folder and output folder, used by ``legislative.py`` for state-senate maps. ``tol`` (added 2026-12-04, default 1%):
    allowed population deviation; the repair aims at 0.9 x ``tol`` (0.9% by default; 4.5% for state houses at 5%)."""
    g = load_state(ROOT / "site" / "data" / f"{st}.json", graph="census", sci=False)
    if k is not None:
        g.k = k
    k = g.k
    if k < 2:
        return None
    ins = [x for x in inputs(st, extra, maps) if len(x[2]) == g.n]
    if len(ins) < 2:
        return None
    pop = g.pop.astype(float)
    schemes = sorted({s for _, s, _ in ins})
    per = {s: sum(1 for _, t, _ in ins if t == s) for s in schemes}
    w = np.array([1.0 / per[s] for _, s, _ in ins])  # each scheme the same total say
    L = np.stack([l for _, _, l in ins])
    # start from the map that agrees most with the others (medoid after pairwise alignment)
    sc = [sum(pop[align(L[b], L[a], pop, k) == L[a]].sum() for b in range(len(L)) if b != a) for a in range(len(L))]
    ref = L[int(np.argmax(sc))].copy()
    for _ in range(rounds):
        D = np.stack([align(l, ref, pop, k) for l in L])
        votes = np.zeros((g.n, k))
        for j in range(len(D)):
            votes[np.arange(g.n), D[j]] += w[j]
        vote_lab = votes.argmax(1)
        W, acc = staple(D, w, pop, k, vote_lab)
        new = vote_lab if use_vote else W.argmax(1)
        if np.array_equal(new, ref):
            break
        ref = new
    votes /= votes.sum(1, keepdims=True)
    raw = ref.copy()
    adj = _adj(g)
    ideal = g.pop.sum() / k
    t = 0.9 * tol  # repair target (0.009 by default)
    tp = t * 100

    def repaired(lab0):
        """seed_empty, make_contiguous, vote-aware balance, then pair re-splits while they help."""
        lab = seed_empty(adj, lab0, g.pop, k, votes)  # added: no district number may be left empty
        lab, mu, mp = make_contiguous(adj, lab, g.pop, k)
        if repair == "vote":  # added: move the units the maps were least sure of first
            lab, bm, bp = balance_by_vote(adj, lab, g.pop, k, votes, tol=t)
        else:
            lab, bm, bp = balance(adj, lab, g.pop, k, tol=t)
        dev = float(np.max(np.abs(np.bincount(lab, weights=g.pop, minlength=k) / ideal - 1)) * 100)
        rs = 0
        if dev > tp:  # added: pass the surplus along when single-unit moves are boxed in
            lab, fl = flow_balance(g, lab, votes, tol=t)
            lab, bm2, bp2 = balance_by_vote(adj, lab, g.pop, k, votes, tol=t)
            rs, bm, bp = rs + fl, bm + bm2, bp + bp2
            dev = float(np.max(np.abs(np.bincount(lab, weights=g.pop, minlength=k) / ideal - 1)) * 100)
        for r in range(6):  # alternate the two repairs while they still make progress
            if dev <= tp:
                break
            lab, r2 = resplit_pairs(g, lab, k, tol=t, seed=r)
            lab, bm2, bp2 = balance_by_vote(adj, lab, g.pop, k, votes, tol=t)
            rs, bm, bp = rs + r2, bm + bm2, bp + bp2
            dev2 = float(np.max(np.abs(np.bincount(lab, weights=g.pop, minlength=k) / ideal - 1)) * 100)
            if dev2 >= dev - 1e-6:
                dev = dev2
                break
            dev = dev2
        ok = dev <= tp and not extra_pieces(adj, lab, k) and len(np.unique(lab)) == k
        score = float((pop * votes[np.arange(g.n), lab]).sum() / pop.sum())
        return {"lab": lab, "dev": dev, "ok": ok, "score": score, "mu": mu + bm, "mp": mp + bp, "rs": rs}

    tries = {"vote": repaired(raw), "priced vote": repaired(priced_vote(votes, pop, k))}
    good = {n: r for n, r in tries.items() if r["ok"]}
    fallback = None
    if good:
        start_from = max(good, key=lambda n: good[n]["score"])
        best = good[start_from]
        lab, dev = best["lab"], best["dev"]
        mu, mp, resplit = best["mu"], best["mp"], best["rs"]
    else:
        # last resort, always usable: the input map that agrees most with the vote, then polished below
        start_from = "input map"
        j = int(np.argmax(acc))
        lab = D[j].copy()
        fallback = ins[j][0]
        mu = mp = resplit = 0
        dev = float(np.max(np.abs(np.bincount(lab, weights=g.pop, minlength=k) / ideal - 1)) * 100)
    bm = bp = 0
    polished = 0
    if polish_steps and dev <= tol * 100:  # added: merge-and-resplit steps that only raise agreement
        lab, polished = polish(g, lab, votes, polish_steps, tol=t)
        dev = float(np.max(np.abs(np.bincount(lab, weights=g.pop, minlength=k) / ideal - 1)) * 100)
    agree = votes[np.arange(g.n), lab]
    e = g.elections.get("pres2020")
    seats = None
    if e is not None:
        D_ = np.bincount(lab, weights=e["d"], minlength=k)
        R_ = np.bincount(lab, weights=e["r"], minlength=k)
        seats = int(np.sum(D_ > R_))
    out = {"v": 1, "abbr": st, "districts": k, "labels": lab.tolist(), "agree": np.round(agree, 2).tolist(),
           "agree_mean_pop": round(float((agree * pop).sum() / pop.sum()), 3),
           "agree_raw_mean_pop": round(float((votes[np.arange(g.n), raw] * pop).sum() / pop.sum()), 3),
           "inputs": [{"name": n, "scheme": s, "weight": round(float(w[j]), 3), "accuracy": round(acc[j], 3)}
                      for j, (n, s, _) in enumerate(ins)],
           "schemes": schemes, "seats_d_pres2020": seats, "max_dev_pct": round(dev, 3),
           "pieces": extra_pieces(adj, lab, k), "contiguous": bool(contiguous(g, lab, k)),
           "repair_moved_units": int(mu + bm), "repair_moved_pop": int(mp + bp),
           "repair_changed_pop_pct": round(float(pop[lab != raw].sum() / pop.sum() * 100), 2),
           **({"resplit_pairs": resplit} if resplit else {}), "polish_accepted": polished,
           **({"fallback_from": fallback} if fallback else {}), "repair_start": start_from,
           "repair_tries": {n: {"usable": r["ok"], "agree": round(r["score"], 3), "max_dev_pct": round(r["dev"], 3)}
                            for n, r in tries.items()},
           "method": ("weighted majority vote" if use_vote else "STAPLE") +
                     " over Hungarian-aligned neutral maps, then made one piece per district and within 0.9%"
                     + (f" (tolerance {tol:.0%})" if tol != 0.01 else ""),
           **({"tol": tol} if tol != 0.01 else {})}
    (out_dir or OUT).mkdir(parents=True, exist_ok=True)
    ((out_dir or OUT) / f"{st}.staple.census.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    return {k_: v for k_, v in out.items() if k_ not in ("labels", "agree", "inputs")}


def _job(args):
    try:
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass
    st, extra, vote = args
    try:
        return st, consensus(st, extra, vote)
    except Exception as ex:  # noqa: BLE001
        return st, {"error": repr(ex)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--states", nargs="*")
    ap.add_argument("--with", dest="extra", nargs="*", default=[], choices=["solver", "sci"])
    ap.add_argument("--vote", action="store_true", help="plain weighted majority vote instead of STAPLE")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args(argv)
    sts = a.states or sorted(p.stem for p in (ROOT / "site" / "data").glob("[A-Z][A-Z].json") if p.stem.isupper())
    with Pool(a.workers) as pool:
        for st, r in pool.imap_unordered(_job, [(s, tuple(a.extra), a.vote) for s in sts]):
            if r:
                print(st, json.dumps(r), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
