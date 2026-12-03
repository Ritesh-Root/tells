"""Local JSON API over the DuckDB cache; optionally serves the built front end at `/`."""

import math
from collections import Counter, defaultdict
from contextlib import asynccontextmanager
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path
from typing import Annotated

import duckdb
import numpy as np
from fastapi import FastAPI, HTTPException, Query
from fastapi import Path as PathParam
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from tells.analysis.evidence import evidence_text, series_interval
from tells.analysis.mapframe import MapFrame, MapFrameError, build_mapframe
from tells.analysis.outcomes import (
    LostRound,
    baseline,
    economy_bucket,
    how_lost,
    lost_round_facts,
)
from tells.analysis.params import LATER_T, MAP_MIN_GAMES, MIN_SETUP_ROUNDS, THIN_ROUNDS
from tells.analysis.reactions import Reaction, find_reactions
from tells.analysis.setups import group_formations, site_area
from tells.analysis.snapshots import (
    PlayerPos,
    RoundSnapshots,
    opening_time,
    position_at,
    snapshots_for,
)

Name = Annotated[str, Query(min_length=1, max_length=64)]

# Defensive rounds of team ?2 on map ?3 with series, date, opponent, whether ?1 (the same team) won (NULL when the
# round has no winner), and economy.
_ROUND_META = """
    SELECT r.game_id, r.round_no, g.series_id, left(s.scheduled_start, 10), coalesce(t.name, o.team_id, 'unknown'),
           r.winner_team_id = ?, rt.loadout_value
    FROM round_teams rt
    JOIN games g USING (game_id)
    JOIN rounds r USING (game_id, round_no)
    LEFT JOIN series s ON s.series_id = g.series_id
    LEFT JOIN round_teams o ON o.game_id = rt.game_id AND o.round_no = rt.round_no AND o.team_id <> rt.team_id
    LEFT JOIN teams t ON t.team_id = o.team_id
    WHERE rt.team_id = ? AND g.map = ? AND rt.side = 'defender'
"""
# Distinct series over all of team ?1's defensive rounds on map ?2 (the defense_rounds scope, early contact included).
_DEFENSE_SERIES = """
    SELECT count(DISTINCT g.series_id) FROM round_teams rt JOIN games g USING (game_id) JOIN rounds r USING (game_id, round_no)
    WHERE rt.team_id = ? AND g.map = ? AND rt.side = 'defender'
"""
_PLAYERS = "SELECT p.game_id, p.player_id, p.name, p.agent FROM players p JOIN games g USING (game_id) WHERE p.team_id = ? AND g.map = ?"
_OPERATORS = """
    SELECT l.game_id, l.round_no, l.player_id FROM loadouts l
    JOIN players p USING (game_id, player_id) JOIN games g USING (game_id)
    WHERE l.has_operator AND p.team_id = ? AND g.map = ?
"""


