import copy
import json
import math
from compression import zstd
from datetime import datetime, timedelta

import pytest

from tells.ingest.series import parse_series
from tests.fixtures.synth import (
    ABILITY_EVENT_ID,
    BASE,
    GAME_ID,
    SERIES_ID,
    _iso,
    write_dataset,
)


@pytest.fixture
def tables(tmp_path):
    root = write_dataset(tmp_path)
    return parse_series(root / f"val/events_{SERIES_ID}_grid.jsonl.zst", {"g1"})


def test_rolled_back_game_dropped(tables): assert tables.games["game_id"] == ["g1"]
def test_three_rounds(tables): assert tables.rounds["round_no"] == [1, 2, 3]
def test_first_contact(tables): assert tables.rounds["first_contact_t"][0] == pytest.approx(6.0) and tables.rounds["first_contact_t"][2] == pytest.approx(2.0)
def test_side_read_per_round(tables):
    sides = {(r, t): s for r, t, s in zip(tables.round_teams["round_no"], tables.round_teams["team_id"], tables.round_teams["side"])}
    assert sides[(1, "100")] == "defender" and sides[(2, "100")] == "attacker" and sides[(3, "100")] == "defender"
def test_winner(tables): assert tables.rounds["winner_team_id"] == ["200", "100", "100"]
def test_death_and_revive(tables):
    rows = [(p, t, a) for p, t, a in zip(tables.life["player_id"], tables.life["t"], tables.life["alive"])]
    assert ("101", pytest.approx(7.0), False) in rows and ("101", pytest.approx(20.0), True) in rows
def test_plant(tables): assert (tables.plants["t"][0], tables.plants["x"][0], tables.plants["y"][0]) == (pytest.approx(30.0), 1000, 4000)
def test_run_endpoints_kept(tables):
    s = sorted((t, x) for g, r, p, t, x in zip(*(tables.samples[c] for c in ("game_id", "round_no", "player_id", "t", "x"))) if r == 1 and p == "101")
    assert s[0] == (0.0, -4000) and (pytest.approx(10.0), -4000) in s and any(x == -3000 for _, x in s)
def test_agents(tables): assert dict(zip(tables.players["player_id"], tables.players["agent"]))["101"] == "cypher"
def test_operator_at_barrier(tables):
    ops = {(r, p) for r, p, h in zip(tables.loadouts["round_no"], tables.loadouts["player_id"], tables.loadouts["has_operator"]) if h}
    assert ops == {(1, "105")}
def test_bounds(tables): assert (tables.games["min_x"][0], tables.games["max_y"][0]) == (-6000, 6000)


# --- rulings and real-feed behaviour (feed rewritten from the synthetic one) ---


