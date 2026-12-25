"""The Python solver on real shared borders: which graph it takes, what it returns, and how refinement treats pendants."""
import json

import numpy as np
import pytest
from scipy import sparse

from redistricting import generate_plan
from redistricting.borders import load_graph, pieces, site_borders
from redistricting.data import load_units
from redistricting.solver import refine


def border_km(plan):
    cut = plan.labels[plan.borders.edges[:, 0]] != plan.labels[plan.borders.edges[:, 1]]
    return plan.borders.border_km[cut].sum()


def test_borders_are_taken_for_the_2020_block_groups_only():
    pop = load_units("RI").pop
    assert site_borders("RI", pop).n == len(pop)
    assert site_borders("RI", pop[::-1]) is None
    assert site_borders("RI", pop[:-1]) is None
    assert site_borders("DC", pop) is None


@pytest.mark.parametrize("state", ["RI", "ME", "HI"])
def test_plan_is_whole_on_borders_and_says_so(state, tmp_path):
    plan = generate_plan(state)
    assert plan.stats.all_contiguous
    assert pieces(plan.labels, load_graph(state).links, 2).tolist() == [1, 1]
    assert "shared borders" in json.loads((plan.write(tmp_path) / "stats.json").read_text())["neighbours"]
    plan = generate_plan(state, graph="triangulation")
    assert "triangulation" in json.loads((plan.write(tmp_path) / "stats.json").read_text())["neighbours"]


def test_more_starts_give_a_better_map_and_the_same_one_every_time():
    one, many, again = (generate_plan("NE", n_init=n) for n in (1, 4, 4))
    assert np.array_equal(many.labels, again.labels)
    assert border_km(many) + 30 * many.stats.counties_split < border_km(one) + 30 * one.stats.counties_split


def test_unknown_or_missing_graph_is_refused():
    with pytest.raises(ValueError, match="unknown graph"):
        generate_plan("RI", graph="delaunay")


def line(n, *extra):
    pairs = np.array([(i, i + 1) for i in range(n - 1)] + list(extra))
    return sparse.csr_matrix((np.ones(2 * len(pairs)), (np.r_[pairs[:, 0], pairs[:, 1]], np.r_[pairs[:, 1], pairs[:, 0]])))


def test_a_block_group_moves_together_with_the_one_that_hangs_on_it():
    # A row of six; unit 6 (no people) touches unit 3 only. District 1 is short of people, so 3 has to go there.
    adj = line(6, (3, 6))
    xy = np.array([[0, 0], [1, 0], [2, 0], [3, 0], [4, 0], [5, 0], [3, 1]], float)
    people = np.array([10, 10, 10, 10, 10, 10, 0], float)
    labels, _ = refine(np.array([0, 0, 0, 0, 1, 1, 0]), xy, people, 2, adj)
    assert labels.tolist() == [0, 0, 0, 1, 1, 1, 1]


def test_two_districts_swap_when_no_single_move_helps():
    # 32 against 28 people: moving any one unit makes it worse, and swapping a 12 for a 10 makes it equal.
    adj = line(4, (0, 4), (3, 5), (1, 3), (0, 2), (4, 5))
    xy = np.array([[0, 0], [1, 0], [2, 0], [3, 0], [0, 1], [3, 1]], float)
    people = np.array([10, 12, 10, 9, 10, 9], float)
    start = np.array([0, 0, 1, 1, 0, 1])
    labels, _ = refine(start, xy, people, 2, adj, tol=0.0)
    assert np.bincount(labels, people).tolist() == [30, 30]
    assert pieces(labels, np.column_stack(sparse.triu(adj).nonzero()), 2).tolist() == [1, 1]
