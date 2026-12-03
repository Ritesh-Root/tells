import shutil

import duckdb
import pytest
from fastapi.testclient import TestClient

from tells.analysis.setups import site_area
from tells.api import app as api_app
from tells.api.app import create_app
from tells.cli import main
from tests.fixtures.synth import PLAYERS


def _client(db, static_dir=None, map_min_games=1) -> TestClient:
    # the server only answers loopback Host headers; TestClient's default is "testserver"
    # map_min_games=1: the fixture map has one game, below the real 10-game floor
    return TestClient(create_app(db, static_dir, map_min_games), base_url="http://127.0.0.1")


@pytest.fixture(scope="module")
def client(fixture_db_path):
    with _client(fixture_db_path) as c:
        yield c


@pytest.fixture(scope="module")
def rich_db(fixture_db_path, tmp_path_factory):
    """The fixture DB plus copies of game g1 (g2 same series, g3 a later series) and plants in three clusters,
    so team 100 has three eligible defensive rounds on haven (round 1 of each game) and the map has sites."""
    db = tmp_path_factory.mktemp("rich") / "r.duckdb"
    shutil.copy(fixture_db_path, db)
    con = duckdb.connect(str(db))
    con.execute("INSERT INTO series VALUES ('900002', 'Synthetic Cup', '2026-09-10T12:00:00.000Z')")
    for gid, sid in (("g2", "900001"), ("g3", "900002")):
        con.execute("INSERT INTO games SELECT ?, ?, map, min_x, min_y, max_x, max_y FROM games WHERE game_id = 'g1'", [sid, gid])
        for table in ("loadouts", "rounds", "round_teams", "players", "samples", "life", "contacts", "plants", "casts"):
            cols = [c for c, in con.execute("SELECT column_name FROM information_schema.columns WHERE table_name = ? ORDER BY ordinal_position", [table]).fetchall()]
            sel = ", ".join("?" if c == "game_id" else c for c in cols)
            con.execute(f"INSERT INTO {table} SELECT {sel} FROM {table} WHERE game_id = 'g1'", [gid])
    con.execute("UPDATE rounds SET winner_team_id = '100' WHERE game_id = 'g2' AND round_no = 1")
    con.execute("UPDATE rounds SET winner_team_id = NULL WHERE game_id = 'g3' AND round_no = 1")
    # ingest stores a missing double as NaN; the API must send null, not fail
    con.execute("UPDATE round_teams SET loadout_value = 'NaN' WHERE game_id = 'g3' AND round_no = 1 AND team_id = '100'")
    rows = [("g1", 1, "202", 30.0, mx + dx, my) for mx, my in ((-4000, 0), (0, 4000), (4000, 0)) for dx in (-50, 0, 50)]
    con.executemany("INSERT INTO plants VALUES (?, ?, ?, ?, ?, ?)", rows)
    con.close()
    return db


@pytest.fixture(scope="module")
def rich_client(rich_db):
    with _client(rich_db) as c:
        yield c


def test_teams(client):
    teams = client.get("/api/teams").json()
    assert {t["name"] for t in teams} == {"Alpha", "Bravo"}
    assert all(t["games"] == 1 and set(t) == {"team_id", "name", "games"} for t in teams)


def test_teams_sorted_by_games(rich_client):
    assert [t["games"] for t in rich_client.get("/api/teams").json()] == [3, 3]


def test_maps(client):
    assert client.get("/api/maps", params={"team_id": "100"}).json() == [{"map": "haven", "games": 1, "defense_rounds": 2}]
    assert client.get("/api/maps", params={"team_id": "nope"}).json() == []
    assert client.get("/api/maps").status_code == 422


def test_maps_endpoint_min_games(fixture_db_path, client):
    with _client(fixture_db_path, map_min_games=10**6) as c:
        assert c.get("/api/maps", params={"team_id": "100"}).json() == []
    assert [m["map"] for m in client.get("/api/maps", params={"team_id": "100"}).json()] == ["haven"]


def test_setups_too_few_rounds(client):
    body = client.get("/api/setups", params={"team_id": "100", "map": "haven"}).json()
    assert body["formations"] == [] and body["other_formations"] == [] and body["reason"] == "Not enough defensive rounds"
    assert body["excluded_early_contact"] == 1
    assert body["team"] == "Alpha" and body["map"] == "haven" and body["defense_rounds"] == 2 and body["eligible_rounds"] == 1


def test_setups_unknown_team_is_empty(client):
    body = client.get("/api/setups", params={"team_id": "999", "map": "haven"}).json()
    assert body["defense_rounds"] == 0 and body["formations"] == [] and body["reason"] == "Not enough defensive rounds"
    assert body["baseline"]["decided"] == 0 and body["op_rate"] is None and body["comp"] == []


