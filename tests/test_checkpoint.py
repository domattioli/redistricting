"""Save-and-resume of ensemble.run (added 2026-12-05): a run killed part way and resumed gives the same result."""
import numpy as np
import pytest

from redistricting_addons import ensemble
from redistricting_addons.ensemble import grid_graph, run


def _graph():
    g = grid_graph(6, 6)
    g.county = np.arange(36) // 6
    g.elections = {"e": {"label": "test", "d": np.where(np.arange(36) % 6 < 2, 3.0, 1.0), "r": np.full(36, 2.0)}}
    return g


def _strip(out):
    out = dict(out)
    out.pop("seconds")
    out["chains"] = [{k: v for k, v in c.items() if k not in ("seconds", "resumed_at")} for c in out["chains"]]
    return out


class Killed(Exception):
    pass


@pytest.mark.parametrize("kill_at", [5, 37, 70])
def test_resume_matches_uninterrupted(tmp_path, monkeypatch, kill_at):
    args = (3, 300, 20, 5, 0.0, 1.0, 11)
    want = run(_graph(), *args, chains=2, log=None, keep_maps=True)
    real, n = ensemble.plan_stats, [0]

    def dying(*a, **kw):
        n[0] += 1
        if n[0] == kill_at:
            raise Killed
        return real(*a, **kw)

    monkeypatch.setattr(ensemble, "plan_stats", dying)
    with pytest.raises(Killed):
        run(_graph(), *args, chains=2, log=None, keep_maps=True, checkpoint=tmp_path, checkpoint_every=0)
    monkeypatch.setattr(ensemble, "plan_stats", real)
    got = run(_graph(), *args, chains=2, log=None, keep_maps=True, checkpoint=tmp_path, checkpoint_every=0)
    assert _strip(got) == _strip(want)


def test_checkpoint_refuses_other_settings(tmp_path):
    run(_graph(), 3, 50, 10, 5, 0.0, 1.0, 1, log=None, checkpoint=tmp_path, checkpoint_every=0)
    with pytest.raises(RuntimeError):
        run(_graph(), 3, 60, 10, 5, 0.0, 1.0, 1, log=None, checkpoint=tmp_path, checkpoint_every=0)
