"""One pass over a GRID VALORANT series feed into per-round column tables.

Reversals (`!` events with `revertedEventId`) are applied at the end: any row (position samples
excepted) or round boundary created by a reverted event is dropped, so a rewound round only keeps what the
replay produced. A round number that starts again replaces the earlier attempt.
"""

import math
from dataclasses import dataclass, field
from pathlib import Path

from tells.ingest.feed import iter_events


def _cols(*names: str):
    return lambda: {n: [] for n in names}


@dataclass
class SeriesTables:
    games: dict[str, list] = field(default_factory=_cols("series_id", "game_id", "map", "min_x", "min_y", "max_x", "max_y"))
    loadouts: dict[str, list] = field(default_factory=_cols("game_id", "round_no", "player_id", "has_operator"))
    rounds: dict[str, list] = field(default_factory=_cols("game_id", "round_no", "barrier_ts", "end_ts", "winner_team_id", "first_contact_t"))
    round_teams: dict[str, list] = field(default_factory=_cols("game_id", "round_no", "team_id", "side", "loadout_value", "score_before"))
    players: dict[str, list] = field(default_factory=_cols("game_id", "player_id", "team_id", "name", "agent"))
    samples: dict[str, list] = field(default_factory=_cols("game_id", "round_no", "player_id", "t", "x", "y"))
    life: dict[str, list] = field(default_factory=_cols("game_id", "round_no", "player_id", "t", "alive"))
    contacts: dict[str, list] = field(default_factory=_cols("game_id", "round_no", "t", "actor_id", "target_id", "kind"))
    plants: dict[str, list] = field(default_factory=_cols("game_id", "round_no", "player_id", "t", "x", "y"))
    ability_events: dict[str, list] = field(default_factory=_cols("grid_event_id", "game_id", "round_no", "player_id", "t"))

    def add(self, table: str, *row) -> None:
        for col, value in zip(getattr(self, table).values(), row, strict=True):
            col.append(value)


@dataclass
class _Round:
    no: int
    start: tuple[str, float]  # (event id, ts) of each boundary
    barrier: tuple[str, float] | None = None
    end: tuple[str, float] | None = None
    won: tuple[str, str] | None = None  # (event id, team id)
    teams: list[tuple] = field(default_factory=list)  # (team id, side, loadout value, score) at barrier drop
    loadouts: dict[str, bool] = field(default_factory=dict)  # active player id -> has Operator
    samples: dict[str, list] = field(default_factory=dict)  # player id -> [(ts, x, y)], every state seen
    rows: list[tuple] = field(default_factory=list)  # (table, event id, ts, player id, *rest)


@dataclass
class _Game:
    id: str
    info: tuple | None = None  # (map, min_x, min_y, max_x, max_y)
    players: dict[str, tuple] = field(default_factory=dict)  # player id -> (team id, name, agent)
    rounds: dict[int, _Round] = field(default_factory=dict)


def _round_no(event: dict) -> int | None:
    for ref in (event["actor"], event["target"]):
        if ref["type"] == "round":
            return int(ref["id"].removeprefix("round-"))
    return None


def _current(event: dict, game_id: str) -> dict | None:
    return next((g for g in event.get("seriesState", {}).get("games", []) if g["id"] == game_id), None)


def _read_full_state(game: _Game, rnd: _Round, state: dict) -> None:
    rnd.teams, rnd.loadouts = [], {}
    for team in state["teams"]:
        rnd.teams.append((team["id"], team["side"], team["loadoutValue"], team["score"]))
        for p in team["players"]:
            if p.get("participationStatus", "active") != "active":
                continue  # benched or substituted player
            items = p.get("inventory", {}).get("items", [])
            rnd.loadouts[p["id"]] = any(i["name"] == "Operator" for i in items)
            game.players[p["id"]] = (team["id"], p["name"], p["character"]["name"])