def test_setups_unknown_map_404(client):
    assert client.get("/api/setups", params={"team_id": "100", "map": "notamap"}).status_code == 404


def test_setups_unknown_winner_is_null(rich_client):
    # R23: a round with no winner serialises won: null; the win count still treats it as not won (R15)
    [s] = rich_client.get("/api/setups", params={"team_id": "100", "map": "haven"}).json()["formations"]
    g3 = next(m for m in s["members"] if m["game_id"] == "g3")
    assert g3["won"] is None
    assert s["wins"] == 1


def test_setups_series_count(client, rich_client):
    # R24: distinct series over all of the team's defensive rounds on the map, early-contact rounds included
    plain = client.get("/api/setups", params={"team_id": "100", "map": "haven"}).json()
    rich = rich_client.get("/api/setups", params={"team_id": "100", "map": "haven"}).json()
    assert (plain["series"], plain["reason"]) == (1, "Not enough defensive rounds")
    assert (rich["series"], rich["defense_rounds"]) == (2, 6)


def test_setups_still_served_when_map_frame_is_404(client):
    # the plain fixture has one plant on haven: too few to find three sites
    assert client.get("/api/setups", params={"team_id": "100", "map": "haven"}).status_code == 200
    assert client.get("/api/mapframe/haven").status_code == 404


def test_setups_contract(rich_client):
    body = rich_client.get("/api/setups", params={"team_id": "100", "map": "haven"}).json()
    assert (body["defense_rounds"], body["excluded_early_contact"], body["eligible_rounds"], body["reason"]) == (6, 3, 3, None)
    assert body["other_formations"] == []
    [s] = body["formations"]
    assert s["rounds"] == 3 and s["series"] == 2 and s["opponents"] == ["Bravo"]
    assert s["share"] == 1.0 and s["interval"] == [1.0, 1.0]
    assert s["evidence"] == "3/3 rounds · 2 series · 1 opponent"
    assert s["wins"] == 1 and s["op_share"] == 1.0 and s["contact_between_share"] == 1.0
    assert s["medoid"] == {"game_id": "g1", "round_no": 1}
    assert (s["thin"], s["one_series"]) == (True, False)
    assert s["agents"] == ["cypher", "jett", "omen", "sage", "sova"]
    assert body["comp"] == s["agents"]
    assert body["op_rate"] == 0.5  # g1 round 1 and its two copies have an Operator; the early-contact rounds are not
    assert body["baseline"] == {"won": 4, "decided": 5, "rate": 0.8, "interval": body["baseline"]["interval"], "series": 2}
    [v] = s["variants"]
    assert v["setup_id"] == s["formation"] + "#1" and v["rounds"] == 3 and v["stability"] >= 0.6
    # opening is 5.0 s (first contact 6.0 s); 101 dies at 7.0 s, so all five stand at the opening
    assert [p["player_id"] for p in s["opening"]] == ["101", "102", "103", "104", "105"]
    p105 = next(p for p in s["opening"] if p["player_id"] == "105")
    assert p105 == {"player_id": "105", "name": "alpha5", "agent": "jett", "has_operator": True, "x": -1500.0, "y": -2500.0}
    assert {p["player_id"] for p in s["later"]} == {"101", "102", "103", "104", "105"}  # 101 revived at 20 s
    members = s["members"]
    assert [(m["game_id"], m["date"]) for m in members] == [("g1", "2026-09-02"), ("g2", "2026-09-02"), ("g3", "2026-09-10")]
    assert [m["won"] for m in members] == [False, True, None]  # g3 has no winner
    assert members[2]["loadout_value"] is None
    m = members[0]
    assert set(m) == {"game_id", "round_no", "series_id", "date", "opponent", "won", "loadout_value", "economy", "early_contact", "opening", "later"}
    assert m["economy"] == "pistol"
    assert (m["series_id"], m["opponent"], m["loadout_value"], m["early_contact"]) == ("900001", "Bravo", 4000.0, False)
    assert m["opening"][0] == {"player_id": "101", "x": -4000.0, "y": 3000.0}
    assert {"player_id": "101", "x": -3000.0, "y": 3000.0} in m["later"]


def _setups_body(c, team="100"):
    return c.get("/api/setups", params={"team_id": team, "map": "haven"}).json()


def test_setups_formations_partition_eligible(rich_client):
    body = _setups_body(rich_client)
    assert body["formations"]
    assert sum(f["rounds"] for f in body["formations"]) + sum(o["rounds"] for o in body["other_formations"]) == body["eligible_rounds"]


