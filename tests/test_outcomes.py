import math

from tells.analysis.outcomes import (
    LostRound,
    baseline,
    economy_bucket,
    how_lost,
    lost_round_facts,
)
from tests.fixtures.synth import GAME_ID, SCRIPT

SITES = [{"label": "A", "x": -5000, "y": 0}, {"label": "B", "x": 0, "y": 5000}, {"label": "C", "x": 5000, "y": 0}]


def test_economy_buckets():
    assert economy_bucket(1, 3000) == "pistol"
    assert economy_bucket(13, 30000) == "pistol"
    assert economy_bucket(2, 9999) == "eco"
    assert economy_bucket(2, 10000) == "half"
    assert economy_bucket(2, 20000) == "full"
    assert economy_bucket(2, None) is None
    assert economy_bucket(1, None) == "pistol"
    assert economy_bucket(13, math.nan) == "pistol"
    assert economy_bucket(2, math.nan) is None


def test_baseline_ignores_undecided():
    b = baseline([True, False, None, True], ["s1", "s1", "s2", "s2"])
    assert (b["won"], b["decided"], b["series"]) == (2, 3, 2)
    assert b["rate"] == 2 / 3
    lo, hi = b["interval"]
    assert 0 <= lo <= hi <= 1


def test_baseline_no_decided():
    b = baseline([None, None], ["s1", "s2"])
    assert (b["won"], b["decided"], b["rate"], b["interval"]) == (0, 0, None, None)


def _lost(rn, plant, atk=5, dfn=5):
    return LostRound("g", rn, plant, atk, dfn)


def test_how_lost_groups_by_site():
    rounds = [_lost(1, (40.0, 5000.0, 0.0)), _lost(2, (52.0, 4900.0, 100.0)), _lost(3, (60.0, 5100.0, -50.0)),
              _lost(4, (30.0, -5000.0, 0.0), 4, 3), _lost(5, None)]
    out = how_lost(rounds, SITES)
    assert out["lost"] == 5
    assert out["plants"][0] == {"site": "C", "count": 3, "median_t": 52.0, "alive": ["5v5", "5v5", "5v5"],
                                "rounds": [["g", 1], ["g", 2], ["g", 3]]}
    assert out["plants"][1]["site"] == "A" and out["plants"][1]["alive"] == ["4v3"]
    assert out["no_plant"] == {"count": 1, "rounds": [["g", 5]]}


def test_how_lost_nan_plant_is_site_unknown():
    out = how_lost([_lost(1, (50.0, math.nan, math.nan)), _lost(2, (40.0, 5000.0, 0.0))], SITES)
    assert [p["site"] for p in out["plants"]] == ["C", None]
    assert out["plants"][1]["count"] == 1
    assert out["no_plant"]["count"] == 0


def test_how_lost_alive_strings():
    out = how_lost([_lost(1, (50.0, 5000.0, 0.0), 5, 4), _lost(2, (51.0, 5000.0, 0.0), None, 3)], SITES)
    assert out["plants"][0]["alive"] == ["5v4", "?"]


def test_lost_round_facts_reads_plants_and_alive(fixture_db):
    (plant_t,) = [e[0] for e in SCRIPT[1] if e[1] == "plant"]
    got = lost_round_facts(fixture_db, "100", "haven", [(GAME_ID, 1), (GAME_ID, 2)])
    by_round = {r.round_no: r for r in got}
    assert by_round[1].plant[0] == plant_t
    for n in (by_round[1].attackers_alive, by_round[1].defenders_alive):
        assert isinstance(n, int) and 0 <= n <= 5
    assert (by_round[1].attackers_alive, by_round[1].defenders_alive) == (5, 5)  # 101 died at 7 s, revived at 20 s
    assert by_round[2].plant is None
