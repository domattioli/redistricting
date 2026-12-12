"""State-senate pilot (redistricting_addons.legislative): file naming, steps, and the added consensus/audit options."""
import json

import numpy as np

from redistricting_addons import audit_maps, consensus, legislative


def test_senate_sizes_and_steps():
    assert legislative.SENATE == {"PA": 50, "MI": 38, "WI": 33, "CO": 35, "NC": 50}
    assert legislative.default_steps(50) == 150000
    assert legislative.default_steps(10) == 50000
    assert legislative.out_name("PA", "plain-census") == "PA.census.json"
    assert legislative.out_name("PA", "huc20-census") == "PA.huc20.census.json"


def test_inputs_reads_another_folder(tmp_path):
    lab = [0, 1, 1, 0]
    (tmp_path / "ZZ.census.json").write_text(json.dumps({"typical": lab, "final": [lab, lab]}), encoding="utf-8")
    got = consensus.inputs("ZZ", maps=tmp_path)
    assert [n for n, _, _ in got] == ["recom typical", "recom final 1", "recom final 2"]
    assert all(np.array_equal(l, lab) for _, _, l in got)
    assert consensus.inputs("ZZ") == []  # default folder unchanged


def test_legislative_audit_files(tmp_path, monkeypatch):
    monkeypatch.setattr(audit_maps, "ROOT", tmp_path)
    assert list(audit_maps.legislative_files()) == []
    d = tmp_path / "site" / "data" / "legislative" / "senate" / "consensus"
    d.mkdir(parents=True)
    (d / "ZZ.staple.census.json").write_text("{}", encoding="utf-8")
    assert [k for k, _ in audit_maps.legislative_files()] == ["senate consensus"]


def test_all_states_and_houses():
    assert len(legislative.SEATS["senate"]) == 50 and "NE" not in legislative.SEATS["house"]
    assert not set(legislative.NESTED_HOUSE) & set(legislative.SEATS["house"])
    assert legislative.seats("PA") == 50 and legislative.seats("PA", "house") == 203
    assert legislative.seats("WV") == 17
    assert legislative.every_for(203) == 40 and legislative.every_for(30) == 10
    ens, maps, cons = legislative.dirs("house")
    assert ens.parent.name == "house" and maps.parent == ens and cons.name == "consensus"
