import math
import shutil

import duckdb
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


def test_round_ended_before_later_t_has_no_later_stands(fixture_db_path, tmp_path):
    # positions after the round ended are clamped last samples, not a stand at 25 s
    db = tmp_path / "short.duckdb"
    shutil.copy(fixture_db_path, db)
    con = duckdb.connect(str(db))
    con.execute("UPDATE rounds SET end_ts = barrier_ts + 20.0 WHERE game_id = 'g1' AND round_no = 1")
    snaps = {s.round_no: s for s in snapshots_for(con, "100", "haven")}
    assert snaps[1].later == [] and len(snaps[1].opening) == 5
    assert len(snaps[3].later) > 0


def test_contact_xy_is_team_player_position(fixture_db):
    snaps = {s.round_no: s for s in snapshots_for(fixture_db, "100", "haven")}
    assert snaps[1].contact_xy == (-4000.0, 3000.0)  # 101 is hit at t=6, before it moves
    assert snaps[3].contact_xy == (-3500.0, -1000.0)  # 102 is hit at t=2
    # the subject team's own player is the actor when it dealt the damage
    bravo = {s.round_no: s for s in snapshots_for(fixture_db, "200", "haven", "defender")}
    assert bravo[2].contact_xy == (2000.0, -3000.0)  # 201 is hit by 101 at t=10


def test_contact_player_is_the_team_player_hit_or_hitting(fixture_db):
    snaps = {s.round_no: s for s in snapshots_for(fixture_db, "100", "haven")}
    assert (snaps[1].contact_player, snaps[3].contact_player) == ("101", "102")
    bravo = {s.round_no: s for s in snapshots_for(fixture_db, "200", "haven", "defender")}
    assert bravo[2].contact_player == "201"


def test_contact_xy_none_without_contact(fixture_db_path, tmp_path):
    db = tmp_path / "nocontact.duckdb"
    shutil.copy(fixture_db_path, db)
    con = duckdb.connect(str(db))
    con.execute("DELETE FROM contacts WHERE game_id = 'g1' AND round_no = 1")
    snaps = {s.round_no: s for s in snapshots_for(con, "100", "haven")}
    assert snaps[1].contact_xy is None and snaps[1].contact_player is None and not snaps[1].contact_between
