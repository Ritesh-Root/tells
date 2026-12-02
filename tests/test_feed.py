import csv
import dataclasses
import json
from compression import zstd
from datetime import UTC, datetime

import pytest

from tells.ingest.feed import FeedEvent, iter_events
from tests.fixtures.synth import ABILITY_EVENT_ID, BASE, write_dataset

FEED = "val/events_900001_grid.jsonl.zst"


def _events(tmp_path):
    return list(iter_events(write_dataset(tmp_path) / FEED))


def test_iter_events_in_order(tmp_path):
    root = write_dataset(tmp_path)
    evs = list(iter_events(root / "val/events_900001_grid.jsonl.zst"))
    assert evs[0].event["type"] == "grid-started-feed"
    assert [e.ts for e in evs] == sorted(e.ts for e in evs)
    assert any(e.event["type"] == "series-!started-game" for e in evs)


def test_fixture_positions_on_every_live_event(tmp_path):
    root = write_dataset(tmp_path)
    live = [e for e in iter_events(root / "val/events_900001_grid.jsonl.zst") if e.event["type"] == "player-damaged-player"]
    for e in live:
        players = [p for t in e.event["seriesState"]["games"][0]["teams"] for p in t["players"]]
        assert len(players) == 10 and all("position" in p for p in players)


def test_ts_is_epoch_seconds_and_seq_is_envelope_sequence(tmp_path):
    evs = _events(tmp_path)
    barrier = next(e for e in evs if e.event["type"] == "round-ended-freezetime")
    assert barrier.ts == BASE.timestamp() == datetime(2026, 9, 2, 23, 59, 6, tzinfo=UTC).timestamp()
    assert isinstance(barrier.seq, int)
    with pytest.raises(dataclasses.FrozenInstanceError):
        barrier.seq = 0  # type: ignore[misc]
    assert FeedEvent(1.0, 2, {}) == FeedEvent(1.0, 2, {})


def test_envelope_with_two_events_yields_both_with_one_seq(tmp_path):
    evs = _events(tmp_path)
    barrier = next(i for i, e in enumerate(evs) if e.event["type"] == "round-ended-freezetime")
    assert evs[barrier + 1].event["type"] == "game-set-gameClock"
    assert evs[barrier + 1].seq == evs[barrier].seq and evs[barrier + 1].ts == evs[barrier].ts


def test_event_type_is_actor_action_target(tmp_path):
    for e in _events(tmp_path):
        ev = e.event
        assert ev["type"] == f"{ev['actor']['type']}-{ev['action']}-{ev['target']['type']}"


def test_rolled_back_game_is_reverted_by_id(tmp_path):
    evs = [e.event for e in _events(tmp_path)]
    undo = next(e for e in evs if e["type"] == "series-!started-game")
    started = [e for e in evs if e["type"] == "series-started-game"]
    assert undo["target"]["id"] == "g-dead"
    assert undo["revertedEventId"] == started[0]["id"] and started[0]["target"]["id"] == "g-dead"
    assert [e["target"]["id"] for e in started] == ["g-dead", "g1"]


def test_round_structure_and_barrier_times(tmp_path):
    evs = _events(tmp_path)
    barriers = [e for e in evs if e.event["type"] == "round-ended-freezetime"]
    assert [e.ts - BASE.timestamp() for e in barriers] == [0.0, 100.0, 200.0]
    assert all(e.event["includesFullState"] for e in barriers)
    started = [e.event for e in evs if e.event["type"] == "game-started-round" and e.event["actor"]["id"] == "g1"]
    assert [(e["target"]["id"], e["target"]["state"]["sequenceNumber"]) for e in started] == [("round-1", 1), ("round-2", 2), ("round-3", 3)]