def test_setups_baseline_counts_all_defense_rounds(rich_client):
    body = _setups_body(rich_client)
    b = body["baseline"]
    assert b["decided"] <= body["defense_rounds"] and b["decided"] > body["eligible_rounds"] - 1
    assert b["rate"] == b["won"] / b["decided"]
    assert b["series"] == body["series"]


def test_setups_members_have_economy_words(rich_client):
    members = [m for f in _setups_body(rich_client)["formations"] for m in f["members"]]
    assert members and {m["economy"] for m in members} <= {"pistol", "eco", "half", "full", None}
    # g3's round-1 loadout is NaN but round 1 is a pistol round, so it still reads "pistol"
    g3 = next(m for m in members if m["game_id"] == "g3")
    assert (g3["loadout_value"], g3["economy"]) == (None, "pistol")


def test_setups_how_lost_counts_only_losses(rich_client):
    [f] = _setups_body(rich_client)["formations"]
    assert f["how_lost"]["lost"] == sum(m["won"] is False for m in f["members"]) == 1  # the unknown winner is not a loss
    [v] = f["variants"]
    assert v["how_lost"]["lost"] == sum(m["won"] is False for m in v["members"])
    assert f["how_lost"]["no_plant"]["count"] + sum(p["count"] for p in f["how_lost"]["plants"]) == f["how_lost"]["lost"]


def test_setups_thin_flag(rich_client):
    for f in _setups_body(rich_client)["formations"]:
        assert f["thin"] == (f["rounds"] < 5 or f["series"] == 1)
        assert f["one_series"] == (f["series"] == 1)


def test_setups_no_recurring_formation_reason(rich_db, monkeypatch):
    monkeypatch.setattr("tells.analysis.setups.FORMATION_MIN_ROUNDS", 99)
    with _client(rich_db) as c:  # a fresh app: the setups result is cached per app
        body = _setups_body(c)
    assert body["formations"] == [] and body["other_formations"] and body["reason"] == "No recurring setup yet"
    assert sum(o["rounds"] for o in body["other_formations"]) == body["eligible_rounds"]


@pytest.fixture(scope="module")
def reaction_client(rich_db, tmp_path_factory):
    """rich_db where player 105 walks from Mid to the B site after the first contact in all three round-1 games,
    plus a round 5 per game (a copy of round 1 before the walk, with the same opening and no contact row) as the no-contact base."""
    db = tmp_path_factory.mktemp("react") / "r.duckdb"
    shutil.copy(rich_db, db)
    con = duckdb.connect(str(db))
    for table in ("loadouts", "rounds", "round_teams", "samples", "life"):
        cols = [c for c, in con.execute("SELECT column_name FROM information_schema.columns WHERE table_name = ? ORDER BY ordinal_position", [table]).fetchall()]
        sel = ", ".join("5" if c == "round_no" else "6.0" if table == "rounds" and c == "first_contact_t" else c for c in cols)
        con.execute(f"INSERT INTO {table} SELECT {sel} FROM {table} WHERE round_no = 1")
    con.execute("UPDATE samples SET x = 0, y = 4000 WHERE player_id = '105' AND round_no = 1 AND t > 10")
    con.execute("UPDATE players SET agent = 'sage' WHERE game_id = 'g3' AND player_id = '105'")  # a different agent in one moved round
    # the fixture samples only the first and last second: add a stay at the start spot to 10 s, then the B site from 20 s
    for gid in ("g1", "g2", "g3"):
        con.execute("INSERT INTO samples VALUES (?, 1, '105', 10.0, -1500, -2500), (?, 1, '105', 20.0, 0, 4000)", [gid, gid])
    con.close()
    with _client(db) as c:
        yield c


def test_setups_reactions_scoped_to_formation(reaction_client):
    [f] = _setups_body(reaction_client)["formations"]
    assert f["reactions"]
    sites = reaction_client.get("/api/mapframe/haven").json()["sites"]
    openings = {(p["player_id"], site_area(p["x"], p["y"], sites)) for m in f["members"] for p in m["opening"]}
    assert all((r["player_id"], r["from"]) in openings for r in f["reactions"])
    r = next(r for r in f["reactions"] if r["player_id"] == "105")
    # agent is the mode over the moved rounds (jett in g1 and g2, sage in g3), so it is flagged as not unanimous
    assert (r["name"], r["agent"], r["agent_mostly"], r["from"], r["to"]) == ("alpha5", "jett", True, "Mid", site_area(0, 4000, sites))
    assert (r["moved"], r["rounds"], r["series"], r["base_moved"], r["base_rounds"]) == (3, 3, 2, 0, 3)
    assert sorted(map(tuple, r["round_keys"])) == [("g1", 1), ("g2", 1), ("g3", 1)]


