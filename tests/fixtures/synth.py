"""Synthetic data repo in the shape of the real GRID data. Every value is invented.

One series (900001): an abandoned game rolled back by `series-!started-game`, then
game `g1` with three rounds. Round time t is seconds since barrier drop; barrier
drop of round N is BASE + 100 * (N - 1) seconds.
"""

import csv
import itertools
import json
from collections.abc import Callable
from compression import zstd
from datetime import UTC, datetime, timedelta
from pathlib import Path

SERIES_ID = "900001"
GAME_ID = "g1"
DEAD_GAME_ID = "g-dead"
ABILITY_EVENT_ID = "evt-ability-r1-t3"
BASE = datetime(2026, 9, 2, 23, 59, 6, tzinfo=UTC)

TEAMS = {"100": "Alpha", "200": "Bravo"}
# player id -> (team id, name, agent, position); 101 moves, see _pos
PLAYERS = {
    "101": ("100", "alpha1", "cypher", (-4000.0, 3000.0)),
    "102": ("100", "alpha2", "sova", (-3500.0, -1000.0)),
    "103": ("100", "alpha3", "omen", (-2500.0, 2000.0)),
    "104": ("100", "alpha4", "sage", (-4500.0, 1500.0)),
    "105": ("100", "alpha5", "jett", (-1500.0, -2500.0)),
    "201": ("200", "bravo1", "phoenix", (2000.0, -3000.0)),
    "202": ("200", "bravo2", "phoenix", (1000.0, 4000.0)),
    "203": ("200", "bravo3", "phoenix", (3000.0, 1000.0)),
    "204": ("200", "bravo4", "phoenix", (4000.0, -1000.0)),
    "205": ("200", "bravo5", "phoenix", (2500.0, 3500.0)),
}
SIDES = {
    1: {"100": "defender", "200": "attacker"},
    2: {"100": "attacker", "200": "defender"},
    3: {"100": "defender", "200": "attacker"},
}
WINNER = {1: "200", 2: "100", 3: "100"}
WIN_T = {1: 40, 2: 35, 3: 30}
# round -> scripted live events: (t, kind, *player ids)
SCRIPT = {
    1: [
        (3.0, "ability", "201"),
        (6.0, "damage", "201", "101"),
        (7.0, "kill", "201", "101"),
        (20.0, "revive", "104", "101"),
        (30.0, "plant", "202"),
    ],
    2: [(10.0, "damage", "101", "201")],
    3: [(2.0, "damage", "201", "102")],
}


def _iso(offset: float) -> str:
    stamp = BASE + timedelta(seconds=offset)
    return stamp.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _pos(pid: str, t: float) -> dict:
    x, y = PLAYERS[pid][3]
    return {"x": -3000.0 if pid == "101" and t > 10 else x, "y": y}


def _alive(pid: str, rn: int, t: float) -> bool:
    return not (pid == "101" and rn == 1 and 7 <= t < 20)


def _score(tid: str, rn: int, after: bool) -> int:
    return sum(WINNER[k] == tid for k in range(1, rn + after))


def _items(pid: str, rn: int) -> list[dict]:
    names = ["Melee", "Classic"] + (["Operator"] if pid == "105" and rn == 1 else [])
    return [
        {"id": n.lower(), "name": n, "quantity": 1, "equipped": 1, "stashed": 0}
        for n in names
    ]


def _players(tid: str, rn: int, t: float, full: bool) -> list[dict]:
    out = []
    for pid, (team, name, agent, _) in PLAYERS.items():
        if team != tid:
            continue
        p = {
            "id": pid, "name": name, "money": 0, "loadoutValue": 0, "netWorth": 0,
            "position": _pos(pid, t),
        }
        if full:
            p |= {
                "participationStatus": "active",
                "character": {"name": agent, "id": agent},
                "inventory": {"items": _items(pid, rn)}, "abilities": [],
                "alive": _alive(pid, rn, t), "currentHealth": 100, "maxHealth": 100,
                "currentArmor": 0, "ultimatePoints": 0,
            }
        out.append(p)
    return out


def _segments(rn: int, t: float, after: bool) -> list[dict]:
    segs = []
    for k in range(1, rn + 1):
        done = k < rn or after
        segs.append({
            "id": f"round-{k}", "type": "round", "sequenceNumber": k,
            "started": True, "finished": done, "startedAt": _iso(100.0 * (k - 1) - 40),
            "teams": [
                {"id": tid, "name": n, "side": SIDES[k][tid], "won": done and WINNER[k] == tid}
                for tid, n in TEAMS.items()
            ],
            "segments": [{
                "id": f"freezetime-{k}", "type": "freezetime", "sequenceNumber": k,
                "started": True, "finished": k < rn or t >= 0,
            }],
        })
    return segs