def test_one_clock_sample_per_second_with_player_101_moving_at_ten_to_eleven(tmp_path):
    evs = _events(tmp_path)
    b1 = BASE.timestamp()
    xs = {}
    for e in evs:
        if e.event["type"] == "game-set-gameClock" and b1 <= e.ts <= b1 + 40:
            players = [p for t in e.event["seriesState"]["games"][0]["teams"] for p in t["players"]]
            assert len(players) == 10
            xs[round(e.ts - b1)] = next(p["position"]["x"] for p in players if p["id"] == "101")
    assert sorted(xs) == list(range(41))
    assert xs[10] == -4000 and xs[11] == -3000 and xs[1] == -4000 and xs[40] == -3000


def test_round_one_scenario_events(tmp_path):
    evs = _events(tmp_path)
    b1 = BASE.timestamp()

    def at(kind):
        return [(round(e.ts - b1, 3), e.event) for e in evs if e.event["type"] == kind and b1 <= e.ts <= b1 + 41]

    (t, dmg), = at("player-damaged-player")
    assert (t, dmg["actor"]["id"], dmg["target"]["id"]) == (6.0, "201", "101")
    (t, kill), = at("player-killed-player")
    assert (t, kill["actor"]["id"], kill["target"]["id"]) == (7.0, "201", "101")
    (t, rev), = at("player-revived-player")
    assert (t, rev["actor"]["id"], rev["target"]["id"]) == (20.0, "104", "101")
    (t, plant), = at("player-completed-plantBomb")
    planter = next(p for tm in plant["seriesState"]["games"][0]["teams"] for p in tm["players"] if p["id"] == "202")
    assert (t, plant["actor"]["id"], planter["position"]) == (30.0, "202", {"x": 1000.0, "y": 4000.0})
    (t, won), = at("team-won-round")
    assert (t, won["actor"]["id"], won["target"]["id"]) == (40.0, "200", "round-1")


def test_every_event_with_series_state_also_has_a_delta(tmp_path):
    for e in _events(tmp_path):
        ev = e.event
        assert ("seriesStateDelta" in ev) == ("seriesState" in ev)
        if "seriesStateDelta" in ev:
            assert ev["seriesStateDelta"]["id"] == "900001" and ev["seriesStateDelta"]["games"]
    clock = next(e.event for e in _events(tmp_path) if e.event["type"] == "game-set-gameClock")
    assert "currentSeconds" in clock["seriesStateDelta"]["games"][0]["clock"]


def test_rounds_two_and_three_scripted_events_and_wins(tmp_path):
    evs = _events(tmp_path)
    for rn, (damage, win_t) in {2: (("101", "201", 10.0), 35.0), 3: (("201", "102", 2.0), 30.0)}.items():
        b = BASE.timestamp() + 100 * (rn - 1)
        window = [e for e in evs if b <= e.ts <= b + win_t + 1]
        dmg = [e for e in window if e.event["type"] == "player-damaged-player"]
        assert [(e.event["actor"]["id"], e.event["target"]["id"], round(e.ts - b, 3)) for e in dmg] == [damage]
        won = [e for e in window if e.event["type"] == "team-won-round"]
        assert [(e.event["actor"]["id"], e.event["target"]["id"], round(e.ts - b, 3)) for e in won] == [("100", f"round-{rn}", win_t)]
        ended = [e for e in window if e.event["type"] == "game-ended-round"]
        assert [round(e.ts - b, 3) for e in ended] == [win_t + 1]
        xs = {}
        for e in window:
            if e.event["type"] == "game-set-gameClock":
                players = [p for t in e.event["seriesState"]["games"][0]["teams"] for p in t["players"]]
                xs[round(e.ts - b)] = next(p["position"] for p in players if p["id"] == "101")
        assert sorted(xs) == list(range(int(win_t) + 1))
        assert xs[10] == {"x": -4000.0, "y": 3000.0} and xs[11] == {"x": -3000.0, "y": 3000.0}


