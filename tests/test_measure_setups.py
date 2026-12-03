import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("measure_setups", Path(__file__).parents[1] / "scripts" / "measure_setups.py")
ms = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ms)

GOOD = {"coverage": [0.5, 0.7], "survival": 0.4, "reaction_share": 0.2, "latency": [0.3, 0.5]}


def test_check_accepts_valid_report():
    ms.check(GOOD)


@pytest.mark.parametrize("bad", [
    {"coverage": [1.2]}, {"coverage": [-0.1]}, {"survival": 1.5}, {"reaction_share": -1.0},
    {"latency": [0.0]}, {"latency": []}, {"coverage": []},
])
def test_check_rejects_out_of_range(bad):
    with pytest.raises(AssertionError):
        ms.check(GOOD | bad)


def test_measure_reports_aggregates_only(fixture_db_path):
    # the fixture map has one game, below the real 10-game floor, and few rounds
    r = ms.measure(fixture_db_path, min_defense=1, map_min_games=1)
    assert set(r) == {"team_maps", "coverage", "m1_setups", "variants_kept", "survival", "reaction_share", "latency"}
    assert not any(isinstance(x, str) for v in r.values() for x in (v if isinstance(v, list) else [v]))
    assert r["team_maps"] >= 1
    ms.check(r)


def test_failed_sweep_prints_no_identifiers(monkeypatch, capsys, fixture_db_path):
    def boom(*a, **k):
        raise RuntimeError("team_id=SECRET-TEAM-42 map=haven https://example.invalid/x")

    monkeypatch.setenv("TELLS_DB", str(fixture_db_path))
    monkeypatch.setattr(ms, "measure", boom)
    assert ms.main() == 1
    out = capsys.readouterr()
    text = out.out + out.err
    assert "SECRET-TEAM-42" not in text and "team_id=" not in text and "haven" not in text and "http" not in text
    assert "RuntimeError: sweep failed (details withheld)" in out.err
