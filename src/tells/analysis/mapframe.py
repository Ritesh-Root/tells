"""Map frame derived from the data itself: walkable silhouette, bomb sites and spawns, in game units."""

import json
import string
from dataclasses import dataclass
from importlib.resources import files

import duckdb
import numpy as np
from scipy.cluster.vq import kmeans2

from tells.analysis.params import OCC_CELL, OCC_MIN_COUNT


class MapFrameError(Exception):
    """The map is unknown or has too little data (no spawn positions, too few plants) to draw it."""


def occupancy(xy: np.ndarray, bounds: tuple[float, float, float, float], cell: float = OCC_CELL) -> np.ndarray:
    """Count points per grid cell. `bounds` is (min_x, min_y, max_x, max_y); row 0 is min y. Points outside are dropped."""
    min_x, min_y, max_x, max_y = bounds
    xe = min_x + cell * np.arange(int(np.ceil((max_x - min_x) / cell)) + 1)
    ye = min_y + cell * np.arange(int(np.ceil((max_y - min_y) / cell)) + 1)
    xy = np.asarray(xy, dtype=float).reshape(-1, 2)
    return np.histogram2d(xy[:, 1], xy[:, 0], bins=[ye, xe])[0].astype(np.uint32)


def site_centroids(plants_xy: np.ndarray, k: int, seed: int = 0) -> np.ndarray:
    """k x 2 cluster centres of plant positions."""
    return kmeans2(np.asarray(plants_xy, dtype=float), k, minit="++", rng=seed)[0]


def label_sites(centroids: np.ndarray, attacker_spawn: np.ndarray, defender_spawn: np.ndarray, flip: bool = False) -> list[str]:
    """A, B, C... run from the attacker's right to left, facing the defender spawn (`flip` reverses).

    The game frame is left-handed (top view: +x up, +y right), so `left` below is the attacker's true left.
    """
    forward = np.asarray(defender_spawn, dtype=float) - np.asarray(attacker_spawn, dtype=float)
    forward /= np.linalg.norm(forward)
    left = np.array([forward[1], -forward[0]])
    rank = np.argsort(np.argsort(np.asarray(centroids, dtype=float) @ left))
    n = len(rank)
    return [string.ascii_uppercase[n - 1 - r if flip else r] for r in rank]


@dataclass
class MapFrame:
    map: str
    bounds: dict
    cell: float
    rows: int
    cols: int
    walkable: list[int]  # row-major 0/1, row 0 = min y
    sites: list[dict]  # [{"label", "x", "y"}]
    spawns: dict  # {"attacker": {"x", "y"}, "defender": {"x", "y"}}
    site_letters_verified: bool  # letters checked against public map knowledge (callouts.json "verified")


def _callouts(map_name: str) -> dict:
    return json.loads((files("tells") / "data" / "callouts.json").read_text("utf-8")).get(map_name, {})


def build_mapframe(con: duckdb.DuckDBPyConnection, map_name: str) -> MapFrame:
    """Frame for one map from the ingested DB. Raises MapFrameError if the map has no games or too little data."""
    b = con.execute("SELECT min(min_x), min(min_y), max(max_x), max(max_y) FROM games WHERE map = ?", [map_name]).fetchone()
    if b[0] is None:
        raise MapFrameError(f"{map_name}: no games")
    cfg = _callouts(map_name)

    pos = con.execute("SELECT s.x, s.y FROM samples s JOIN games g USING (game_id) WHERE g.map = ?", [map_name]).fetchnumpy()
    grid = occupancy(np.column_stack([pos["x"], pos["y"]]), b)

    spawns = {}
    for side in ("attacker", "defender"):
        x, y = con.execute(
            "SELECT avg(s.x), avg(s.y) FROM samples s JOIN games g USING (game_id)"
            " JOIN players p USING (game_id, player_id) JOIN round_teams rt USING (game_id, round_no, team_id)"
            " WHERE g.map = ? AND s.t = 0 AND rt.side = ?",
            [map_name, side],
        ).fetchone()
        if x is None:
            raise MapFrameError(f"{map_name}: no barrier-drop positions for {side}")
        spawns[side] = {"x": x, "y": y}

    # a plant whose planter had no position is stored as NaN and cannot place a site
    plants = con.execute(
        "SELECT p.x, p.y FROM plants p JOIN games g USING (game_id) WHERE g.map = ? AND isfinite(p.x) AND isfinite(p.y)", [map_name]
    ).fetchnumpy()
    k = cfg.get("sites", 2)
    if len(plants["x"]) < k:
        raise MapFrameError(f"{map_name}: {len(plants['x'])} plants, need at least {k} to find sites")
    centres = site_centroids(np.column_stack([plants["x"], plants["y"]]), k)
    att, dfn = (np.array([spawns[s]["x"], spawns[s]["y"]]) for s in ("attacker", "defender"))
    labels = label_sites(centres, att, dfn, cfg.get("flip", False))
    sites = sorted(({"label": lab, "x": float(c[0]), "y": float(c[1])} for lab, c in zip(labels, centres)), key=lambda s: s["label"])

    return MapFrame(
        map=map_name,
        bounds={"min": {"x": b[0], "y": b[1]}, "max": {"x": b[2], "y": b[3]}},
        cell=OCC_CELL,
        rows=grid.shape[0],
        cols=grid.shape[1],
        walkable=(grid >= OCC_MIN_COUNT).astype(int).ravel().tolist(),
        sites=sites,
        spawns=spawns,
        site_letters_verified=bool(cfg.get("verified", False)),
    )
