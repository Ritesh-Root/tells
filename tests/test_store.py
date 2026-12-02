import csv
import shutil
import subprocess
import sys

import duckdb
import pytest

from tells import config
from tells.cli import _safe, main
from tells.ingest import store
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
    (tmp_path / "t.duckdb.building").write_bytes(b"stale")
    with pytest.raises(IngestError, match=SERIES_ID):
        ingest(root, db, workers=1)
    assert db.read_bytes() == before


def test_stale_tmp_does_not_break_rebuild(tmp_path):
    root = write_dataset(tmp_path / "data")
    db = tmp_path / "t.duckdb"
    (tmp_path / "t.duckdb.building").write_bytes(b"stale garbage")
    assert ingest(root, db, workers=1)["games"] == 1
    assert not (tmp_path / "t.duckdb.building").exists()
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


def _add_second_series(root):
    """Copy the synthetic series as 900002 (same game id) so two jobs exist."""
    feed = f"val/events_{SERIES_ID}_grid.jsonl.zst"
    supp = f"val-ability-supplements/{SERIES_ID}.jsonl.zst"
    new_feed, new_supp = feed.replace(SERIES_ID, "900002"), supp.replace(SERIES_ID, "900002")
    shutil.copy(root / feed, root / new_feed)
    shutil.copy(root / supp, root / new_supp)
    for name, edit in (
        ("val/series.csv", lambda r: r | {"series_id": "900002", "file": new_feed, "ability_supplement": new_supp}),
        ("meta/games.csv", lambda r: r | {"series_id": "900002"}),
    ):
        with open(root / name, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        with open(root / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows([*rows, edit(rows[0])])
    return root / new_feed


def test_failed_series_in_process_pool_names_only_the_failing_series(tmp_path):
    root = write_dataset(tmp_path / "data")
    _add_second_series(root).write_bytes(b"not zstd")
    with pytest.raises(IngestError, match="900002") as exc:
        ingest(root, tmp_path / "t.duckdb", workers=2)
    assert SERIES_ID not in str(exc.value)
    assert not (tmp_path / "t.duckdb").exists()


def test_second_ingest_on_same_db_is_refused_while_first_holds_the_lock(tmp_path):
    root = write_dataset(tmp_path / "data")
    db = tmp_path / "t.duckdb"
    ingest(root, db, workers=1)
    before = db.read_bytes()
    # the held lock is a separate open of the lock file, as a second process would make
    with store._build_lock(db), pytest.raises(IngestError, match="another"):
        ingest(root, db, workers=1)
    assert db.read_bytes() == before
    assert ingest(root, db, workers=1)["games"] == 1  # lock released: runs again


def test_lock_file_that_is_a_symlink_is_not_truncated(tmp_path):
    root = write_dataset(tmp_path / "data")
    target = tmp_path / "precious.txt"
    target.write_text("keep me")
    (tmp_path / "t.duckdb.lock").symlink_to(target)
    ingest(root, tmp_path / "t.duckdb", workers=1)
    assert target.read_text() == "keep me"


def test_build_file_does_not_clash_with_duckdb_spill_directory(tmp_path):
    root = write_dataset(tmp_path / "data")
    db = tmp_path / "t.duckdb"
    (tmp_path / "t.duckdb.tmp").mkdir()  # DuckDB's default spill dir for t.duckdb
    (tmp_path / "t.duckdb.tmp" / "leftover").write_text("x")
    assert ingest(root, db, workers=1)["games"] == 1
    assert (tmp_path / "t.duckdb.tmp" / "leftover").exists()


def test_workers_are_clamped_to_cores_and_jobs(tmp_path, monkeypatch):
    root = write_dataset(tmp_path / "data")
    _add_second_series(root)
    seen = []

    class Recording(store.ProcessPoolExecutor):
        def __init__(self, max_workers=None, **kw):
            seen.append(max_workers)
            super().__init__(max_workers=max_workers, **kw)

    monkeypatch.setattr(store, "ProcessPoolExecutor", Recording)
    ingest(root, tmp_path / "t.duckdb", workers=10_000)
    assert seen == [2]  # two jobs, many more cores


@pytest.mark.parametrize("value", ["0", "-3", "x"])
def test_cli_rejects_non_positive_workers(value):
    with pytest.raises(SystemExit) as exc:
        main(["ingest", "--workers", value])
    assert exc.value.code == 2


def test_safe_strips_control_characters_but_keeps_newlines():
    assert _safe("a\x1b]52;c;ZGF0YQ==\x07b\x9bc\x7f\nd") == "a]52;c;ZGF0YQ==bc\nd"
    assert _safe("a\u202eb\u2028c\u2029d\u200be") == "abcde"  # bidi override, line/paragraph separators, zero width


def test_cli_error_with_escape_sequence_from_data_is_not_echoed_raw(tmp_path, monkeypatch, capsys):
    root = write_dataset(tmp_path / "data")
    csv_path = root / "val/series.csv"
    csv_path.write_text(csv_path.read_text().replace(f"val/events_{SERIES_ID}", "../\x1b]52;c;x\x07\u202e\u2028evil"))
    monkeypatch.setenv("STL_DATA_DIR", str(root))
    monkeypatch.setenv("TELLS_DB", str(tmp_path / "t.duckdb"))
    assert main(["ingest", "--workers", "1"]) == 1
    err = capsys.readouterr().err
    assert "outside" in err and not {"\x1b", "\x07", "\u202e", "\u2028"} & set(err)


def test_cli_tells_db_inside_repo_outside_cache_exits_2(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("STL_DATA_DIR", str(write_dataset(tmp_path / "data")))
    monkeypatch.setenv("TELLS_DB", str(config.REPO_ROOT / "out/cache.duckdb"))
    assert main(["ingest", "--workers", "1"]) == 2
    assert ".cache" in capsys.readouterr().err


def test_cli_and_store_import_without_fcntl():
    # Windows has no fcntl: `tells ingest` and `tells serve` must still import
    code = "import sys; sys.modules['fcntl'] = None; import tells.cli, tells.ingest.store; print('ok')"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert (out.returncode, out.stdout.strip()) == (0, "ok"), out.stderr


def test_cli_ingest_db_held_open_exits_2(tmp_path, monkeypatch, capsys):
    # Windows refuses to replace a file another process (e.g. `tells serve`) has open
    def held(src, dst):
        raise PermissionError(13, "The process cannot access the file because it is being used by another process")

    db = tmp_path / "t\x1b[31m.duckdb"
    monkeypatch.setenv("STL_DATA_DIR", str(write_dataset(tmp_path / "data")))
    monkeypatch.setenv("TELLS_DB", str(db))
    monkeypatch.setattr(store.os, "replace", held)
    assert main(["ingest", "--workers", "1"]) == 2
    err = capsys.readouterr().err
    assert "Close tells serve (or any program using" in err and "and run ingest again" in err and "\x1b" not in err
    assert not db.exists() and not db.with_name(db.name + ".building").exists()