def test_barrier_full_state_has_sides_loadout_agents_and_one_operator(tmp_path):
    barriers = [e.event for e in _events(tmp_path) if e.event["type"] == "round-ended-freezetime"]
    sides, operators = [], []
    for rn, ev in enumerate(barriers, start=1):
        game = ev["seriesState"]["games"][0]
        assert (game["id"], game["map"]["name"], game["map"]["bounds"]["max"]) == ("g1", "haven", {"x": 6000.0, "y": 6000.0})
        sides.append({t["id"]: t["side"] for t in game["teams"]})
        for team in game["teams"]:
            assert team["loadoutValue"] == 4000
            for p in team["players"]:
                if any(i["name"] == "Operator" for i in p["inventory"]["items"]):
                    operators.append((rn, p["id"]))
                assert team["id"] != "200" or p["character"]["id"] == "phoenix"
    assert sides == [{"100": "defender", "200": "attacker"}, {"100": "attacker", "200": "defender"}, {"100": "defender", "200": "attacker"}]
    assert operators == [(1, "105")]
    first = barriers[0]["seriesState"]["games"][0]["teams"][0]
    assert {p["id"]: p["character"]["id"] for p in first["players"]} == {"101": "cypher", "102": "sova", "103": "omen", "104": "sage", "105": "jett"}
    assert [t["score"] for t in barriers[0]["seriesState"]["games"][0]["teams"]] == [0, 0]
    assert [t["score"] for t in barriers[2]["seriesState"]["games"][0]["teams"]] == [1, 1]


def _read_jsonl(path):
    with zstd.open(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def test_supplement_three_casts_one_joined_to_the_feed(tmp_path):
    root = write_dataset(tmp_path)
    rows = _read_jsonl(root / "val-ability-supplements/900001.jsonl.zst")
    assert [r["quality"] for r in rows] == ["ok", "gap_exceeded", "missing_both"]
    ok, gap, none = rows
    assert all((r["player_id"], r["ability"], r["game_id"]) == ("201", "shock-bolt", "g1") for r in rows)
    assert ok["in_grid"] is True and ok["grid_event_id"] == ABILITY_EVENT_ID
    assert ok["interpolated"]["position"] == {"x": 1000.0, "y": 2000.0, "z": 50.0}
    assert ok["interpolated"]["view"] == {"x": 1.0, "y": 0.0, "z": 0.0}
    assert gap["frame_before"]["offset_ms"] == -50 and gap["frame_before"]["position"] == {"x": 10.0, "y": 10.0, "z": 0.0}
    assert gap["frame_after"]["offset_ms"] == 900 and gap["frame_after"]["position"] == {"x": 900.0, "y": 900.0, "z": 0.0}
    assert none["interpolated"] is None
    cast = next(e for e in _events(tmp_path) if e.event["id"] == ABILITY_EVENT_ID)
    assert cast.event["type"] == "player-used-ability" and cast.ts - BASE.timestamp() == 3.0
    stamp = datetime.fromisoformat(ok["occurred_at"]).timestamp()
    assert stamp == cast.ts


def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_meta_csvs_use_real_headers_and_one_valid_game(tmp_path):
    root = write_dataset(tmp_path)
    games = _read_csv(root / "meta/games.csv")
    assert list(games[0]) == [
        "title", "series_id", "game_id", "game_number", "map", "patch", "started_at", "finished", "winner_team_id",
        "team1_id", "team1_name", "team1_side", "team1_score", "team2_id", "team2_name", "team2_side", "team2_score",
        "session", "session_valid",
    ]
    assert [(g["game_id"], g["session_valid"], g["map"], g["patch"]) for g in games] == [("g1", "True", "haven", "12.04")]
    assert list(_read_csv(root / "val/series.csv")[0]) == ["series_id", "event", "stage", "scheduled_start", "teams", "file", "ability_supplement"]
    assert [t["name"] for t in _read_csv(root / "meta/teams.csv")] == ["Alpha", "Bravo"]
    assert list(_read_csv(root / "meta/teams.csv")[0]) == ["title", "team_id", "name", "other_names", "series_count", "events", "first_seen", "last_seen"]
    players = _read_csv(root / "meta/players.csv")
    assert len(players) == 10 and list(players[0]) == [
        "title", "player_id", "name", "other_names", "latest_team_id", "latest_team_name", "team_ids", "series_count", "first_seen", "last_seen",
    ]
