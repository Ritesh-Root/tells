"""Rebuild the DuckDB cache from the data repo: one worker process per series, one writer in the parent."""

import csv
import os
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import contextmanager
from pathlib import Path

import duckdb
import numpy as np

from tells.ingest.series import parse_series
from tells.ingest.supplement import read_casts

_TYPES = {"s": "VARCHAR", "d": "DOUBLE", "i": "BIGINT", "b": "BOOLEAN"}


def _schema(spec: str) -> dict[str, str]:
    """'game_id:s round_no:i t:d' -> column name to SQL type (s string, d double, i integer, b boolean)."""
    return {c: _TYPES[t] for c, t in (item.split(":") for item in spec.split())}


SCHEMA = {
    "games": _schema("series_id:s game_id:s map:s min_x:d min_y:d max_x:d max_y:d"),
    "loadouts": _schema("game_id:s round_no:i player_id:s has_operator:b"),
    "rounds": _schema("game_id:s round_no:i barrier_ts:d end_ts:d winner_team_id:s first_contact_t:d"),
    "round_teams": _schema("game_id:s round_no:i team_id:s side:s loadout_value:d score_before:i"),
    "players": _schema("game_id:s player_id:s team_id:s name:s agent:s"),
    "samples": _schema("game_id:s round_no:i player_id:s t:d x:d y:d"),
    "life": _schema("game_id:s round_no:i player_id:s t:d alive:b"),
    "contacts": _schema("game_id:s round_no:i t:d actor_id:s target_id:s kind:s"),
    "plants": _schema("game_id:s round_no:i player_id:s t:d x:d y:d"),
    "ability_events": _schema("grid_event_id:s game_id:s round_no:i player_id:s t:d"),
}
CASTS = _schema("grid_event_id:s game_id:s round_no:i player_id:s ability:s t:d x:d y:d z:d vx:d vy:d vz:d quality:s")
RAW_CASTS = _schema("grid_event_id:s game_id:s player_id:s ability:s x:d y:d z:d vx:d vy:d vz:d quality:s")
LOOKUPS = {"series": _schema("series_id:s event:s scheduled_start:s"), "teams": _schema("team_id:s name:s")}
TABLES = ("series", "teams", *SCHEMA, "casts")
_DTYPE = {"VARCHAR": object, "DOUBLE": np.float64, "BIGINT": np.int64, "BOOLEAN": np.bool_}


class SelectionError(Exception):
    """The requested team or series does not exist in the data."""


class IngestError(Exception):
    """One or more series could not be ingested."""


class DbInUseError(Exception):
    """The new DB was built but could not replace the old one, which another program holds open (Windows)."""


def _read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _arrays(columns: dict[str, list], schema: dict[str, str]) -> dict[str, np.ndarray]:
    return {c: np.array(columns[c], dtype=_DTYPE[t]) for c, t in schema.items()}


def _load_series(feed: Path, supplement: Path | None, valid: frozenset[str]) -> dict[str, dict[str, np.ndarray]]:
    """Worker: parse one series into NumPy column dicts (top-level so spawned workers can import it)."""
    tables = parse_series(feed, set(valid))
    out = {name: _arrays(getattr(tables, name), schema) for name, schema in SCHEMA.items()}
    out["casts_raw"] = _arrays(read_casts(supplement) if supplement else {c: [] for c in RAW_CASTS}, RAW_CASTS)
    return out


def _create(con: duckdb.DuckDBPyConnection) -> None:
    for name, schema in {**LOOKUPS, **SCHEMA, "casts_raw": RAW_CASTS, "casts": CASTS}.items():
        con.execute(f"CREATE TABLE {name} ({', '.join(f'{c} {t}' for c, t in schema.items())})")  # names are constants


def _insert(con: duckdb.DuckDBPyConnection, table: str, schema: dict[str, str], arr: dict) -> None:
    # numpy NaN arrives as NULL; coalesce puts NaN back (these doubles are never legitimately NULL)
    cols = ", ".join(f"coalesce({c}, 'NaN'::DOUBLE)" if t == "DOUBLE" else c for c, t in schema.items())
    con.execute(f"INSERT INTO {table} SELECT {cols} FROM arr")


def _select_series(root: Path, series_ids: list[str] | None, team: str | None) -> list[dict]:
    rows = _read_csv(root / "val/series.csv")
    known = {r["series_id"] for r in rows}
    for sid in series_ids or []:
        if sid not in known:
            raise SelectionError(f"Unknown series id: {sid}")
    wanted = set(series_ids) if series_ids else set(known)
    if team is not None:
        wanted &= _team_series(root, team)
    return [r for r in rows if r["series_id"] in wanted]


def _team_series(root: Path, team: str) -> set[str]:
    """Series a team played: val team ids whose `meta/teams.csv` name equals NAME (case-insensitive), matched
    against team1_id / team2_id of the val rows in `meta/games.csv`. (`val/series.csv` only has display names.)"""
    ids = {r["team_id"] for r in _read_csv(root / "meta/teams.csv") if r["title"] == "val" and r["name"].casefold() == team.casefold()}
    if not ids:
        raise SelectionError(f"Unknown team: {team}")
    return {g["series_id"] for g in _read_csv(root / "meta/games.csv") if g["title"] == "val" and {g["team1_id"], g["team2_id"]} & ids}


