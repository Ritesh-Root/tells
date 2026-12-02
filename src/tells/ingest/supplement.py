"""Ability-cast supplement reader: one position and view per cast."""

import json
from compression import zstd
from pathlib import Path

CAST_COLUMNS = ("grid_event_id", "game_id", "player_id", "ability", "x", "y", "z", "vx", "vy", "vz", "quality")


def _position(row: dict) -> dict | None:
    """The frame that stands for the cast: the interpolated one, or the closer raw frame when the gap was too wide."""
    if row["quality"] == "gap_exceeded":
        frames = [f for f in (row["frame_before"], row["frame_after"]) if f]
        return min(frames, key=lambda f: abs(f["offset_ms"]), default=None)
    return row["interpolated"]  # ok, missing_after and missing_before; missing_both has none


def read_casts(supp_path: Path) -> dict[str, list]:
    out: dict[str, list] = {c: [] for c in CAST_COLUMNS}
    with zstd.open(supp_path, "rt", encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            frame = _position(row)
            if frame is None:
                continue
            p, v = frame["position"], frame["view"]
            values = (
                row["grid_event_id"], row["game_id"], row["player_id"], row["ability"],
                p["x"], p["y"], p["z"], v["x"], v["y"], v["z"], row["quality"],
            )
            for col, value in zip(out.values(), values, strict=True):
                col.append(value)
    return out