def test_mapframe_shape(rich_client):
    f = rich_client.get("/api/mapframe/haven").json()
    assert set(f) == {"map", "bounds", "cell", "rows", "cols", "walkable", "sites", "spawns", "site_letters_verified"}
    assert f["rows"] == f["cols"] == 60 and len(f["walkable"]) == 3600
    assert [s["label"] for s in f["sites"]] == ["A", "B", "C"]
    assert set(f["spawns"]) == {"attacker", "defender"}


def test_round_detail(client):
    r = client.get("/api/rounds/g1/1").json()
    assert len(r["players"]) == 10 and any(e["kind"] == "plant" and e["t"] == 30.0 for e in r["events"])
    assert r["opening_t"] == 5.0


def test_round_detail_fields(client):
    r = client.get("/api/rounds/g1/1").json()
    assert (r["game_id"], r["round_no"], r["map"], r["winner_team_id"], r["later_t"], r["end_t"]) == ("g1", 1, "haven", "200", 25.0, 41.0)
    p = next(p for p in r["players"] if p["player_id"] == "101")
    assert (p["name"], p["team_id"], p["side"], p["agent"]) == ("alpha1", "100", "defender", "cypher")
    assert p["life"] == [[7.0, False], [20.0, True]]
    assert all(len(s) == 3 for s in p["samples"]) and [s[0] for s in p["samples"]] == sorted(s[0] for s in p["samples"])
    assert [e["t"] for e in r["events"]] == sorted(e["t"] for e in r["events"])
    keys = {"t", "kind", "actor_id", "target_id", "x", "y", "ability", "vx", "vy"}
    assert all(set(e) == keys for e in r["events"])
    cast = next(e for e in r["events"] if e["kind"] == "cast")
    assert (cast["actor_id"], cast["ability"], cast["x"], cast["y"], cast["vx"], cast["vy"]) == ("201", "shock-bolt", 1000.0, 2000.0, 1.0, 0.0)
    plant = next(e for e in r["events"] if e["kind"] == "plant")
    assert (plant["actor_id"], plant["x"], plant["y"], plant["vx"]) == ("202", 1000.0, 4000.0, None)


def test_kill_event_at_victim_position(client):
    events = client.get("/api/rounds/g1/1").json()["events"]
    kill = next(e for e in events if e["kind"] == "kill")
    victim = PLAYERS["101"][3]
    assert (kill["actor_id"], kill["target_id"], kill["t"]) == ("201", "101", 7.0)
    assert (kill["x"], kill["y"]) == victim and (kill["vx"], kill["ability"]) == (None, None)
    damage = next(e for e in events if e["kind"] == "damage")
    assert (damage["x"], damage["y"]) == victim


def test_unknown_round_404(client):
    assert client.get("/api/rounds/nope/1").status_code == 404


def test_round_no_must_be_small_int(client):
    assert client.get("/api/rounds/g1/abc").status_code == 422
    assert client.get(f"/api/rounds/g1/{10**30}").status_code == 422


def test_unknown_map_404(client):
    assert client.get("/api/mapframe/notamap").status_code == 404


def test_sql_injection_string_is_plain_404(client):
    assert client.get("/api/rounds/' or 1=1 --/1").status_code == 404


def test_static_dir_served_after_api(fixture_db_path, tmp_path):
    (tmp_path / "index.html").write_text("<p>tells</p>")
    with _client(fixture_db_path, tmp_path) as c:
        assert c.get("/").text == "<p>tells</p>"
        assert c.get("/api/teams").status_code == 200


def test_rebound_host_is_refused(fixture_db_path, tmp_path):
    # DNS rebinding: a page on another name that resolves to 127.0.0.1 must not read the API or the app
    (tmp_path / "index.html").write_text("<p>tells</p>")
    with _client(fixture_db_path, tmp_path) as c:
        evil = {"host": "evil.example:8765"}
        assert c.get("/api/teams", headers=evil).status_code == 400
        assert c.get("/", headers=evil).status_code == 400
        for host in ("127.0.0.1:8765", "localhost:8765", "[::1]:8765"):
            assert c.get("/api/teams", headers={"host": host}).status_code == 200


def test_no_api_docs(client):
    assert [client.get(u).status_code for u in ("/docs", "/redoc", "/openapi.json")] == [404, 404, 404]


