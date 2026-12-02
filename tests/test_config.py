import os

import pytest

from tells import config
from tells.analysis import params
from tells.config import CacheDbError, DataDirError, cache_db, data_dir


def _make_layout(root):
    (root / "val").mkdir()
    (root / "meta").mkdir()
    (root / "val/series.csv").write_text("series_id\n")
    (root / "meta/games.csv").write_text("title\n")


def test_data_dir_from_env(tmp_path, monkeypatch):
    _make_layout(tmp_path)
    monkeypatch.setenv("STL_DATA_DIR", str(tmp_path))
    assert data_dir() == tmp_path


def test_data_dir_missing_layout_names_variable(tmp_path, monkeypatch):
    monkeypatch.setenv("STL_DATA_DIR", str(tmp_path))
    with pytest.raises(DataDirError, match=r"STL_DATA_DIR.*val/series\.csv"):
        data_dir()


def test_data_dir_reports_the_file_that_is_missing(tmp_path, monkeypatch):
    _make_layout(tmp_path)
    (tmp_path / "meta/games.csv").unlink()
    monkeypatch.setenv("STL_DATA_DIR", str(tmp_path))
    with pytest.raises(DataDirError, match=r"meta/games\.csv"):
        data_dir()


def test_data_dir_default_is_sibling_of_repo_not_cwd(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    _make_layout(tmp_path)  # a layout next to the repo root, not in the cwd
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.delenv("STL_DATA_DIR", raising=False)
    monkeypatch.setattr(config, "REPO_ROOT", repo)
    monkeypatch.chdir(elsewhere)
    with pytest.raises(DataDirError, match="stl-hackathon-2026-grid-starter"):
        data_dir()
    data = tmp_path / "stl-hackathon-2026-grid-starter"
    data.mkdir()
    _make_layout(data)
    assert data_dir() == data


def test_cache_db_env_override(tmp_path, monkeypatch):
    monkeypatch.setenv("TELLS_DB", str(tmp_path / "x.duckdb"))
    assert cache_db() == tmp_path / "x.duckdb"


def test_cache_db_creates_parent(tmp_path, monkeypatch):
    monkeypatch.setenv("TELLS_DB", str(tmp_path / "nested/dir/x.duckdb"))
    cache_db()
    assert (tmp_path / "nested/dir").is_dir()


def test_cache_db_default_is_repo_cache(monkeypatch):
    monkeypatch.delenv("TELLS_DB", raising=False)
    path = cache_db()
    assert path.name == "tells.duckdb"
    assert path.parent.name == ".cache"


def test_cache_db_inside_repo_must_be_under_dot_cache(monkeypatch, tmp_path):
    monkeypatch.setenv("TELLS_DB", str(config.REPO_ROOT / "out/cache.duckdb"))
    with pytest.raises(CacheDbError, match=r"\.cache"):
        cache_db()
    assert not (config.REPO_ROOT / "out").exists()
    monkeypatch.setenv("TELLS_DB", str(config.REPO_ROOT / ".cache/x.duckdb"))
    assert cache_db() == config.REPO_ROOT / ".cache/x.duckdb"
    monkeypatch.setenv("TELLS_DB", str(tmp_path / "outside.duckdb"))
    assert cache_db() == tmp_path / "outside.duckdb"


def test_cache_db_repo_check_follows_dotdot(monkeypatch):
    monkeypatch.setenv("TELLS_DB", str(config.REPO_ROOT / ".cache/../out/cache.duckdb"))
    with pytest.raises(CacheDbError):
        cache_db()


def test_cache_db_requires_duckdb_suffix(monkeypatch, tmp_path):
    monkeypatch.setenv("TELLS_DB", str(tmp_path / "cache.db"))
    with pytest.raises(CacheDbError, match=r"\.duckdb"):
        cache_db()
    monkeypatch.setenv("TELLS_DB", str(tmp_path / "X.DUCKDB"))
    assert cache_db() == tmp_path / "X.DUCKDB"


_SWAPPED_REPO = str(config.REPO_ROOT).swapcase()


@pytest.mark.skipif(not os.path.exists(_SWAPPED_REPO), reason="case-sensitive file system")
def test_cache_db_in_repo_with_other_casing_still_needs_duckdb_suffix(monkeypatch):
    monkeypatch.setenv("TELLS_DB", _SWAPPED_REPO + "/out/cache.db")
    with pytest.raises(CacheDbError, match=r"\.duckdb"):
        cache_db()


def test_analysis_params_values():
    assert params.OPENING_MAX_T == 8.0
    assert params.OPENING_MIN_T == 4.0
    assert params.LATER_T == 25.0
    assert params.SITE_RADIUS == 2000.0
    assert params.CLUSTER_THRESHOLD == 1000.0
    assert params.MIN_SETUP_ROUNDS == 3
    assert params.OCC_CELL == 200.0
    assert params.OCC_MIN_COUNT == 3
    assert params.BOOTSTRAP_N == 2000
    assert params.BOOTSTRAP_SEED == 7