def _game(gid: str, rn: int, t: float, full=False, after=False, seg=False) -> dict:
    clock = {"id": "clock-1", "type": "gameClock", "currentSeconds": 100 - int(t)}
    teams = []
    for tid, tname in TEAMS.items():
        team = {
            "id": tid, "money": 0, "loadoutValue": 4000, "netWorth": 4000,
            "players": _players(tid, rn, t, full),
        }
        if full:
            team |= {
                "name": tname, "side": SIDES[rn][tid], "won": False,
                "score": _score(tid, rn, after),
            }
        teams.append(team)
    game = {"id": gid, "sequenceNumber": 1, "clock": clock, "teams": teams}
    if full:
        name = "ascent" if gid == DEAD_GAME_ID else "haven"
        game["clock"] = clock | {"ticking": True, "ticksBackwards": True}
        game |= {
            "statePath": [{"id": gid}],
            "map": {
                "id": f"map-{name}", "name": name,
                "bounds": {"min": {"x": -6000.0, "y": -6000.0}, "max": {"x": 6000.0, "y": 6000.0}},
            },
            "titleVersion": {"name": "12.04"}, "type": "ESPORTS",
            "started": True, "finished": False, "paused": False, "startedAt": _iso(-100),
            "structures": [], "nonPlayerCharacters": [],
            "segments": _segments(rn, t, after), "draftActions": [], "duration": "PT0S",
        }
    elif seg:
        game["segments"] = [{"id": f"round-{rn}", "type": "round", "sequenceNumber": rn}]
    return game


def _series_full(games: list[dict]) -> dict:
    teams = [
        {
            "id": tid, "name": n, "score": 0, "won": False,
            "players": [
                {"id": pid, "name": p[1], "participationStatus": "active"}
                for pid, p in PLAYERS.items() if p[0] == tid
            ],
        }
        for tid, n in TEAMS.items()
    ]
    return {
        "id": SERIES_ID, "title": {"nameShortened": "val"}, "format": "best-of-3",
        "started": True, "startedAt": _iso(-400), "finished": False, "valid": True,
        "teams": teams, "games": games, "draftActions": [], "duration": "PT0S",
    }


def _partial(gid: str, rn: int, t: float, seg=False) -> dict:
    return {"id": SERIES_ID, "games": [_game(gid, rn, t, seg=seg)]}


def _ref(type_: str, id_: str, **fields) -> dict:
    return {
        "type": type_, "id": id_,
        "stateDelta": {"id": id_, **fields}, "state": {"id": id_, **fields},
    }


def _player(pid: str, rn: int, t: float, delta: dict | None = None) -> dict:
    team, name, _, _ = PLAYERS[pid]
    game = {"id": pid, "name": name, "money": 0, "loadoutValue": 0, "netWorth": 0, "position": _pos(pid, t)}
    return {
        "type": "player", "id": pid,
        "stateDelta": {"id": pid, "game": {"id": pid, **(delta or {})}},
        "state": {"id": pid, "name": name, "teamId": team, "side": SIDES[rn][team], "game": game},
    }


class _Feed:
    def __init__(self) -> None:
        self.envelopes: list[dict] = []
        self._ids = itertools.count(1)

    def event(self, actor, action, target, state=None, full=False, event_id=None, delta=None, **extra) -> dict:
        ev = {
            "id": event_id or f"evt-{next(self._ids):05d}",
            "type": f"{actor['type']}-{action}-{target['type']}",
            "includesFullState": full, "actor": actor, "action": action, "target": target,
        }
        if state is not None:
            ev["seriesState"] = state
            # shortcut: minimal delta (touched game ids only unless given), enough to carry the real field
            ev["seriesStateDelta"] = delta or {"id": SERIES_ID, "games": [{"id": g["id"]} for g in state["games"]]}
        return ev | extra

    def emit(self, offset: float, *events: dict) -> None:
        n = len(self.envelopes) + 1
        self.envelopes.append({
            "id": f"env-{n:05d}", "correlationId": "corr-1", "occurredAt": _iso(offset),
            "seriesId": SERIES_ID, "sequenceNumber": n, "events": list(events),
        })


def _clock(f: _Feed, gid: str, rn: int, t: float) -> dict:
    clock = {"id": "clock-1", "type": "gameClock", "ticksBackwards": True, "currentSeconds": 100 - int(t)}
    return f.event(
        _ref("game", gid, clock=clock), "set", _ref("gameClock", "clock-1", **clock), _partial(gid, rn, t),
        delta={"id": SERIES_ID, "games": [{"id": gid, "clock": clock}]},
    )


