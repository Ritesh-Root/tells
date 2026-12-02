import subprocess

import duckdb
import pytest

from tells.cli import main
from tells.ingest.store import (
    SCHEMA,
    IngestError,
    SelectionError,
    _arrays,
    _insert,
    ingest,
)
from tests.fixtures.synth import SERIES_ID, write_dataset


def test_ingest_counts(tmp_path):
    root = write_dataset(tmp_path / "data")
    db = tmp_path / "t.duckdb"
    counts = ingest(root, db, workers=1)
    assert counts["games"] == 1 and counts["rounds"] == 3 and counts["plants"] == 1 and counts["casts"] == 1
    con = duckdb.connect(str(db), read_only=True)
    assert con.execute("select round_no, t from casts").fetchall() == [(1, pytest.approx(3.0))]
    assert con.execute("select team_id, name from teams order by 1").fetchall() == [("100", "Alpha"), ("200", "Bravo")]
    assert con.execute("select series_id, event from series").fetchall() == [(SERIES_ID, "Synthetic Cup")]
    assert con.execute("select winner_team_id from rounds order by round_no").fetchall() == [("200",), ("100",), ("100",)]


def test_ingest_with_worker_processes(tmp_path):
    root = write_dataset(tmp_path / "data")
    counts = ingest(root, tmp_path / "t.duckdb", workers=2)
    assert counts["rounds"] == 3 and counts["casts"] == 1


def test_missing_winner_is_null_and_no_contact_is_nan_not_null():
    con = duckdb.connect()
    con.execute("create table rounds (game_id varchar, round_no bigint, barrier_ts double, end_ts double, winner_team_id varchar, first_contact_t double)")
    cols = {"game_id": ["g"], "round_no": [1], "barrier_ts": [0.0], "end_ts": [9.0], "winner_team_id": [None], "first_contact_t": [float("nan")]}
    _insert(con, "rounds", SCHEMA["rounds"], _arrays(cols, SCHEMA["rounds"]))
    assert con.execute("select winner_team_id is null, first_contact_t is null, isnan(first_contact_t) from rounds").fetchone() == (True, False, True)


def test_failed_series_fails_run_with_id_and_keeps_old_db(tmp_path):
    root = write_dataset(tmp_path / "data")
    db = tmp_path / "t.duckdb"
    ingest(root, db, workers=1)
    before = db.read_bytes()
    (root / f"val/events_{SERIES_ID}_grid.jsonl.zst").write_bytes(b"not zstd")
    (tmp_path / "t.duckdb.tmp").write_bytes(b"stale")
    with pytest.raises(IngestError, match=SERIES_ID):
        ingest(root, db, workers=1)
    assert db.read_bytes() == before


def test_stale_tmp_does_not_break_rebuild(tmp_path):
    root = write_dataset(tmp_path / "data")
    db = tmp_path / "t.duckdb"
    (tmp_path / "t.duckdb.tmp").write_bytes(b"stale garbage")
    assert ingest(root, db, workers=1)["games"] == 1
    assert not (tmp_path / "t.duckdb.tmp").exists()
    assert ingest(root, db, workers=1)["games"] == 1  # rebuild replaces, never appends
    assert duckdb.connect(str(db), read_only=True).execute("select count(*) from games").fetchone() == (1,)


def test_team_and_series_selection(tmp_path):
    root = write_dataset(tmp_path / "data")
    db = tmp_path / "t.duckdb"
    assert ingest(root, db, workers=1, team="alpha")["games"] == 1
    assert ingest(root, db, workers=1, series_ids=[SERIES_ID], team="Bravo")["games"] == 1
    with pytest.raises(SelectionError, match="Nope"):
        ingest(root, db, workers=1, team="Nope")
    with pytest.raises(SelectionError, match="123"):
        ingest(root, db, workers=1, series_ids=["123"])


def test_series_path_outside_data_dir_rejected(tmp_path):
    root = write_dataset(tmp_path / "data")
    csv = root / "val/series.csv"
    csv.write_text(csv.read_text().replace(f"val/events_{SERIES_ID}", f"../events_{SERIES_ID}"))
    with pytest.raises(IngestError, match="outside"):
        ingest(root, tmp_path / "t.duckdb", workers=1)


def test_cli_ingest_prints_counts_and_unknown_team_exits_2(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("STL_DATA_DIR", str(write_dataset(tmp_path / "data")))
    monkeypatch.setenv("TELLS_DB", str(tmp_path / "t.duckdb"))
    assert main(["ingest", "--workers", "1"]) == 0
    out = capsys.readouterr().out
    assert "rounds" in out and "seconds" in out
    assert main(["ingest", "--workers", "1", "--team", "Nope"]) == 2
    assert "Nope" in capsys.readouterr().err


def test_cli_failed_series_exits_1_naming_series(tmp_path, monkeypatch, capsys):
    root = write_dataset(tmp_path / "data")
    (root / f"val/events_{SERIES_ID}_grid.jsonl.zst").write_bytes(b"not zstd")
    monkeypatch.setenv("STL_DATA_DIR", str(root))
    monkeypatch.setenv("TELLS_DB", str(tmp_path / "t.duckdb"))
    assert main(["ingest", "--workers", "1"]) == 1
    assert SERIES_ID in capsys.readouterr().err


def test_ingest_missing_data_dir_exit_code(tmp_path, monkeypatch):
    monkeypatch.setenv("STL_DATA_DIR", str(tmp_path))
    assert subprocess.run(["uv", "run", "tells", "ingest"], check=False, capture_output=True).returncode == 2
