"""Official map vs neutral consensus (redistricting_addons.compare_official) on a small real state."""
from redistricting_addons import compare_official


def test_compare_small_state(tmp_path, monkeypatch):
    monkeypatch.setattr(compare_official, "OUT", tmp_path)
    r = compare_official.compare("NH")
    assert r["districts"] == 2 and 0 <= r["rank"] <= 1
    assert 0 < r["support_official"] <= 1 and 0 < r["same_district_pop"] <= 1
    assert len(r["support_by_district"]) == 2 and (tmp_path / "NH.json").exists()
