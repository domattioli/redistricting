"""Starts that use no mesh size function. A new method has to beat these.

Every function has the interface of the study, ``start(state, seed) -> labels``, and makes only the start; the last
steps are ``common.finish`` and ``common.polish`` for all of them. ``seed`` counts from 0.
"""
from __future__ import annotations

import numpy as np
from scipy import sparse

from redistricting.solver import lloyd_power

from .common import State

TURNS = 8  # rcb: this many different directions of the first cut


def _lengths(state: State) -> sparse.csr_matrix:
    """Distance between the centres of neighbours, as ``redistricting.solver.partition`` makes it."""
    pair = sparse.triu(state.adj, 1).tocoo()
    km = np.linalg.norm(state.xy_km[pair.row] - state.xy_km[pair.col], axis=1) + 1e-6
    return sparse.csr_matrix((km, (pair.row, pair.col)), shape=state.adj.shape)


def rcb_start(state: State, seed: int) -> np.ndarray:
    """B1. Balanced centroidal cells of ``redistricting.solver``, from a recursive bisection.

    Seed 0 is the plain bisection; the next ones turn its cuts, and after ``TURNS`` seeds the directions repeat.
    """
    rng = np.random.default_rng([seed, 0])
    return lloyd_power(state.xy_km, state.pop.astype(float), state.k, rng, graph=_lengths(state), init="rcb",
                       turn=np.pi * (seed % TURNS) / TURNS)[0]


def random_start(state: State, seed: int) -> np.ndarray:
    """B2. The same from random centres, drawn in proportion to people."""
    rng = np.random.default_rng([seed, 1])
    return lloyd_power(state.xy_km, state.pop.astype(float), state.k, rng, graph=_lengths(state), init="random")[0]


def metis_start(state: State, seed: int, county_km: float = 0.0, recursive: bool = True,
                ufactor: int = 1) -> np.ndarray:
    """B3. METIS on the block-group graph: equal people, shortest real borders between districts.

    ``county_km`` is an extra price for every pair of neighbours in the same county that is separated, so that
    districts follow county lines. A water link has the price of 10 m of border. ``recursive`` halves the state again
    and again; on the tuning states this gave shorter borders than METIS's direct cut in ``k`` parts.
    """
    import pymetis

    pairs = np.vstack([state.edges, state.water_links])
    price = np.r_[state.border_km, np.full(len(state.water_links), 0.01)]
    price = price + county_km * (state.county[pairs[:, 0]] == state.county[pairs[:, 1]])
    graph = sparse.csr_matrix((np.tile(price, 2), (np.r_[pairs[:, 0], pairs[:, 1]], np.r_[pairs[:, 1], pairs[:, 0]])),
                              shape=(state.n, state.n))
    whole = np.maximum(1, np.round(graph.data * min(1000.0, 1e9 / graph.data.sum()))).astype(np.int64)
    options = pymetis.Options(seed=seed + 1, ufactor=ufactor)  # thousandths from equal; ``finish`` does the rest
    if not recursive:
        options.contig = 1
    links = pymetis.CSRAdjacency(graph.indptr.astype(np.int64), graph.indices.astype(np.int64))
    parts = pymetis.part_graph(state.k, links, vweights=state.pop.astype(np.int64), eweights=whole, recursive=recursive,
                               options=options)[1]
    return np.asarray(parts, np.int64)


def metis_county_start(state: State, seed: int) -> np.ndarray:
    """B3 with county lines: a method without elements that respects counties too, for a fair comparison with
    elements that may not cross a county line."""
    return metis_start(state, seed, county_km=5.0)


def rough_start(state: State, seed: int) -> np.ndarray:
    """B0, the control. Every unit joins the nearest of ``k`` random units; people are not equal at all.

    A bad start on purpose: what is left of its handicap after the last steps shows how much a start can matter.
    """
    rng = np.random.default_rng([seed, 2])
    centres = state.xy_km[rng.choice(state.n, state.k, replace=False, p=state.pop / state.pop.sum())]
    return np.argmin(((state.xy_km[:, None, :] - centres[None, :, :]) ** 2).sum(axis=2), axis=1)


STARTS = {
    "rough": rough_start,
    "rcb": rcb_start,
    "random": random_start,
    "metis": metis_start,
    "metis-county": metis_county_start,
}