def _inside(root: Path, rel: str, series_id: str) -> Path:
    path = (root / rel).resolve()
    if not path.is_relative_to(root.resolve()):
        raise IngestError(f"series {series_id}: path outside the data directory: {rel}")
    return path


def _remove(path: Path) -> None:
    """Delete a DB file and its write-ahead log."""
    path.unlink(missing_ok=True)
    path.with_name(path.name + ".wal").unlink(missing_ok=True)


@contextmanager
def _build_lock(db: Path) -> Iterator[None]:
    """Hold an exclusive lock on `<db>.lock` for a whole build; a second ingest on the same DB is refused."""
    busy = IngestError("another tells ingest is running for this DB")
    with open(db.with_name(db.name + ".lock"), "a") as lock:
        if os.name == "nt":
            import msvcrt  # Windows only: fcntl does not exist there

            lock.seek(0)  # every process locks the same first byte
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                raise busy from None
            try:
                yield
            finally:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl  # POSIX only: a top-level import breaks Windows

            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise busy from None
            yield


def ingest(
    data: Path, db: Path, *, series_ids: list[str] | None = None, team: str | None = None, workers: int = os.cpu_count() or 1
) -> dict[str, int]:
    """Rebuild `db` from `data` (all val series, or those selected by id and/or team) and return row counts per table.

    Builds `<db>.building` (not `.tmp`: DuckDB spills to `<db>.tmp`) under a lock and renames it over `db` only after every series succeeded; failed series raise
    `IngestError` naming each one, leaving the old DB untouched.
    """
    series = _select_series(data, series_ids, team)
    valid: dict[str, set[str]] = {}
    for g in _read_csv(data / "meta/games.csv"):
        if g["title"] == "val" and g["session_valid"] == "True":
            valid.setdefault(g["series_id"], set()).add(g["game_id"])
    jobs = {}
    for s in series:
        if s["series_id"] in valid:
            supp = _inside(data, s["ability_supplement"], s["series_id"]) if s["ability_supplement"] else None
            jobs[s["series_id"]] = (_inside(data, s["file"], s["series_id"]), supp, frozenset(valid[s["series_id"]]))

    with _build_lock(db):
        tmp = db.with_name(db.name + ".building")
        _remove(tmp)
        con = duckdb.connect(str(tmp))
        try:
            _create(con)
            sids = [s["series_id"] for s in series]
            lookup = {
                "series": {"series_id": sids, "event": [s["event"] for s in series], "scheduled_start": [s["scheduled_start"] for s in series]},
                "teams": {"team_id": [], "name": []},
            }
            for t in _read_csv(data / "meta/teams.csv"):
                if t["title"] == "val":
                    lookup["teams"]["team_id"].append(t["team_id"])
                    lookup["teams"]["name"].append(t["name"])
            for name, schema in LOOKUPS.items():
                _insert(con, name, schema, _arrays(lookup[name], schema))

            failed = _run(con, jobs, workers)
            if failed:
                raise IngestError("ingest failed for series: " + "; ".join(f"{sid} ({msg})" for sid, msg in sorted(failed.items())))
            con.execute(
                "INSERT INTO casts SELECT c.grid_event_id, c.game_id, a.round_no, c.player_id, c.ability, a.t, "
                "c.x, c.y, c.z, c.vx, c.vy, c.vz, c.quality "
                "FROM casts_raw c JOIN ability_events a ON a.grid_event_id = c.grid_event_id AND a.game_id = c.game_id"
            )
            con.execute("DROP TABLE casts_raw")
            counts = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in TABLES}  # t from TABLES
        except BaseException:
            con.close()
            _remove(tmp)
            raise
        con.close()
        try:
            _remove(db.with_name(db.name + ".wal"))  # a leftover log must not replay onto the new file
            os.replace(tmp, db)
        except PermissionError:
            _remove(tmp)
            raise DbInUseError(f"Close tells serve (or any program using {db}) and run ingest again") from None
        return counts


def _run(con: duckdb.DuckDBPyConnection, jobs: dict[str, tuple], workers: int) -> dict[str, str]:
    """Parse every series (inline for one worker, else in processes); only this process writes to `con`."""
    failed: dict[str, str] = {}

    def store(result: dict[str, dict[str, np.ndarray]]) -> None:
        for name, schema in {**SCHEMA, "casts_raw": RAW_CASTS}.items():
            _insert(con, name, schema, result[name])

    if workers <= 1 or len(jobs) <= 1:
        for sid, args in jobs.items():
            try:
                store(_load_series(*args))
            except Exception as e:  # noqa: BLE001 - any failure is reported with its series id
                failed[sid] = f"{type(e).__name__}: {e}"
        return failed
    with ProcessPoolExecutor(max_workers=min(workers, os.cpu_count() or 1, len(jobs))) as pool:
        futures = {pool.submit(_load_series, *args): sid for sid, args in jobs.items()}
        for fut in as_completed(futures):
            sid = futures.pop(fut)  # drop the future so its result is freed once stored
            try:
                store(fut.result())
            except Exception as e:  # noqa: BLE001 - any failure is reported with its series id
                failed[sid] = f"{type(e).__name__}: {e}"
    return failed