def _damage(f, gid, rn, t, a, b):
    return f.event(
        _player(a, rn, t, {"damageDealt": 26}), "damaged",
        _player(b, rn, t, {"damageTaken": 26, "currentHealth": -26}), _partial(gid, rn, t, seg=True),
    )


def _kill(f, gid, rn, t, a, b):
    return f.event(
        _player(a, rn, t, {"kills": 1}), "killed",
        _player(b, rn, t, {"deaths": 1, "alive": False, "currentHealth": 0}), _partial(gid, rn, t, seg=True),
    )


def _revive(f, gid, rn, t, a, b):
    return f.event(
        _player(a, rn, t), "revived", _player(b, rn, t, {"alive": True, "currentHealth": 100}),
        _partial(gid, rn, t, seg=True),
    )


def _ability(f, gid, rn, t, a):
    return f.event(
        _player(a, rn, t, {"abilities": [{"id": "shock-bolt", "name": "shock-bolt", "ready": False, "charges": -1}]}),
        "used", _ref("ability", "shock-bolt", name="shock-bolt", ready=False, charges=0),
        _partial(gid, rn, t), event_id=ABILITY_EVENT_ID,
    )


def _plant(f, gid, rn, t, a):
    objective = {"id": "plantBomb", "type": "plantBomb", "completedFirst": True, "completionCount": 1}
    return f.event(
        _player(a, rn, t, {"objectives": [objective]}), "completed", _ref("plantBomb", "plantBomb", **objective),
        _series_full([_game(gid, rn, t, full=True)]), full=True,
    )


def _won(f, gid, rn, t):
    winner = WINNER[rn]
    return f.event(
        _ref("team", winner, game={"id": winner, "score": _score(winner, rn, True)},
             round={"id": winner, "won": True, "winType": "opponentEliminated"}),
        "won", _ref("round", f"round-{rn}", type="round", sequenceNumber=rn),
        _partial(gid, rn, t, seg=True),
    )


_LIVE: dict[str, Callable] = {
    "clock": _clock, "ability": _ability, "damage": _damage, "kill": _kill,
    "revive": _revive, "plant": _plant, "won": _won,
}


def _emit_round(f: _Feed, rn: int) -> None:
    b = 100.0 * (rn - 1)
    rid = f"round-{rn}"
    f.emit(b - 40, f.event(
        _ref("game", GAME_ID), "started", _ref("round", rid, type="round", sequenceNumber=rn, started=True),
        _series_full([_game(GAME_ID, rn, -40.0, full=True)]), full=True,
    ))
    f.emit(b, f.event(
        _ref("round", rid, type="round", sequenceNumber=rn), "ended",
        _ref("freezetime", f"freezetime-{rn}", type="freezetime", sequenceNumber=rn, finished=True),
        _series_full([_game(GAME_ID, rn, 0.0, full=True)]), full=True,
    ), _clock(f, GAME_ID, rn, 0.0))

    # per-second clock samples first, then the scripted events and the win at the same second
    timeline = [(float(s), 0, "clock", ()) for s in range(1, WIN_T[rn] + 1)]
    timeline += [(t, 1, kind, tuple(ids)) for t, kind, *ids in SCRIPT[rn]]
    timeline.append((float(WIN_T[rn]), 2, "won", ()))
    for t, _, kind, ids in sorted(timeline, key=lambda x: x[:2]):
        f.emit(b + t, _LIVE[kind](f, GAME_ID, rn, t, *ids))

    end = float(WIN_T[rn]) + 1
    f.emit(b + end, f.event(
        _ref("game", GAME_ID), "ended", _ref("round", rid, type="round", sequenceNumber=rn, finished=True),
        _series_full([_game(GAME_ID, rn, end, full=True, after=True)]), full=True,
    ))


def _build_feed() -> list[dict]:
    f = _Feed()
    series = _ref("series", SERIES_ID)

    def start_game(gid: str, offset: float) -> dict:
        ev = f.event(series, "started", _ref("game", gid, started=True), _series_full([_game(gid, 1, 0.0, full=True)]), full=True)
        f.emit(offset, ev)
        return ev

    f.emit(-400, f.event(_ref("grid", "grid-1"), "started", _ref("feed", "feed-1", seriesId=SERIES_ID), full=True))

    # abandoned attempt: started, one round, one damage event, then rolled back
    started = start_game(DEAD_GAME_ID, -300)
    f.emit(-290, f.event(
        _ref("game", DEAD_GAME_ID), "started", _ref("round", "round-1", type="round", sequenceNumber=1),
        _series_full([_game(DEAD_GAME_ID, 1, 0.0, full=True)]), full=True,
    ))
    f.emit(-280, _damage(f, DEAD_GAME_ID, 1, 0.0, "201", "101"))
    f.emit(-270, f.event(
        series, "!started", _ref("game", DEAD_GAME_ID), _series_full([]), full=True,
        revertedEventId=started["id"],
        delta={"id": SERIES_ID, "games": [{"id": DEAD_GAME_ID, "statePath": []}]},
    ))

    start_game(GAME_ID, -100)
    for rn in (1, 2, 3):
        _emit_round(f, rn)
    return f.envelopes


