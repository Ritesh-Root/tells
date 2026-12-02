import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check-no-data.sh"


def _git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def _repo_with_staged(tmp_path, rel):
    _git(tmp_path, "init", "-q")
    path = tmp_path / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x\n")
    _git(tmp_path, "add", "--", rel)
    return tmp_path


def _guard(repo, *args):
    return subprocess.run(
        ["bash", str(SCRIPT), *args],
        check=False,
        cwd=repo,
        capture_output=True,
        text=True,
    )


@pytest.mark.parametrize(
    "name",
    [
        "events_1_grid.jsonl.zst",
        "a.jsonl",
        "t.parquet",
        "x.sqlite",
        "x.duckdb",
        "x.duckdb.tmp",
        "x.duckdb.wal",
        "x.duckdb.tmp.wal",
        "x.duckdb.building",
        "x.duckdb.building.wal",
        "x.duckdb.lock",
        "out/x.duckdb.tmp",
        "x.sqlite-wal",
        "series.csv",
        "games.csv",
        "rosters.csv",
        "players.csv",
        "teams.csv",
        "tournaments.csv",
        "characters.csv",
        "sub/dir/series.csv",
    ],
)
def test_guard_blocks_data_files(tmp_path, name):
    repo = _repo_with_staged(tmp_path, name)
    result = _guard(repo)
    assert result.returncode == 1
    assert name in result.stdout


def test_guard_allows_code(tmp_path):
    repo = _repo_with_staged(tmp_path, "src/x.py")
    assert _guard(repo).returncode == 0


def test_guard_allows_unrelated_csv(tmp_path):
    repo = _repo_with_staged(tmp_path, "docs/table.csv")
    assert _guard(repo).returncode == 0


def test_guard_blocks_data_repo_dir(tmp_path):
    rel = "stl-hackathon-2026-grid-starter/README.md"
    repo = _repo_with_staged(tmp_path, rel)
    result = _guard(repo)
    assert result.returncode == 1
    assert rel in result.stdout


def test_guard_handles_paths_with_spaces(tmp_path):
    repo = _repo_with_staged(tmp_path, "my dir/events 1.jsonl")
    result = _guard(repo)
    assert result.returncode == 1
    assert "my dir/events 1.jsonl" in result.stdout


def test_guard_ignores_unstaged_files_by_default(tmp_path):
    _git(tmp_path, "init", "-q")
    (tmp_path / "a.jsonl").write_text("x\n")
    assert _guard(tmp_path).returncode == 0


def test_guard_all_checks_tracked_files(tmp_path):
    repo = _repo_with_staged(tmp_path, "a.jsonl")
    result = _guard(repo, "--all")
    assert result.returncode == 1
    assert "a.jsonl" in result.stdout


def test_guard_all_passes_clean_tree(tmp_path):
    repo = _repo_with_staged(tmp_path, "src/x.py")
    assert _guard(repo, "--all").returncode == 0


def test_guard_fails_closed_outside_a_git_repo(tmp_path):
    assert _guard(tmp_path).returncode != 0


def test_guard_blocks_uppercase_extension(tmp_path):
    repo = _repo_with_staged(tmp_path, "EVENTS.JSONL.ZST")
    assert _guard(repo).returncode == 1