def test_serve_without_db_exits_2(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TELLS_DB", str(tmp_path / "missing.duckdb"))
    assert main(["serve", "--no-browser"]) == 2
    assert "Run `tells ingest` first" in capsys.readouterr().err


def test_serve_bad_db_path_exits_2(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TELLS_DB", str(tmp_path / "cache.sqlite"))
    assert main(["serve", "--no-browser"]) == 2
    assert ".duckdb" in capsys.readouterr().err


def test_serve_binds_loopback(fixture_db_path, monkeypatch):
    import uvicorn

    seen = {}
    monkeypatch.setenv("TELLS_DB", str(fixture_db_path))
    monkeypatch.setattr(uvicorn.Server, "run", lambda self, sockets=None: seen.update(host=self.config.host, port=self.config.port))
    assert main(["serve", "--no-browser", "--port", "9001"]) == 0
    assert (seen["host"], seen["port"]) == ("127.0.0.1", 9001)


def test_serve_port_in_use_exits_without_opening_browser(fixture_db_path, monkeypatch, capsys):
    import socket
    import webbrowser

    opened = []
    monkeypatch.setenv("TELLS_DB", str(fixture_db_path))
    monkeypatch.setattr(webbrowser, "open", opened.append)
    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        port = busy.getsockname()[1]
        assert main(["serve", "--port", str(port)]) == 2
    assert f"Could not start the server on 127.0.0.1:{port}" in capsys.readouterr().err
    assert opened == []


def test_serve_opens_browser_once_started(fixture_db_path, monkeypatch):
    import socket
    import threading
    import webbrowser

    import uvicorn

    opened, done = [], threading.Event()
    monkeypatch.setenv("TELLS_DB", str(fixture_db_path))
    monkeypatch.setattr(webbrowser, "open", lambda url: (opened.append(url), done.set()))

    async def stop_at_once(self):  # start, then shut down instead of serving forever
        assert self.started

    monkeypatch.setattr(uvicorn.Server, "main_loop", stop_at_once)
    with socket.socket() as probe:  # a port that was free a moment ago
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    assert main(["serve", "--port", str(port)]) == 0
    assert done.wait(5) and opened == [f"http://127.0.0.1:{port}/"]


def test_serve_db_open_error_exits_2_with_one_line(fixture_db_path, monkeypatch, capsys):
    def held(*_a, **_kw):
        raise duckdb.IOException("Could not set lock on file: Conflicting lock is held")

    monkeypatch.setenv("TELLS_DB", str(fixture_db_path))
    monkeypatch.setattr(api_app.duckdb, "connect", held)
    assert main(["serve", "--no-browser"]) == 2
    err = capsys.readouterr().err
    assert f"Could not open {fixture_db_path}: close other programs using it" in err
    assert "Traceback" not in err and err.count("\n") == 1


def test_unexpected_mapframe_error_is_500_not_404(fixture_db_path, monkeypatch):
    def broken(cur, map_name):
        raise ValueError("secret detail")

    monkeypatch.setattr(api_app, "build_mapframe", broken)
    with TestClient(create_app(fixture_db_path), base_url="http://127.0.0.1", raise_server_exceptions=False) as c:
        r = c.get("/api/mapframe/haven")
    assert r.status_code == 500 and "secret" not in r.text


def test_round_over_before_later_t_has_empty_later(rich_db, tmp_path):
    db = tmp_path / "short.duckdb"
    shutil.copy(rich_db, db)
    with duckdb.connect(str(db)) as con:
        con.execute("UPDATE rounds SET end_ts = barrier_ts + 20.0 WHERE game_id = 'g1' AND round_no = 1")
    with _client(db) as c:
        [s] = c.get("/api/setups", params={"team_id": "100", "map": "haven"}).json()["formations"]
    assert s["medoid"] == {"game_id": "g1", "round_no": 1} and s["later"] == [] and len(s["opening"]) == 5
    later = {m["game_id"]: m["later"] for m in s["members"]}
    assert later["g1"] == [] and len(later["g2"]) == len(later["g3"]) == 5


def test_serve_ctrl_c_exits_0_without_traceback(fixture_db_path, monkeypatch, capsys):
    import uvicorn

    def interrupted(self, sockets=None):  # uvicorn re-raises SIGINT after a graceful shutdown
        raise KeyboardInterrupt

    monkeypatch.setenv("TELLS_DB", str(fixture_db_path))
    monkeypatch.setattr(uvicorn.Server, "run", interrupted)
    assert main(["serve", "--no-browser", "--port", "9002"]) == 0
    assert "Traceback" not in capsys.readouterr().err