def _frame(offset_ms: int, pos: tuple, vel: tuple = (0.0, 0.0, 0.0)) -> dict:
    xyz = ("x", "y", "z")
    return {
        "offset_ms": offset_ms, "position": dict(zip(xyz, map(float, pos))),
        "view": {"x": 1.0, "y": 0.0, "z": 0.0}, "velocity": dict(zip(xyz, map(float, vel))),
    }


def _casts() -> list[dict]:
    def cast(quality, in_grid, before, after, interpolated):
        return {
            "series_id": SERIES_ID, "game_id": GAME_ID,
            "grid_event_id": ABILITY_EVENT_ID if in_grid else None, "in_grid": in_grid,
            "occurred_at": _iso(3.0), "player_id": "201", "ability": "shock-bolt",
            "slot": "ABILITY_1", "charges_consumed": 1, "frame_before": before,
            "frame_after": after, "interpolated": interpolated, "quality": quality,
        }

    def interp(weight, pos, vel=(0.0, 0.0, 0.0)):
        f = _frame(0, pos, vel)
        return {"weight": weight, "position": f["position"], "view": f["view"], "velocity": f["velocity"]}

    w = round(50 / 950, 4)  # the far frame is 950 ms away, so the weight is tiny
    gap_xy = 10 + (900 - 10) * w
    return [
        cast("ok", True, _frame(-100, (800, 2000, 50), (2000, 0, 0)), _frame(100, (1200, 2000, 50), (2000, 0, 0)),
             interp(0.5, (1000, 2000, 50), (2000, 0, 0))),
        cast("gap_exceeded", False, _frame(-50, (10, 10, 0)), _frame(900, (900, 900, 0)), interp(w, (gap_xy, gap_xy, 0))),
        cast("missing_both", False, None, None, None),
    ]


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    with zstd.open(path, "wt", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")


def _write_csv(path: Path, rows: list[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def write_dataset(root: Path) -> Path:
    """Write a complete mini data repo under `root` and return `root`."""
    for sub in ("val", "val-ability-supplements", "meta"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    _write_jsonl(root / f"val/events_{SERIES_ID}_grid.jsonl.zst", _build_feed())
    _write_jsonl(root / f"val-ability-supplements/{SERIES_ID}.jsonl.zst", _casts())
    seen = _iso(0)
    _write_csv(root / "val/series.csv", [{
        "series_id": SERIES_ID, "event": "Synthetic Cup", "stage": "Group",
        "scheduled_start": seen, "teams": "Alpha vs Bravo",
        "file": f"val/events_{SERIES_ID}_grid.jsonl.zst",
        "ability_supplement": f"val-ability-supplements/{SERIES_ID}.jsonl.zst",
    }])
    _write_csv(root / "meta/games.csv", [{
        "title": "val", "series_id": SERIES_ID, "game_id": GAME_ID, "game_number": 1,
        "map": "haven", "patch": "12.04", "started_at": _iso(-100), "finished": True,
        "winner_team_id": "100",
        "team1_id": "100", "team1_name": "Alpha", "team1_side": SIDES[3]["100"], "team1_score": 2,
        "team2_id": "200", "team2_name": "Bravo", "team2_side": SIDES[3]["200"], "team2_score": 1,
        "session": 1, "session_valid": True,
    }])
    _write_csv(root / "meta/teams.csv", [{
        "title": "val", "team_id": tid, "name": n, "other_names": "", "series_count": 1,
        "events": "Synthetic Cup", "first_seen": seen, "last_seen": seen,
    } for tid, n in TEAMS.items()])
    _write_csv(root / "meta/players.csv", [{
        "title": "val", "player_id": pid, "name": name, "other_names": "",
        "latest_team_id": tid, "latest_team_name": TEAMS[tid], "team_ids": tid,
        "series_count": 1, "first_seen": seen, "last_seen": seen,
    } for pid, (tid, name, _, _) in PLAYERS.items()])
    return root