def _finite(o):
    """NaN/inf become null: ingest stores missing doubles as NaN, which JSON cannot carry."""
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, dict):
        return {k: _finite(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_finite(v) for v in o]
    return o


def _key(r: RoundSnapshots) -> tuple[str, int]:
    return r.game_id, r.round_no


def _dots(pos: list[PlayerPos]) -> list[dict]:
    return [{"player_id": pid, "x": x, "y": y} for pid, x, y in pos]


def _lineup(r: RoundSnapshots, players: dict) -> list[str]:
    """Agents of the players in the round's opening snapshot, sorted."""
    return sorted(players[r.game_id, pid][1] or "unknown" for pid, _, _ in r.opening)


def _group(
    members: list[RoundSnapshots], medoid: RoundSnapshots, eligible: list[RoundSnapshots], meta: dict, players: dict,
    ops: set, lost: dict[tuple[str, int], LostRound], sites: list[dict],
) -> dict:
    """What a formation and a variant share: evidence over the eligible rounds, medoid snapshots, member rounds, how they lost."""
    member_keys = {_key(r) for r in members}
    members = sorted(members, key=lambda r: (meta[_key(r)][1] or "", *_key(r)))
    series_ids = [meta[_key(r)][0] for r in eligible]
    lo, hi = series_interval(series_ids, [_key(r) in member_keys for r in eligible])
    opponents = sorted({meta[_key(r)][2] for r in members})
    n_series = len({meta[_key(r)][0] for r in members})
    k = len(members)
    gid, rn = _key(medoid)

    def stand(pos: list[PlayerPos]) -> list[dict]:
        return [
            {"player_id": pid, "name": players[gid, pid][0], "agent": players[gid, pid][1],
             "has_operator": (gid, rn, pid) in ops, "x": x, "y": y}
            for pid, x, y in pos
        ]

    rows = []
    for r in members:
        sid, date, opponent, won, loadout = meta[_key(r)]
        rows.append({
            "game_id": r.game_id, "round_no": r.round_no, "series_id": sid, "date": date, "opponent": opponent,
            "won": won, "loadout_value": loadout, "economy": economy_bucket(r.round_no, loadout),
            "early_contact": r.early_contact, "opening": _dots(r.opening), "later": _dots(r.later),
        })
    op_rounds = {(g, n) for g, n, _ in ops}
    return {
        "rounds": k, "series": n_series, "opponents": opponents,
        "share": k / len(eligible), "interval": [lo, hi], "evidence": evidence_text(k, len(eligible), n_series, opponents),
        # an unknown winner (won is None) counts as not won
        "wins": sum(row["won"] is True for row in rows), "decided": sum(row["won"] is not None for row in rows),
        "medoid": {"game_id": gid, "round_no": rn},
        "opening": stand(medoid.opening), "later": stand(medoid.later),
        "op_share": sum(_key(r) in op_rounds for r in members) / k,
        "members": rows,
        # only rounds known lost: an unknown winner is not a loss
        "how_lost": how_lost([lost[_key(r)] for r in members if meta[_key(r)][3] is False], sites),
    }


def _reactions(members: list[RoundSnapshots], found: list[Reaction], meta: dict, players: dict, sites: list[dict]) -> list[dict]:
    """The findings whose (player, from area) stands in at least one member opening; name and agent from the latest game."""
    stood = {(pid, site_area(x, y, sites)) for r in members for pid, x, y in r.opening}
    latest: dict[str, tuple[str, str]] = {}
    for r in sorted(members, key=lambda r: (meta[_key(r)][1] or "", *_key(r))):
        for pid, _, _ in r.opening:
            latest[pid] = players[r.game_id, pid]
    def agents(f: Reaction) -> tuple[str, bool]:
        """The agent the player had in most of the finding's moved rounds, and whether some other agent also moved."""
        counts = Counter(players[g, f.player_id][1] for g, _ in f.round_keys)
        top = min(counts, key=lambda a: (-counts[a], a or ""))
        return top, counts[top] < len(f.round_keys)

    return [
        {"player_id": f.player_id, "name": latest[f.player_id][0], "agent": (mode := agents(f))[0], "agent_mostly": mode[1],
         "from": f.from_area, "to": f.to_area, "side": f.side, "moved": f.moved, "rounds": f.rounds, "series": f.series,
         "base_moved": f.base_moved, "base_rounds": f.base_rounds, "round_keys": [list(k) for k in f.round_keys]}
        for f in found
        if (f.player_id, f.from_area) in stood
    ]


def _setups(cur: duckdb.DuckDBPyConnection, team_id: str, map_name: str, frame) -> dict:
    if cur.execute("SELECT 1 FROM games WHERE map = ? LIMIT 1", [map_name]).fetchone() is None:
        raise HTTPException(404, "Unknown map")
    name = cur.execute("SELECT name FROM teams WHERE team_id = ?", [team_id]).fetchone()
    rounds = snapshots_for(cur, team_id, map_name)
    eligible = [r for r in rounds if not r.early_contact]
    meta = {(g, n): tuple(rest) for g, n, *rest in cur.execute(_ROUND_META, [team_id, team_id, map_name]).fetchall()}
    keys = {_key(r) for r in rounds}
    ops = {o for o in cur.execute(_OPERATORS, [team_id, map_name]).fetchall() if o[:2] in keys}  # defense rounds only
    body = {
        "team": name[0] if name else team_id, "map": map_name, "defense_rounds": len(rounds),
        "series": cur.execute(_DEFENSE_SERIES, [team_id, map_name]).fetchone()[0],
        "excluded_early_contact": len(rounds) - len(eligible), "eligible_rounds": len(eligible), "reason": None,
        "baseline": baseline([meta[_key(r)][3] for r in rounds], [meta[_key(r)][0] for r in rounds]),
        "op_rate": len({o[:2] for o in ops}) / len(rounds) if rounds else None,
        "comp": [], "formations": [], "other_formations": [],
    }
    if len(eligible) < MIN_SETUP_ROUNDS:
        return body | {"reason": "Not enough defensive rounds"}
    sites = frame(map_name).sites
    series = {_key(r): meta[_key(r)][0] for r in eligible}
    players = {(g, p): (nm, agent) for g, p, nm, agent in cur.execute(_PLAYERS, [team_id, map_name]).fetchall()}
    # the most common five-agent lineup; ties go to the lower sorted tuple
    lineups = Counter(tuple(lu) for r in eligible if len(lu := _lineup(r, players)) == 5)
    body["comp"] = list(min(lineups, key=lambda lu: (-lineups[lu], lu))) if lineups else []
    found, other = group_formations(eligible, sites, series)
    body["other_formations"] = [{"formation": label, "rounds": len(m)} for label, m in other]
    if not found:
        return body | {"reason": "No recurring setup yet"}
    lost_keys = [_key(r) for r in eligible if meta[_key(r)][3] is False]
    lost = {(f.game_id, f.round_no): f for f in lost_round_facts(cur, team_id, map_name, lost_keys)} if lost_keys else {}
    reactions = find_reactions(eligible, sites, series)
    formations = []
    for f in found:
        g = _group(f.members, f.medoid, eligible, meta, players, ops, lost, sites)
        formations.append({
            "formation": f.formation, **g, "thin": g["rounds"] < THIN_ROUNDS or g["series"] == 1, "one_series": g["series"] == 1,
            "contact_between_share": sum(r.contact_between for r in f.members) / len(f.members),
            "agents": _lineup(f.medoid, players),
            "reactions": _reactions(f.members, reactions, meta, players, sites),
            "variants": [
                {"setup_id": v.setup_id, **_group(v.members, v.medoid, eligible, meta, players, ops, lost, sites)}
                | {"stability": v.stability}
                for v in f.variants
            ],
        })
    return body | {"formations": formations}


def _round(cur: duckdb.DuckDBPyConnection, game_id: str, round_no: int) -> dict | None:
    row = cur.execute(
        "SELECT g.map, r.barrier_ts, r.end_ts, r.winner_team_id, r.first_contact_t FROM rounds r JOIN games g USING (game_id)"
        " WHERE r.game_id = ? AND r.round_no = ?",
        [game_id, round_no],
    ).fetchone()
    if row is None:
        return None
    map_name, barrier, end, winner, first_contact = row
    args = [game_id, round_no]
    samples: dict[str, list] = defaultdict(list)
    for pid, t, x, y in cur.execute("SELECT player_id, t, x, y FROM samples WHERE game_id = ? AND round_no = ? ORDER BY 1, 2", args).fetchall():
        samples[pid].append([t, x, y])
    life: dict[str, list] = defaultdict(list)
    for pid, t, alive in cur.execute("SELECT player_id, t, alive FROM life WHERE game_id = ? AND round_no = ? ORDER BY 1, 2, 3", args).fetchall():
        life[pid].append([t, alive])
    players = [
        {"player_id": pid, "name": nm, "team_id": tid, "side": side, "agent": agent, "samples": samples.get(pid, []), "life": life.get(pid, [])}
        for pid, nm, tid, side, agent in cur.execute(
            "SELECT p.player_id, p.name, p.team_id, rt.side, p.agent FROM players p"
            " LEFT JOIN round_teams rt ON rt.game_id = p.game_id AND rt.team_id = p.team_id AND rt.round_no = ?"
            " WHERE p.game_id = ? ORDER BY p.team_id, p.player_id",
            [round_no, game_id],
        ).fetchall()
    ]

    def event(t, kind, actor, target=None, x=None, y=None, ability=None, vx=None, vy=None) -> dict:
        return {"t": t, "kind": kind, "actor_id": actor, "target_id": target, "x": x, "y": y, "ability": ability, "vx": vx, "vy": vy}

    events = []
    for t, kind, actor, target in cur.execute("SELECT t, kind, actor_id, target_id FROM contacts WHERE game_id = ? AND round_no = ?", args).fetchall():
        # kills and damage are drawn where the victim stood
        xy = position_at(np.array(samples[target], dtype=float), t) if samples.get(target) else (None, None)
        events.append(event(t, kind, actor, target, *xy))
    for t, pid, x, y in cur.execute("SELECT t, player_id, x, y FROM plants WHERE game_id = ? AND round_no = ?", args).fetchall():
        events.append(event(t, "plant", pid, x=x, y=y))
    for t, pid, ability, x, y, vx, vy in cur.execute(
        "SELECT t, player_id, ability, x, y, vx, vy FROM casts WHERE game_id = ? AND round_no = ?", args
    ).fetchall():
        events.append(event(t, "cast", pid, x=x, y=y, ability=ability, vx=vx, vy=vy))
    events.sort(key=lambda e: e["t"])
    return {
        "game_id": game_id, "round_no": round_no, "map": map_name, "barrier_ts": barrier, "end_t": end - barrier,
        "winner_team_id": winner, "opening_t": opening_time(first_contact), "later_t": LATER_T,
        "players": players, "events": events,
    }


def create_app(db_path: Path, static_dir: Path | None = None, map_min_games: int = MAP_MIN_GAMES) -> FastAPI:
    con = duckdb.connect(str(db_path), read_only=True)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        con.close()

    # no Swagger/ReDoc pages: they load scripts from a CDN, and nothing here needs them
    app = FastAPI(title="Tells", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.map_min_games = map_min_games  # /api/maps reads it
    # DNS rebinding: a page on another name that resolves to 127.0.0.1 is refused before any route or static file
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]"])

    # Endpoints run in a thread pool and a DuckDB connection is not thread-safe: each call takes its own cursor.
    def rows(sql: str, params: list) -> list[tuple]:
        with con.cursor() as cur:
            return cur.execute(sql, params).fetchall()

    @lru_cache(maxsize=32)
    def frame(map_name: str) -> MapFrame:
        with con.cursor() as cur:
            try:
                return build_mapframe(cur, map_name)
            except MapFrameError:  # no games, or too few plants to place the sites
                raise HTTPException(404, "Unknown map or not enough data to draw it") from None

    @lru_cache(maxsize=256)
    def setups(team_id: str, map_name: str) -> dict:
        with con.cursor() as cur:
            return _finite(_setups(cur, team_id, map_name, frame))

    @app.get("/api/teams")
    def get_teams():
        return [
            {"team_id": tid, "name": nm, "games": n}
            for tid, nm, n in rows(
                "SELECT rt.team_id, coalesce(t.name, rt.team_id), count(DISTINCT rt.game_id) AS n"
                " FROM round_teams rt LEFT JOIN teams t USING (team_id) GROUP BY ALL ORDER BY n DESC, 2",
                [],
            )
        ]

    @app.get("/api/maps")
    def get_maps(team_id: Name):
        return [
            {"map": m, "games": g, "defense_rounds": d}
            for m, g, d in rows(
                "SELECT g.map, count(DISTINCT rt.game_id) AS n, count(*) FILTER (WHERE rt.side = 'defender')"
                " FROM round_teams rt JOIN games g USING (game_id) WHERE rt.team_id = ?"
                " AND g.map IN (SELECT map FROM games GROUP BY map HAVING count(*) >= ?)"  # games across the whole cache
                " GROUP BY g.map ORDER BY n DESC, 1",
                [team_id, app.state.map_min_games],
            )
        ]

    @app.get("/api/mapframe/{map_name}")
    def get_mapframe(map_name: Annotated[str, PathParam(max_length=64)]):
        return _finite(asdict(frame(map_name)))

    @app.get("/api/setups")
    def get_setups(team_id: Name, map: Name):
        return setups(team_id, map)

    @app.get("/api/rounds/{game_id}/{round_no}")
    def get_round(game_id: Annotated[str, PathParam(max_length=128)], round_no: Annotated[int, PathParam(ge=0, le=999)]):
        with con.cursor() as cur:
            body = _round(cur, game_id, round_no)
        if body is None:
            raise HTTPException(404, "Unknown round")
        return _finite(body)

    if static_dir is not None:
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="web")  # after the API routes so /api wins
    return app
