"""Where a team's players stand at the opening and later moments of each round it played on one side of one map."""

import math
from collections import defaultdict
from dataclasses import dataclass

import duckdb
import numpy as np

from tells.analysis.params import LATER_T, OPENING_MAX_T, OPENING_MIN_T

PlayerPos = tuple[str, float, float]


@dataclass
class RoundSnapshots:
    game_id: str
    round_no: int
    team_id: str
    opening_t: float
    later_t: float
    early_contact: bool
    contact_between: bool
    opening: list[PlayerPos]
    later: list[PlayerPos]
    # where the subject team's player stood, at the first contact after the opening (None: no such contact or no samples)
    contact_xy: tuple[float, float] | None = None
    # the team player at that contact (hit or hitting); reactions skip the round for them (circular condition)
    contact_player: str | None = None


def position_at(samples: np.ndarray, t: float) -> tuple[float, float]:
    """Linear interpolation of (t, x, y) rows sorted by t; clamps to the first/last sample outside the range."""
    return float(np.interp(t, samples[:, 0], samples[:, 1])), float(np.interp(t, samples[:, 0], samples[:, 2]))


def alive_at(life: list[tuple[float, bool]], t: float) -> bool:
    """Alive at round start; every (t_i, alive_i) at or before `t` sets the state."""
    alive = True
    for ti, a in life:
        if ti > t:
            break
        alive = a
    return alive


def opening_time(first_contact_t: float) -> float:
    return OPENING_MAX_T if math.isnan(first_contact_t) else min(OPENING_MAX_T, first_contact_t - 1.0)


def early_contact(first_contact_t: float) -> bool:
    return first_contact_t < OPENING_MIN_T + 1.0


def _stand(arrays: dict[str, np.ndarray], life: dict[str, list], t: float) -> list[PlayerPos]:
    """Positions of the players alive at `t`; players without samples are omitted."""
    return [(pid, *position_at(a, t)) for pid, a in sorted(arrays.items()) if alive_at(life[pid], t)]


# Rounds where ?1 played side ?3 on map ?2, with their length (bound parameters; the fragment itself is constant).
_SELECTED = """
    SELECT r.game_id, r.round_no, r.first_contact_t, r.end_ts - r.barrier_ts
    FROM round_teams rt
    JOIN games g USING (game_id)
    JOIN rounds r USING (game_id, round_no)
    WHERE rt.team_id = ? AND g.map = ? AND rt.side = ?
"""
_TEAM_PLAYERS = "JOIN players p ON p.game_id = x.game_id AND p.player_id = x.player_id AND p.team_id = ?"


def snapshots_for(con: duckdb.DuckDBPyConnection, team_id: str, map_name: str, side: str = "defender") -> list[RoundSnapshots]:
    """One RoundSnapshots per round `team_id` played as `side` on `map_name`, ordered by (game_id, round_no)."""
    args = [team_id, map_name, side]
    rounds = con.execute(f"{_SELECTED} ORDER BY 1, 2", args).fetchall()
    if not rounds:
        return []
    sel = f"WITH sel AS ({_SELECTED})"
    samples: dict[tuple, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for gid, rn, pid, t, x, y in con.execute(
        f"{sel} SELECT x.game_id, x.round_no, x.player_id, x.t, x.x, x.y FROM samples x "
        f"JOIN sel USING (game_id, round_no) {_TEAM_PLAYERS} ORDER BY 1, 2, 3, 4",
        [*args, team_id],
    ).fetchall():
        samples[gid, rn][pid].append((t, x, y))
    life: dict[tuple, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for gid, rn, pid, t, alive in con.execute(
        f"{sel} SELECT x.game_id, x.round_no, x.player_id, x.t, x.alive FROM life x "
        f"JOIN sel USING (game_id, round_no) {_TEAM_PLAYERS} ORDER BY 1, 2, 3, 4, 5",
        [*args, team_id],
    ).fetchall():
        life[gid, rn][pid].append((t, alive))
    contacts: dict[tuple, list[tuple[float, str, str]]] = defaultdict(list)
    for gid, rn, t, actor, target in con.execute(
        f"{sel} SELECT c.game_id, c.round_no, c.t, c.actor_id, c.target_id FROM contacts c "
        "JOIN sel USING (game_id, round_no) WHERE c.t <= ? ORDER BY 1, 2, 3, 4, 5",
        [*args, LATER_T],
    ).fetchall():
        contacts[gid, rn].append((t, actor, target))

    out = []
    for gid, rn, first_contact, end_t in rounds:
        key = (gid, rn)
        opening_t = opening_time(first_contact)
        arrays = {pid: np.array(rows, dtype=float) for pid, rows in samples[key].items()}
        first = next(((t, a, b) for t, a, b in contacts[key] if opening_t < t), None)
        contact_xy = contact_player = None
        if first:
            t, actor, target = first
            mine = target if target in arrays else actor  # contacts are between the two teams
            if mine in arrays:
                contact_xy, contact_player = position_at(arrays[mine], t), mine

        out.append(RoundSnapshots(
            gid, rn, team_id, opening_t, LATER_T, early_contact(first_contact),
            first is not None, _stand(arrays, life[key], opening_t),
            # a round over before LATER_T has no stand there, only clamped end-of-round positions (NaN end: keep)
            [] if end_t < LATER_T else _stand(arrays, life[key], LATER_T), contact_xy, contact_player,
        ))
    return out
