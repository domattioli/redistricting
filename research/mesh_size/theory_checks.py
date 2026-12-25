"""Small checks behind docs/mesh-size/theory.md. No solver settings are tuned here.

    python research/mesh_size/theory_checks.py price            # or seed_cells, cuts, fit, cvt, map, front
    python research/mesh_size/theory_checks.py price --states WI,CO --out price.csv

* ``price``: how much longer does a border get when it must follow whole elements? Random strips are laid over a
  state, and the shortest cut from one side of a strip to the other (maximum flow, km of real border) is computed
  twice: on block groups and on elements. The elements are the ones that districts are made of
  (``elements.build_elements``). They differ in the size rule and in whether they may cross county lines; all variants
  have about the same number of elements. No districts are drawn, so no solver takes part. ``price`` adds up km over
  whole strips, so long borders in the country count most (as in total border length). ``price_per_district`` averages
  over squares of district size around random people, so every district counts the same (as in mean compactness).
  In both, an element belongs to a fixed side when its middle lies there. It may carry a few block groups from one
  fixed side to the other, so a ratio can fall a little below 1. ``price_strict`` does not allow that: it is
  ``price_per_district`` over the squares where no element touches both fixed sides (``strict_share`` of them).
* ``seed_cells``: the same prices for simple elements that ignore the length of real borders (nearest-seed cells), with
  many more lines and size rules. Elements that ignore border lengths gain more from any line, so these numbers are
  upper bounds for the elements of ``price``.
* ``cuts``: which kinds of line does the shortest cut on block groups follow, compared with their share in the strip?
* ``fit``: how well does the size function foretell the size of real equal-people districts, for several smoothing
  lengths, and how much of that size is fixed by the place?
* ``cvt``: people per cell of centroidal Voronoi cells with the density rho and rho^2.
* ``map``: districts drawn on a density-equalising map. ``front``: districts drawn one after another from the edge.

The states are the tuning states of the study. The held-out states run only ``price``, only with ``--held-out`` and the
SHA-256 of the reviewed ``plan.md``, and only when the code of the study is committed as it is.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy import sparse
from scipy.fft import dctn, idctn
from scipy.ndimage import map_coordinates
from scipy.sparse.csgraph import breadth_first_order, connected_components, dijkstra, maximum_flow
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from redistricting.solver import lloyd_power  # noqa: E402
from research.mesh_size.common import finish, load, score  # noqa: E402
from research.mesh_size.elements import build_elements, loads  # noqa: E402
from research.mesh_size.fields import LINES, density, lines, links, size_field, unit_size  # noqa: E402

STORED = tuple(n for n in LINES if n != "cz")  # no commuting-zone file is kept: its source states no clear licence
from research.mesh_size.run import PLAN, commit_now, heldout_states  # noqa: E402

TUNING = ("PA", "WI", "CO", "LA", "MA")


# ---------------------------------------------------------------- shortest cuts through a strip
def strips(state, count, half, seed=5):
    """Signed distance of every unit from a random line, for ``count`` lines. ``half`` is half the strip width."""
    rng, found = np.random.default_rng(seed), []
    for turn in range(100 * count):
        angle = rng.uniform(0, np.pi)
        weight = state.pop if turn % 2 else state.area_km2  # half of the lines go through people, half through land
        x = (state.xy_km - state.xy_km[rng.choice(state.n, p=weight / weight.sum())]) @ [np.cos(angle), np.sin(angle)]
        if min((x > half).sum(), (x < -half).sum()) >= 0.02 * state.n:
            found.append(x)
            if len(found) == count:
                break
    return found


def windows(state, count, seed=5):
    """``count`` squares of about one district, ``(units, distance from the middle line, half strip width)`` each.

    The middle is a random person, so every district gets about the same number of squares, large or small.
    """
    rng, size, found = np.random.default_rng(seed), size_field(state, g=None, units=0), []
    for _ in range(100 * count):
        middle, angle = rng.choice(state.n, p=state.pop / state.pop.sum()), rng.uniform(0, np.pi)
        along, across = [[np.cos(angle), np.sin(angle)], [-np.sin(angle), np.cos(angle)]]
        x, y = ((state.xy_km - state.xy_km[middle]) @ np.array([along, across]).T).T
        inside, half = np.maximum(np.abs(x), np.abs(y)) < 0.75 * size[middle], 0.35 * size[middle]
        if min((x[inside] > half).sum(), (x[inside] < -half).sum()) >= 0.1 * inside.sum() and shortest_cut(state, x, half, units=inside)[0] > 0.1:
            found.append((inside, x, half))
            if len(found) == count:
                break
    return found


def shortest_cut(state, x, half, element=None, units=None, strict=False):
    """``(km, side)`` of the shortest cut that keeps ``x > half`` apart from ``x < -half`` and elements whole.

    ``units`` limits the cut to a part of the state; the rest of the state does not exist then. An element belongs to a
    side when its middle lies there. With ``strict`` every single unit of a side stays there and takes its element along;
    when an element has units on both sides, no cut is possible and the result is ``(nan, None)``.
    """
    element = np.arange(state.n) if element is None else element
    units = np.ones(state.n, bool) if units is None else units
    held = np.bincount(element, units)
    middle = np.bincount(element, np.where(units, x, 0)) / np.maximum(held, 1)
    first, second = middle > half, middle < -half
    if strict:
        first, second = (np.bincount(element, units & (side * x > half)) > 0 for side in (1, -1))
        if (first & second).any():
            return np.nan, None
    node = np.where(first, 0, np.where(second, 1, 2 + np.arange(len(middle))))[element]
    node = np.unique(np.r_[0, 1, node], return_inverse=True)[1][2:]
    pairs = np.vstack([state.edges, state.water_links])
    metres = np.r_[np.maximum(np.rint(1000 * state.border_km), 1), np.ones(len(state.water_links))]
    a, b = node[pairs].T
    n, away = int(node.max()) + 1, (a != b) & units[pairs].all(axis=1)
    a, b, metres = a[away], b[away], metres[away]
    graph = sparse.csr_matrix((np.r_[metres, metres].astype(np.int32), (np.r_[a, b], np.r_[b, a])), (n, n))
    graph.sum_duplicates()
    result = maximum_flow(graph, 0, 1)
    rest = (graph - result.flow).tocsr()
    rest.data = np.maximum(rest.data, 0)
    rest.eliminate_zeros()
    side = np.zeros(n, bool)
    side[breadth_first_order(rest, 0, return_predecessors=False)] = True
    return result.flow_value / 1000, side[node]


def elements(state, h, count, rng, toll=None, border=0.0, rounds=6):
    """Groups of whole block groups of size ``h``: nearest-seed cells on the graph, relaxed a few times.

    ``toll`` is a price per real border for crossing it, in element sizes (1 for a county line: hardly ever crossed).
    ``border`` > 0 makes it cheap to join two units with a long common border.
    """
    pairs, km = links(state)
    m = len(state.edges)
    length = km / np.sqrt(h[pairs[:, 0]] * h[pairs[:, 1]])
    length[:m] *= (km[:m] / np.maximum(state.border_km, 1e-3)) ** border
    if toll is not None:
        length[:m] += toll
    graph = sparse.csr_matrix((np.r_[length, length], (pairs.T.ravel(), pairs[:, ::-1].T.ravel())), (state.n, state.n))
    weight = np.maximum(state.area_km2, 1e-6) / h ** 2
    seeds = rng.choice(state.n, count, replace=False, p=weight / weight.sum())
    for left in reversed(range(rounds)):
        source = dijkstra(graph, directed=False, indices=seeds, min_only=True, return_predecessors=True)[2]
        element = np.unique(source, return_inverse=True)[1]
        if left:
            total = np.bincount(element, weight)
            centre = np.column_stack([np.bincount(element, weight * c) / total for c in state.xy_km.T])
            order = np.lexsort((np.sum((state.xy_km - centre[element]) ** 2, axis=1), element))
            seeds = order[np.r_[0, np.flatnonzero(np.diff(element[order])) + 1]]
    return element


def district_elements(state, h, count, county_lines, seeds, border_lengths=True):
    """The elements that districts are made of, for several seeds, with the load scaled until there are ``count``.

    Without ``border_lengths`` the builder sees every real border as equally long.
    """
    if not border_lengths:
        state = SimpleNamespace(**{**vars(state), "border_km": np.ones_like(state.border_km)})
    load, times, best = loads(state, h), 1.0, (np.inf, 1.0)
    for _ in range(8):
        found = int(build_elements(state, times * load, seeds[0], county_lines).max()) + 1
        best = min(best, (abs(found / count - 1), times))
        if best[0] <= 0.01:
            break
        times *= (count / found) ** 0.8  # a little less than the full step, so that it does not swing
    times = best[1]
    return [build_elements(state, times * load, seed, county_lines) for seed in seeds]


def price(state, sizes=(30, 100), seeds=3, count=24):
    """The price of the elements that districts are made of: three size rules, with and without county lines."""
    half = 0.35 * np.sqrt(state.area_km2.sum() / state.k)
    lay = strips(state, count, half)
    free = sum(shortest_cut(state, x, half)[0] for x in lay)
    local = [(inside, x, wide, shortest_cut(state, x, wide, units=inside)[0]) for inside, x, wide in windows(state, 3 * count)]
    for m in sizes:
        people = size_field(state, per_district=m, g=None)
        fields = {"people": people, "even+cap": size_field(state, {}, per_district=m, g=None, most_people=0.1),
                  "even": size_field(state, {}, per_district=m, g=None), "people, border lengths ignored": people}
        rows, strict = [], []
        for size, h in fields.items():
            for line in ("-", "county"):
                built = district_elements(state, h, m * state.k, line == "county", range(seeds), "ignored" not in size)
                near = np.array([[shortest_cut(state, x, wide, e, inside)[0] / km for inside, x, wide, km in local] for e in built])
                strict.append([[shortest_cut(state, x, wide, e, inside, True)[0] / km for inside, x, wide, km in local] for e in built])
                rows.append({"state": state.abbr, "elements_per_district": m, "size": size, "not_crossed": line,
                             "price": np.mean([sum(shortest_cut(state, x, half, e)[0] for x in lay) / free for e in built]),
                             "price_per_district": np.exp(np.log(near[near > 0]).mean()), "no_cut_possible": np.mean(near == 0),
                             "largest_element": np.mean([np.bincount(e, state.pop).max() / state.target for e in built]),
                             "elements": np.mean([e.max() + 1.0 for e in built])})
        possible = ~np.isnan(strict[:4]).any(axis=(0, 1))  # with equal people and with even size up to the limit
        for row, near in zip(rows, np.array(strict)):
            yield row | {"price_strict": np.exp(np.nanmean(np.log(near[:, possible]))), "strict_share": possible.mean()}


def seed_cells(state, sizes=(30, 100), seeds=3, count=24):
    """The price of simple nearest-seed elements, one row per variant."""
    half = 0.35 * np.sqrt(state.area_km2.sum() / state.k)
    lay = strips(state, count, half)
    free = sum(shortest_cut(state, x, half)[0] for x in lay)
    local = [(inside, x, wide, shortest_cut(state, x, wide, units=inside)[0]) for inside, x, wide in windows(state, 3 * count)]
    toll = {name: lines(state, name).astype(float) for name in STORED}
    for m in sizes:
        def field(*args, **more):
            return size_field(state, *args, per_district=m, g=None, **more)
        even = field({}, most_people=0.1)
        rows = {("people", "-"): (field(), None, 0), ("half people", "-"): (field({"population": 0.5}), None, 0), ("even", "-"): (field({}), None, 0),
                ("block groups", "-"): (np.sqrt(len(even) / (m * state.k)) * unit_size(state), None, 0),
                ("people, g 0.3", "-"): (size_field(state, per_district=m, g=0.3), None, 0),
                ("people", "county"): (field(), toll["county"], 0), ("even+cap", "border"): (even, None, 1),
                ("even+cap", "county+border"): (even, toll["county"], 1), ("even+cap", "-"): (even, None, 0)}
        rows |= {("even+cap", name): (even, toll[name], 0) for name in STORED}
        rows |= {("even+cap", "county+" + name): (even, toll["county"] + 0.5 * toll[name], 0) for name in STORED[1:]}
        for name in ("gradient", "outline", "narrow", "state_line") + STORED:
            rows["even+cap, small near " + name, "-"] = field({name: 1}, most_people=0.1), None, 0
        for (size, line), (h, t, b) in rows.items():
            cut, near, most = [], [], []
            for seed in range(seeds):
                e = elements(state, h, m * state.k, np.random.default_rng(seed), t, b)
                cut.append(sum(shortest_cut(state, x, half, e)[0] for x in lay) / free)
                near.append([shortest_cut(state, x, wide, e, inside)[0] / km for inside, x, wide, km in local])
                most.append(np.bincount(e, state.pop).max() / state.target)
            near = np.array(near)
            yield {"state": state.abbr, "elements_per_district": m, "size": size, "not_crossed": line,
                   "price": np.mean(cut), "price_per_district": np.exp(np.log(near[near > 0]).mean()),
                   "no_cut_possible": np.mean(near == 0), "largest_element": np.mean(most)}


def cuts(state, count=40):
    """Share of every kind of line in the shortest cuts and in the strips around them (km of border)."""
    half = 0.25 * np.sqrt(state.area_km2.sum() / state.k)
    i, j = state.edges.T
    kind = {name: lines(state, name) for name in STORED}
    found = {name: np.zeros(4) for name in STORED}
    total, straight = np.zeros(4), 0.0
    for x in strips(state, count, half):
        side = shortest_cut(state, x, half)[1]
        cut, near = side[i] != side[j], np.minimum(np.abs(x[i]), np.abs(x[j])) < half
        straight += state.border_km[(x[i] > 0) != (x[j] > 0)].sum()
        sets = cut, near, cut & ~kind["county"], near & ~kind["county"]
        total += [state.border_km[s].sum() for s in sets]
        for name in STORED:
            found[name] += [state.border_km[s & kind[name]].sum() for s in sets]
    for name in STORED:
        share = found[name] / total
        yield {"state": state.abbr, "line": name, "share_of_cut": share[0], "share_of_strip": share[1],
               "ratio": share[0] / max(share[1], 1e-9),
               "ratio_off_county_lines": share[2] / share[3] if name != "county" and share[3] > 0 else None,
               "shortest_to_straight_cut": total[0] / straight}


# ---------------------------------------------------------------- sizes of real districts
def power_districts(state, xy, seed):
    return lloyd_power(xy, state.pop.astype(float), state.k, np.random.default_rng([seed, 7]), init="random")[0]


def fit(state, seeds=40):
    """R2 and slope of log size of equal-people districts on log ``h``, weighted by people, per smoothing length."""
    weight = state.pop / state.pop.sum()
    size = []
    for seed in range(seeds):
        labels = finish(state, power_districts(state, state.xy_km, seed))
        size.append(0.5 * np.log(np.bincount(labels, state.area_km2, state.k))[labels])
    size = np.array(size)
    within, mean = weight @ size.var(axis=0), size.mean(axis=0)
    fixed = weight @ (mean - weight @ mean) ** 2 / (weight @ (mean - weight @ mean) ** 2 + within)
    pairs, km = links(state)
    for smooth in (0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.2):
        h = size_field(state, smooth=smooth, g=None, units=0)
        steep = np.zeros(state.n)
        np.maximum.at(steep, pairs.ravel(), np.repeat(np.abs(np.diff(h[pairs], axis=1)[:, 0]) / km, 2))
        p = np.log(h) - weight @ np.log(h)
        q = size - (size @ weight)[:, None]
        both = (q * p) @ weight
        yield {"state": state.abbr, "smooth": smooth, "r2": np.mean(both ** 2 / (p ** 2 @ weight) / (q ** 2 @ weight)),
               "slope": np.mean(both) / (p ** 2 @ weight), "fixed_by_place": fixed, "spread_at_a_place": np.exp(np.sqrt(within)),
               "median_gradation": np.sort(steep)[np.searchsorted(np.cumsum(weight[np.argsort(steep)]), 0.5)]}


def cvt(state, seeds=6, rounds=200):
    """Centroidal Voronoi cells without any balancing: spread of people per cell, slope of log area on log density."""
    area = np.maximum(state.area_km2, 1e-4)
    for m in (1, 5, 25):
        k = m * state.k
        rho = state.pop.sum() / k / size_field(state, per_district=m, g=None, units=0) ** 2
        for power in (1, 2):
            mass, start = area * rho ** power, area * rho ** (power / 2)
            spread, slope = [], []
            for seed in range(seeds):
                rng = np.random.default_rng(seed)
                centre = state.xy_km[rng.choice(state.n, k, replace=False, p=start / start.sum())]
                for _ in range(rounds):
                    cell = cKDTree(centre).query(state.xy_km)[1]
                    total = np.bincount(cell, mass, k)
                    new = np.column_stack([np.bincount(cell, mass * c, k) for c in state.xy_km.T]) / np.maximum(total, 1e-300)[:, None]
                    new[total == 0] = centre[total == 0]
                    done, centre = np.abs(new - centre).max() < 1e-3, new
                    if done:
                        break
                people, land = np.bincount(cell, state.pop, k), np.bincount(cell, area, k)
                ok = (people > 0) & (land > 0)
                spread.append(people.std() / people.mean())
                slope.append(np.polyfit(np.log(people[ok] / land[ok]), np.log(land[ok]), 1)[0])
            yield {"state": state.abbr, "cells_per_district": m, "density_power": power, "people_sd_over_mean": np.mean(spread),
                   "slope": np.mean(slope), "slope_expected": -power / 2}


# ---------------------------------------------------------------- two other routes
def equal_density_map(state, rho, n=384, steps=60):
    """``(position of every unit on a map with even density, stretch at every unit)``.

    People flow until the density is even, as in Gastner, Seguy and More (2018): the flow is the gradient of a
    potential, and the density changes linearly in time. The sea and the neighbours get the mean density.
    """
    low, high = state.xy_km.min(0), state.xy_km.max(0)
    side = 1.5 * (high - low).max()
    corner, dx = (low + high) / 2 - side / 2, side / n
    grid = np.stack(np.meshgrid(*[corner[a] + (np.arange(n) + 0.5) * dx for a in (0, 1)], indexing="ij"), -1).reshape(-1, 2)
    away, unit = cKDTree(state.xy_km).query(grid)
    mean = state.pop.sum() / state.area_km2.sum()
    r = np.where(away <= np.maximum(unit_size(state)[unit], dx), np.maximum(rho[unit], 1e-3 * mean), mean).reshape(n, n)
    wave = (2 * np.cos(np.pi * np.arange(n) / n) - 2) / dx ** 2
    divide = wave[:, None] + wave[None, :]
    divide[0, 0] = 1
    potential = dctn(r - r.mean(), norm="ortho") / divide
    potential[0, 0] = 0
    p = np.pad(idctn(potential, norm="ortho"), 1, mode="edge")
    flow = (p[2:, 1:-1] - p[:-2, 1:-1]) / (2 * dx), (p[1:-1, 2:] - p[1:-1, :-2]) / (2 * dx)

    def speed(at, t):
        where = ((at - corner) / dx - 0.5).T
        u, v, d = (map_coordinates(f, where, order=1, mode="nearest") for f in (*flow, r))
        return np.column_stack([u, v]) / ((1 - t) * d + t * r.mean())[:, None]

    at = np.vstack([grid, state.xy_km])
    time = np.linspace(0, 1, steps + 1) ** 2
    for t0, t1 in zip(time[:-1], time[1:]):
        at = at + (t1 - t0) * speed(at + (t1 - t0) / 2 * speed(at, t0), (t0 + t1) / 2)
    image = at[:n * n].reshape(n, n, 2)
    turn = np.stack([np.gradient(image, dx, axis=0), np.gradient(image, dx, axis=1)], -1)
    long, short = np.moveaxis(np.linalg.svd(turn, compute_uv=False), -1, 0)
    cell = np.clip(((state.xy_km - corner) / dx).astype(int), 0, n - 1)
    return at[n * n:], (long / np.maximum(short, 1e-9))[cell[:, 0], cell[:, 1]]


def front(state, seed):
    """Districts one after another: start at the outermost unit in a random direction, take the nearest units."""
    rng, w = np.random.default_rng(seed), state.pop.astype(float)
    pairs, km = links(state)
    graph = sparse.csr_matrix((np.r_[km, km], (pairs.T.ravel(), pairs[:, ::-1].T.ravel())), (state.n, state.n))
    labels, left = np.full(state.n, state.k - 1), np.arange(state.n)
    for d in range(state.k - 1):
        part, xy, people = graph[left][:, left], state.xy_km[left], w[left]
        angle = rng.uniform(0, 2 * np.pi)
        start, own = int(np.argmax(xy @ [np.cos(angle), np.sin(angle)])), None
        for _ in range(6):  # the start moves to the middle of what it holds
            order = np.argsort(dijkstra(part, directed=False, indices=start))
            own = order[:np.searchsorted(np.cumsum(people[order]), people.sum() / (state.k - d)) + 1]
            new = int(own[np.argmin(np.sum((xy[own] - xy[own].mean(0)) ** 2, axis=1))])
            if new == start:
                break
            start = new
        labels[left[own]] = d
        left = np.setdiff1d(left, left[own])
        piece = connected_components(graph[left][:, left], directed=False)[1]
        largest = np.argmax(np.bincount(piece, w[left]))  # what is cut off goes to the new district
        labels[left[piece != largest]], left = d, left[piece == largest]
    return labels


def routes(state, starts, seeds, **more):
    """Compactness of finished plans, the plain balanced power diagram against another start."""
    row = {"state": state.abbr}
    for name, start in (("plain", lambda seed: power_districts(state, state.xy_km, seed)), ("route", starts)):
        found = [score(state, finish(state, start(seed))) for seed in range(seeds)]
        row |= {f"{name}_{key}": np.mean([f[key] for f in found]) for key in ("polsby_popper_mean", "border_km", "counties_split")}
    yield row | more


def map_route(state, seeds=12):
    for smooth in (0.15, 0.5):
        at, stretch = equal_density_map(state, density(state, smooth * size_field(state, g=None, units=0)))
        yield from routes(state, lambda seed: power_districts(state, at, seed), seeds, smooth=smooth,
                          median_stretch=np.median(stretch))


def front_route(state, seeds=12):
    yield from routes(state, lambda seed: front(state, seed), seeds)


CHECKS = {"price": price, "seed_cells": seed_cells, "cuts": cuts, "fit": fit, "cvt": cvt, "map": map_route, "front": front_route}


def plan_sha() -> str:
    return hashlib.sha256(PLAN.read_bytes()).hexdigest() if PLAN.exists() else ""


def guard(a, states):
    """The held-out states are looked at once: by the check, the states and the version that plan.md names."""
    if a.check != "price":
        raise SystemExit("plan.md runs only the check price on held-out states")
    if set(states) - set(heldout_states()):
        raise SystemExit(f"not held-out states: {', '.join(sorted(set(states) - set(heldout_states())))}")
    if not plan_sha() or a.plan_sha != plan_sha():
        raise SystemExit("the held-out states need --plan-sha with the SHA-256 of the plan.md that was reviewed")
    if not a.out or Path(a.out).exists():
        raise SystemExit("a held-out run needs --out with a file that does not exist yet")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Small checks behind docs/mesh-size/theory.md")
    p.add_argument("check", choices=CHECKS)
    p.add_argument("--states", default=",".join(TUNING))
    p.add_argument("--held-out", action="store_true", help="run price on held-out states; needs --plan-sha and --out")
    p.add_argument("--plan-sha", help="SHA-256 of the plan.md that was reviewed")
    p.add_argument("--out", help="write a CSV file")
    a = p.parse_args(argv)
    states = a.states.upper().split(",")
    if a.held_out:
        guard(a, states)
    elif set(states) - set(TUNING):
        p.error(f"{sorted(set(states) - set(TUNING))} are held out; --held-out allows them")
    stamp = {"commit": commit_now(strict=a.held_out), "plan_sha": plan_sha()[:12]}
    rows = []
    for abbr in states:
        for row in CHECKS[a.check](load(abbr)):
            row = row | stamp
            rows.append({k: f"{v:.4g}" if isinstance(v, float) else v for k, v in row.items()})
            print(*(f"{k}={v}" for k, v in rows[-1].items()), flush=True)
    if a.out:
        with open(a.out, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