def parse_series(feed_path: Path, valid_game_ids: set[str]) -> SeriesTables:
    games: dict[str, _Game] = {}
    reverted: set[str] = set()
    series_id = None
    game = rnd = None
    for fe in iter_events(feed_path):
        e, ts = fe.event, fe.ts
        kind = e["type"]
        if "revertedEventId" in e:
            reverted.add(e["revertedEventId"])
        series_id = series_id or e.get("seriesState", {}).get("id")

        if kind == "grid-started-feed":  # a new feed session: nothing carries over
            game = rnd = None
        elif kind == "series-started-game":
            gid = e["target"]["id"]
            game, rnd = games.setdefault(gid, _Game(gid)), None
        elif kind == "series-!started-game":
            games.pop(e["target"]["id"], None)  # rows so far die; a later start under this id is new
            if game is not None and game.id == e["target"]["id"]:
                game = rnd = None
        elif kind == "game-started-round":
            gid = e["actor"]["id"]
            game = games.setdefault(gid, _Game(gid))
            n = _round_no(e)
            rnd = game.rounds[n] = _Round(n, (e["id"], ts))  # a repeated round number replaces the earlier attempt
        elif game is not None and (n := _round_no(e)) is not None:
            rnd = game.rounds.get(n, rnd)  # also follows rewinds back into an earlier round

        if game is None or rnd is None:
            continue
        state = _current(e, game.id)
        if game.info is None and state and "map" in state:
            b = state["map"]["bounds"]
            game.info = (state["map"]["name"], b["min"]["x"], b["min"]["y"], b["max"]["x"], b["max"]["y"])

        eid = e["id"]
        actor, target = e["actor"].get("id"), e["target"].get("id")
        if kind == "round-ended-freezetime" and state:
            rnd.barrier = (eid, ts)
            _read_full_state(game, rnd, state)
        elif kind == "game-ended-round":
            rnd.end = (eid, ts)
        elif kind == "team-won-round":
            rnd.won = (eid, actor)
        elif kind == "player-used-ability":
            rnd.rows.append(("ability_events", eid, ts, actor))
        elif kind in ("player-damaged-player", "player-killed-player"):
            if e["actor"]["state"].get("teamId") != e["target"]["state"].get("teamId"):
                rnd.rows.append(("contacts", eid, ts, actor, target, "kill" if kind == "player-killed-player" else "damage"))
            if kind == "player-killed-player":
                rnd.rows.append(("life", eid, ts, target, False))
        elif kind == "player-selfkilled-player":
            rnd.rows.append(("life", eid, ts, actor, False))
        elif kind == "player-revived-player":
            rnd.rows.append(("life", eid, ts, target, True))
        elif kind == "player-selfrevived-player":
            rnd.rows.append(("life", eid, ts, actor, True))

        if state is None or e["action"].startswith("!"):
            continue  # a reversal carries restored state stamped with the wrong time
        pos = {
            p["id"]: (p["position"]["x"], p["position"]["y"])
            for team in state.get("teams", []) for p in team.get("players", []) if p.get("position")
        }
        if kind == "player-completed-plantBomb":
            x, y = pos.get(actor, (math.nan, math.nan))
            rnd.rows.append(("plants", eid, ts, actor, x, y))
        for pid, xy in pos.items():
            rnd.samples.setdefault(pid, []).append((ts, *xy))

    return _tables(series_id, games, valid_game_ids, reverted)


def _tables(series_id, games: dict[str, _Game], valid: set[str], reverted: set[str]) -> SeriesTables:
    out = SeriesTables()

    def live(mark):
        return mark is not None and mark[0] not in reverted

    for game in games.values():
        if game.id not in valid or game.info is None:
            continue
        g = game.id
        out.add("games", series_id, g, *game.info)
        for pid, row in game.players.items():
            out.add("players", g, pid, *row)
        for n in sorted(game.rounds):
            r = game.rounds[n]
            if not (live(r.start) and live(r.barrier) and live(r.end)):
                continue  # rolled back or never completed
            start, barrier, end = r.start[1], r.barrier[1], r.end[1]
            contacts = []
            for table, eid, ts, *rest in sorted(r.rows, key=lambda row: row[2]):  # feeds step back in time < 1 s
                lo = start if table == "ability_events" else barrier
                if eid in reverted or not lo <= ts <= end:
                    continue
                t = ts - barrier
                if table == "ability_events":
                    out.add(table, eid, g, n, rest[0], t)
                elif table == "contacts":
                    out.add(table, g, n, t, *rest)
                    contacts.append(t)
                else:
                    out.add(table, g, n, rest[0], t, *rest[1:])
            winner = r.won[1] if live(r.won) else None
            out.add("rounds", g, n, barrier, end, winner, min(contacts, default=math.nan))
            for team in r.teams:
                out.add("round_teams", g, n, *team)
            for pid, has_op in r.loadouts.items():
                out.add("loadouts", g, n, pid, has_op)
                run: list[tuple] = []
                for ts, x, y in sorted(r.samples.get(pid, []), key=lambda s: s[0]):  # stable: file order breaks ties
                    if not barrier <= ts <= end:
                        continue
                    if len(run) >= 2 and run[-1][1:] == run[-2][1:] == (x, y):
                        run[-1] = (ts, x, y)  # keep only the first and last sample of a stationary run
                    else:
                        run.append((ts, x, y))
                for ts, x, y in run:
                    out.add("samples", g, n, pid, ts - barrier, x, y)
    return out