def _envs(tmp_path) -> list[dict]:
    src = write_dataset(tmp_path / "data") / f"val/events_{SERIES_ID}_grid.jsonl.zst"
    with zstd.open(src, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def _parse(tmp_path, envs, valid=(GAME_ID,)):
    path = tmp_path / "edited.jsonl.zst"
    with zstd.open(path, "wt", encoding="utf-8") as f:
        f.writelines(json.dumps(e) + "\n" for e in envs)
    return parse_series(path, set(valid))


def _at(rn: int, t: float) -> str:
    return _iso(100.0 * (rn - 1) + t)


def _event(envs, type_: str, rn: int, t: float) -> dict:
    return next(e for env in envs if env["occurredAt"] == _at(rn, t) for e in env["events"] if e["type"] == type_)


def _insert(envs, occurred_at: str, *events: dict) -> list[dict]:
    env = {"id": "env-x", "correlationId": "corr-x", "occurredAt": occurred_at,
           "seriesId": SERIES_ID, "sequenceNumber": 0, "events": list(events)}
    return sorted([*envs, env], key=lambda e: e["occurredAt"])


def _variant(ev: dict, action: str, event_id: str, **extra) -> dict:
    out = copy.deepcopy(ev) | {"id": event_id, "action": action, **extra}
    out["type"] = f"{out['actor']['type']}-{action}-{out['target']['type']}"
    return out


def _rows(table: dict, *cols: str) -> list[tuple]:
    return list(zip(*(table[c] for c in cols)))


def test_contacts_are_damage_and_kills_in_order(tables):
    assert _rows(tables.contacts, "round_no", "t", "actor_id", "target_id", "kind") == [
        (1, pytest.approx(6.0), "201", "101", "damage"),
        (1, pytest.approx(7.0), "201", "101", "kill"),
        (2, pytest.approx(10.0), "101", "201", "damage"),
        (3, pytest.approx(2.0), "201", "102", "damage"),
    ]


def test_same_team_damage_is_not_a_contact(tmp_path):
    envs = _envs(tmp_path)
    _event(envs, "player-damaged-player", 2, 10.0)["target"]["state"]["teamId"] = "100"
    tables = _parse(tmp_path, envs)
    assert 2 not in tables.contacts["round_no"] and math.isnan(tables.rounds["first_contact_t"][1])


def test_ability_event_keeps_grid_id(tables):
    assert _rows(tables.ability_events, "grid_event_id", "round_no", "player_id", "t") == [
        (ABILITY_EVENT_ID, 1, "201", pytest.approx(3.0))
    ]


def test_freezetime_ability_has_negative_t(tmp_path):
    envs = _envs(tmp_path)
    cast = _variant(_event(envs, "player-used-ability", 1, 3.0), "used", "evt-freeze")
    tables = _parse(tmp_path, _insert(envs, _at(1, -10.0), cast))
    assert sorted(tables.ability_events["t"]) == [pytest.approx(-10.0), pytest.approx(3.0)]


def test_samples_stay_inside_live_window(tables):
    end = {r: e - b for r, b, e in _rows(tables.rounds, "round_no", "barrier_ts", "end_ts")}
    assert tables.samples["t"] and all(0.0 <= t <= end[r] for r, t in _rows(tables.samples, "round_no", "t"))


def test_two_round_teams_per_round(tables):
    by_round = {}
    for r, side in _rows(tables.round_teams, "round_no", "side"):
        by_round.setdefault(r, []).append(side)
    assert {r: sorted(s) for r, s in by_round.items()} == {r: ["attacker", "defender"] for r in (1, 2, 3)}


def test_score_before_round(tables):
    rows = _rows(tables.round_teams, "round_no", "team_id", "score_before")
    assert (3, "100", 1) in rows and (3, "200", 1) in rows and (1, "200", 0) in rows


def test_reverted_kill_removes_death_and_contact(tmp_path):
    envs = _envs(tmp_path)
    kill = _event(envs, "player-killed-player", 1, 7.0)
    # the reversal at t=15 carries the t=7 state (101 back at x=-4000): not a position sample
    tables = _parse(tmp_path, _insert(envs, _at(1, 15.0), _variant(kill, "!killed", "rev-kill", revertedEventId=kill["id"])))
    assert _rows(tables.life, "round_no", "t") == [(1, pytest.approx(20.0))]
    assert "kill" not in tables.contacts["kind"]
    s101 = [(t, x) for r, p, t, x in _rows(tables.samples, "round_no", "player_id", "t", "x") if (r, p) == (1, "101")]
    assert not any(t > 10.5 and x == -4000 for t, x in s101)


def test_reverted_round_start_drops_round(tmp_path):
    envs = _envs(tmp_path)
    start = _event(envs, "game-started-round", 3, -40.0)
    tables = _parse(tmp_path, _insert(envs, _at(3, 50.0), _variant(start, "!started", "rev-r3", revertedEventId=start["id"])))
    assert tables.rounds["round_no"] == [1, 2] and 3 not in tables.samples["round_no"]


def test_repeated_round_keeps_last_attempt(tmp_path):
    envs = _envs(tmp_path)
    redo = copy.deepcopy([env for env in envs if _at(3, -40.0) <= env["occurredAt"] <= _at(3, 41.0)])
    for env in redo:  # replay round 3 1000 s later with new event ids
        env["occurredAt"] = _iso((datetime.fromisoformat(env["occurredAt"]) - BASE).total_seconds() + 1000)
        for ev in env["events"]:
            ev["id"] = "redo-" + ev["id"]
    tables = _parse(tmp_path, envs + redo)
    assert tables.rounds["round_no"] == [1, 2, 3]
    assert tables.rounds["barrier_ts"][2] == pytest.approx((BASE + timedelta(seconds=1200)).timestamp())
    assert tables.contacts["round_no"].count(3) == 1


def test_game_restarted_under_rolled_back_id_survives(tmp_path):
    envs = _envs(tmp_path)
    first_g1 = next(i for i, env in enumerate(envs) if env["occurredAt"] == _iso(-100))
    envs[:first_g1] = [json.loads(json.dumps(env).replace('"g-dead"', '"g1"')) for env in envs[:first_g1]]
    tables = _parse(tmp_path, envs)
    assert tables.games["game_id"] == ["g1"] and tables.rounds["round_no"] == [1, 2, 3]
    assert tables.contacts["t"][0] == pytest.approx(6.0)


def test_second_feed_session_is_independent(tmp_path):
    envs = _envs(tmp_path)
    first = [env for env in envs if env["occurredAt"] <= _at(3, 5.0)]  # session 1 cut mid round 3
    second = [
        json.loads(json.dumps(env).replace('"g1"', '"g2"').replace('"g-dead"', '"g-dead2"')) | {"sequenceNumber": i + 1}
        for i, env in enumerate(envs)
    ]
    tables = _parse(tmp_path, first + second, valid=("g1", "g2"))
    assert _rows(tables.rounds, "game_id", "round_no") == [("g1", 1), ("g1", 2), ("g2", 1), ("g2", 2), ("g2", 3)]


def test_selfkill_and_selfrevive_use_the_actor(tmp_path):
    envs = _envs(tmp_path)
    dmg = _event(envs, "player-damaged-player", 3, 2.0)
    kill = _variant(dmg, "selfkilled", "self-k") | {"actor": dmg["target"]}  # 102 kills itself
    revive = _variant(kill, "selfrevived", "self-r")
    envs = _insert(_insert(envs, _at(3, 5.0), kill), _at(3, 8.0), revive)
    tables = _parse(tmp_path, envs)
    assert [(t, a) for r, p, t, a in _rows(tables.life, "round_no", "player_id", "t", "alive") if r == 3] == [
        (pytest.approx(5.0), False), (pytest.approx(8.0), True)
    ]


def test_inactive_players_ignored(tmp_path):
    envs = _envs(tmp_path)
    for env in envs:
        for ev in env["events"]:
            if ev["type"] == "round-ended-freezetime":
                team = ev["seriesState"]["games"][0]["teams"][0]
                bench = copy.deepcopy(team["players"][0]) | {"id": "106", "participationStatus": "inactive"}
                team["players"].append(bench)
    tables = _parse(tmp_path, envs)
    assert len(tables.players["player_id"]) == 10
    assert "106" not in tables.samples["player_id"] and "106" not in tables.loadouts["player_id"]


def test_null_position_is_skipped(tmp_path):
    envs = _envs(tmp_path)
    clock = _event(envs, "game-set-gameClock", 1, 5.0)
    clock["seriesState"]["games"][0]["teams"][0]["players"][0]["position"] = None  # seen in real feeds
    tables = _parse(tmp_path, envs)
    assert (1, "101", 5.0) not in _rows(tables.samples, "round_no", "player_id", "t")


def _move_after(envs, env: dict, anchor_at: str) -> list[dict]:
    """Place `env` in file order right after the envelope at `anchor_at`, keeping its own time."""
    rest = [e for e in envs if e is not env]
    i = next(i for i, e in enumerate(rest) if e["occurredAt"] == anchor_at)
    return rest[: i + 1] + [env] + rest[i + 1 :]


def test_samples_compressed_in_time_order(tmp_path):
    envs = _envs(tmp_path)
    late = copy.deepcopy(next(env for env in envs if env["occurredAt"] == _at(1, 10.0)))
    late["occurredAt"] = _at(1, 10.5)  # 101 still at x=-4000, but filed after t=11 (real feeds step back < 1 s)
    tables = _parse(tmp_path, _move_after([*envs, late], late, _at(1, 11.0)))
    s101 = [(t, x) for r, p, t, x in _rows(tables.samples, "round_no", "player_id", "t", "x") if (r, p) == (1, "101")]
    assert [t for t, _ in s101] == sorted(t for t, _ in s101)
    assert (pytest.approx(10.5), -4000) in s101 and (pytest.approx(10.0), -4000) not in s101


def test_life_rows_in_time_order(tmp_path):
    envs = _envs(tmp_path)
    revive = next(env for env in envs if env["occurredAt"] == _at(1, 20.0) and env["events"][0]["type"] == "player-revived-player")
    tables = _parse(tmp_path, _move_after(envs, revive, _at(1, 6.0)))
    assert _rows(tables.life, "player_id", "t", "alive") == [("101", pytest.approx(7.0), False), ("101", pytest.approx(20.0), True)]
