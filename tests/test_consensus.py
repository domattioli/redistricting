"""STAPLE consensus maps (added 2026-12-03): alignment, vote and the usable-map repair on small grids.

In short (for people): checks that maps with shuffled district numbers are lined up correctly, that the vote follows
what most maps say, and that the finished consensus map has each district in one piece and balanced.

For AI agents (detailed): ``align`` (Hungarian on shared population), ``staple`` (multi-label EM) on a 6x6 grid with
noisy copies of one plan, and ``polish``/``balance_by_vote`` keeping contiguity and balance.
"""
import numpy as np

from redistricting_addons.consensus import align, balance_by_vote, polish, staple
from redistricting_addons.ensemble import grid_graph
from redistricting_addons.plans_census import _adj, extra_pieces


def _truth():
    return (np.arange(36) % 6 >= 3).astype(np.int64)  # left half / right half


def test_align_undoes_renumbering():
    g = grid_graph(6, 6)
    t = _truth()
    assert np.array_equal(align(1 - t, t, g.pop.astype(float), 2), t)


def test_staple_recovers_truth_from_noisy_maps():
    g = grid_graph(6, 6)
    t = _truth()
    rng = np.random.default_rng(0)
    maps = []
    for _ in range(7):
        m = t.copy()
        flip = rng.random(36) < 0.2
        m[flip] = 1 - m[flip]
        maps.append(m)
    D = np.stack(maps)
    vote = (D.mean(0) > 0.5).astype(np.int64)  # consensus() starts STAPLE from the weighted vote
    W, acc = staple(D, np.ones(7), g.pop.astype(float), 2, vote)
    assert np.mean(W.argmax(1) == t) >= 0.95 and min(acc) > 0.6


def test_balance_by_vote_and_polish_keep_maps_usable():
    g = grid_graph(10, 10)
    lab = (np.arange(100) % 10 >= 3).astype(np.int64)  # 30 / 70
    votes = np.zeros((100, 2))
    votes[np.arange(100), (np.arange(100) % 10 >= 5).astype(int)] = 1.0  # maps say 50 / 50
    adj = _adj(g)
    out, _, _ = balance_by_vote(adj, lab, g.pop, 2, votes, tol=0.0)
    pops = np.bincount(out, weights=g.pop, minlength=2)
    assert pops[0] == pops[1] and extra_pieces(adj, out, 2) == 0
    out2, _ = polish(g, out, votes, steps=200, tol=0.0)
    assert extra_pieces(adj, out2, 2) == 0
    assert np.bincount(out2, weights=g.pop, minlength=2)[0] == 50
    assert (votes[np.arange(100), out2]).sum() >= (votes[np.arange(100), out]).sum()


def test_flow_balance_passes_surplus_along():
    from redistricting_addons.consensus import flow_balance
    g = grid_graph(9, 3)  # 3 rows of 9 cells; districts are bands of 3 columns
    col = np.arange(27) % 9
    lab = col // 3
    lab[col == 3] = 0  # 0 has 12, 1 has 6, 2 has 9: 0 can only pass its surplus to 1
    votes = np.full((27, 3), 1 / 3)
    out, n = flow_balance(g, lab, votes, tol=0.0)
    assert n >= 1
    assert list(np.bincount(out, weights=g.pop, minlength=3)) == [9, 9, 9]
    assert extra_pieces(_adj(g), out, 3) == 0
