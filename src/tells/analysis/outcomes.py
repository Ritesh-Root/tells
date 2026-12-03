"""Win baseline, economy words and how a formation lost (design spec 4.3, 4.4, 4.7)."""

import math
from collections import defaultdict
from dataclasses import dataclass
from statistics import median

import duckdb

from tells.analysis.evidence import series_interval
from tells.analysis.params import ECO_MAX, HALF_MAX, PISTOL_ROUNDS
from tells.analysis.setups import nearest_site
from tells.analysis.snapshots import alive_at


def economy_bucket(round_no: int, loadout_value: float | None) -> str | None:
    if loadout_value is None or not math.isfinite(loadout_value):
        return None
    if round_no in PISTOL_ROUNDS:
        return "pistol"
    return "eco" if loadout_value < ECO_MAX else "half" if loadout_value < HALF_MAX else "full"


def baseline(won: list[bool | None], series_ids: list[str]) -> dict:
    """Win count and rate over decided rounds, with a whole-series interval; undecided rounds are left out."""
    decided = [(w, s) for w, s in zip(won, series_ids, strict=True) if w is not None]
    k = sum(w for w, _ in decided)
    return {
        "won": k,
        "decided": len(decided),
        "rate": k / len(decided) if decided else None,
        "interval": list(series_interval([s for _, s in decided], [w for w, _ in decided])) if decided else None,
        "series": len(set(series_ids)),
    }


@dataclass
class LostRound:
    game_id: str
    round_no: int
    plant: tuple[float, float, float] | None  # (t, x, y); x and y may be NaN
    attackers_alive: int | None
    defenders_alive: int | None


def lost_round_facts(con: duckdb.DuckDBPyConnection, team_id: str, map_name: str, keys: list[tuple[str, int]]) -> list[LostRound]:
    """First plant per round, and players alive on each side at that moment, for the rounds in `keys`."""
    wanted = set(keys)
    games = sorted({g for g, _ in keys})
    plants: dict[tuple[str, int], tuple[float, float, float]] = {}
    for gid, rn, t, x, y in con.execute(
        "SELECT p.game_id, p.round_no, p.t, p.x, p.y FROM plants p JOIN games g USING (game_id) "
        "WHERE g.map = ? AND list_contains(?, p.game_id) ORDER BY 1, 2, 3, p.player_id",
        [map_name, games],
    ).fetchall():
        if (gid, rn) in wanted:
            plants.setdefault((gid, rn), (t, x, y))
    # players per (game, round) with the side their team played
    side: dict[tuple[str, int], dict[str, list[str]]] = defaultdict(lambda: {"attacker": [], "defender": []})
    for gid, rn, pid, sd in con.execute(
        "SELECT p.game_id, rt.round_no, p.player_id, rt.side FROM players p "
        "JOIN round_teams rt ON rt.game_id = p.game_id AND rt.team_id = p.team_id "
        "JOIN games g ON g.game_id = p.game_id WHERE g.map = ? AND list_contains(?, p.game_id) ORDER BY 1, 2, 3",
        [map_name, games],
    ).fetchall():
        if (gid, rn) in wanted:
            side[gid, rn][sd].append(pid)
    life: dict[tuple[str, int, str], list[tuple[float, bool]]] = defaultdict(list)
    for gid, rn, pid, t, alive in con.execute(
        "SELECT game_id, round_no, player_id, t, alive FROM life WHERE list_contains(?, game_id) ORDER BY 1, 2, 3, 4, 5", [games]
    ).fetchall():
        if (gid, rn) in plants:
            life[gid, rn, pid].append((t, alive))
    out = []
    for gid, rn in sorted(wanted):
        plant = plants.get((gid, rn))
        counts = [None, None]
        if plant is not None and (gid, rn) in side:
            counts = [sum(alive_at(life[gid, rn, p], plant[0]) for p in side[gid, rn][sd]) for sd in ("attacker", "defender")]
        out.append(LostRound(gid, rn, plant, *counts))
    return out


def how_lost(rounds: list[LostRound], sites: list[dict]) -> dict:
    by_site: dict[str | None, list[LostRound]] = defaultdict(list)
    no_plant = [[r.game_id, r.round_no] for r in rounds if r.plant is None]
    for r in rounds:
        if r.plant is not None:
            by_site[nearest_site(r.plant[1], r.plant[2], sites)].append(r)
    plants = [
        {
            "site": s,
            "count": len(rs),
            "median_t": float(median(r.plant[0] for r in rs)),
            "alive": ["?" if r.attackers_alive is None or r.defenders_alive is None else f"{r.attackers_alive}v{r.defenders_alive}" for r in rs],
            "rounds": [[r.game_id, r.round_no] for r in rs],
        }
        for s, rs in by_site.items()
    ]
    plants.sort(key=lambda p: (-p["count"], p["site"] is None, p["site"] or ""))
    return {"lost": len(rounds), "plants": plants, "no_plant": {"count": len(no_plant), "rounds": no_plant}}
