import math

import numpy as np

from tells.analysis.snapshots import (
    alive_at,
    early_contact,
    opening_time,
    position_at,
    snapshots_for,
)


def test_position_holds_then_moves():
    s = np.array([[0, -4000, 3000], [10, -4000, 3000], [11, -3000, 3000]])
    assert position_at(s, 5) == (-4000, 3000) and position_at(s, 10.5) == (-3500, 3000) and position_at(s, 20) == (-3000, 3000)


def test_position_clamps_before_first_sample_and_tolerates_repeated_t():
    s = np.array([[2, 100, 0], [2, 100, 0], [4, 300, 0]])
    assert position_at(s, 0) == (100, 0) and position_at(s, 3) == (200, 0)


def test_alive_after_revive():
    assert alive_at([(7.0, False), (20.0, True)], 25.0) and not alive_at([(7.0, False), (20.0, True)], 10.0)
    assert alive_at([], 3.0)


def test_opening_time():
    assert opening_time(6.0) == 5.0 and opening_time(math.nan) == 8.0 and opening_time(30.0) == 8.0


def test_early_contact():
    assert early_contact(2.0) and not early_contact(6.0)
    assert not early_contact(math.nan)


def test_snapshots_from_fixture(fixture_db):
    snaps = {s.round_no: s for s in snapshots_for(fixture_db, "100", "haven")}
    assert set(snaps) == {1, 3}
    assert snaps[1].opening_t == 5.0 and snaps[1].contact_between and len(snaps[1].later) == 5  # 101 revived at 20 -> alive at 25
    assert snaps[3].early_contact


def test_snapshots_details(fixture_db):
    snaps = {s.round_no: s for s in snapshots_for(fixture_db, "100", "haven")}
    r1 = snaps[1]
    assert (r1.game_id, r1.team_id, r1.later_t, r1.early_contact) == ("g1", "100", 25.0, False)
    assert {pid for pid, _, _ in r1.opening} == {"101", "102", "103", "104", "105"}
    assert {pid: (x, y) for pid, x, y in r1.later}["101"] == (-3000.0, 3000.0)  # moved after t=10
    assert [s.round_no for s in snapshots_for(fixture_db, "100", "haven")] == [1, 3]


def test_snapshots_other_side_and_unknown(fixture_db):
    assert [s.round_no for s in snapshots_for(fixture_db, "100", "haven", "attacker")] == [2]
    assert snapshots_for(fixture_db, "100", "ascent") == []
    assert snapshots_for(fixture_db, "999", "haven") == []
