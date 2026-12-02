from tells.ingest.supplement import read_casts
from tests.fixtures.synth import write_dataset


def test_cast_position_rules(tmp_path):
    c = read_casts(write_dataset(tmp_path) / "val-ability-supplements/900001.jsonl.zst")
    assert len(c["quality"]) == 2
    assert (c["x"][0], c["y"][0]) == (1000, 2000) and (c["x"][1], c["y"][1]) == (10, 10)
    assert c["quality"] == ["ok", "gap_exceeded"]
    assert (c["vx"][0], c["vy"][0], c["vz"][0]) == (1.0, 0.0, 0.0)
