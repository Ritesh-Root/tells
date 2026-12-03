import json
from importlib.resources import files

import duckdb
import numpy as np
import pytest

from tells.analysis import mapframe
from tells.analysis.mapframe import (
    MapFrameError,
    build_mapframe,
    label_sites,
    occupancy,
    site_centroids,
)
from tells.ingest.store import ingest
from tests.fixtures.synth import PLAYERS, write_dataset


def test_label_sites_attacker_right_to_left():
    c = np.array([[5000, 5000], [-5000, 5000], [0, 5000]])
    assert label_sites(c, np.array([0, 0]), np.array([0, 10000])) == ["C", "A", "B"]


def test_label_sites_flip():
    c = np.array([[-5000, 5000], [5000, 5000]])
    assert label_sites(c, np.array([0, 0]), np.array([0, 10000]), flip=True) == ["B", "A"]


def test_site_centroids_three_clusters():
    rng = np.random.default_rng(0)
    pts = np.vstack([rng.normal(m, 100, (30, 2)) for m in ([-5000, 0], [0, 5000], [5000, 0])])
    got = sorted(map(tuple, np.round(site_centroids(pts, 3), -2)))
    assert got == [(-5000.0, 0.0), (0.0, 5000.0), (5000.0, 0.0)]


def test_occupancy_counts():
    g = occupancy(np.array([[0, 0], [10, 10], [500, 0]]), (-1000, -1000, 1000, 1000), cell=200)
    assert g.sum() == 3 and g.max() == 2


def test_build_mapframe_from_synthetic_db(tmp_path):
    db = tmp_path / "t.duckdb"
    ingest(write_dataset(tmp_path / "data"), db, workers=1)
    con = duckdb.connect(str(db))
    # the synthetic game has one plant; haven needs three sites, so add plants in three clusters
    rows = [("g1", 1, "202", 30.0, mx + dx, my) for mx, my in ((-4000, 0), (0, 4000), (4000, 0)) for dx in (-50, 0, 50)]
    con.executemany("INSERT INTO plants VALUES (?, ?, ?, ?, ?, ?)", rows)
    f = build_mapframe(con, "haven")
    assert f.map == "haven" and f.cell == 200.0 and f.rows == f.cols == 60
    assert f.bounds == {"min": {"x": -6000.0, "y": -6000.0}, "max": {"x": 6000.0, "y": 6000.0}}
    assert len(f.walkable) == 3600 and set(f.walkable) == {0, 1}
    assert [s["label"] for s in f.sites] == ["A", "B", "C"] and len(f.sites) == 3
    # t=0 positions are static in the fixture: team 200 attacks rounds 1 and 3, team 100 round 2
    mean = lambda ids, i: np.mean([PLAYERS[p][3][i] for p in ids])
    team = {t: [p for p, v in PLAYERS.items() if v[0] == t] for t in ("100", "200")}
    att = [mean(team["200"], 0) * 2 + mean(team["100"], 0), mean(team["200"], 1) * 2 + mean(team["100"], 1)]
    assert f.spawns["attacker"]["x"] == pytest.approx(att[0] / 3)
    assert f.spawns["attacker"]["y"] == pytest.approx(att[1] / 3)
    own = [mean(team["100"], 0) * 2 + mean(team["200"], 0), mean(team["100"], 1) * 2 + mean(team["200"], 1)]
    assert (f.spawns["defender"]["x"], f.spawns["defender"]["y"]) == pytest.approx((own[0] / 3, own[1] / 3))
    with pytest.raises(MapFrameError, match="no games"):
        build_mapframe(con, "nowhere")


def test_build_mapframe_needs_enough_plants(tmp_path):
    db = tmp_path / "t.duckdb"
    ingest(write_dataset(tmp_path / "data"), db, workers=1)
    with pytest.raises(MapFrameError, match="1 plants, need at least 3"):
        build_mapframe(duckdb.connect(str(db), read_only=True), "haven")


def test_plant_without_position_is_ignored(tmp_path):
    # ingest stores NaN when the planter had no position; one such plant must not break the whole map
    db = tmp_path / "t.duckdb"
    ingest(write_dataset(tmp_path / "data"), db, workers=1)
    con = duckdb.connect(str(db))
    rows = [("g1", 1, "202", 30.0, mx + dx, my) for mx, my in ((-4000, 0), (0, 4000), (4000, 0)) for dx in (-50, 0, 50)]
    con.executemany("INSERT INTO plants VALUES (?, ?, ?, ?, ?, ?)", [*rows, ("g1", 2, "202", 30.0, float("nan"), float("nan"))])
    f = build_mapframe(con, "haven")
    assert [s["label"] for s in f.sites] == ["A", "B", "C"] and all(np.isfinite([s["x"], s["y"]]).all() for s in f.sites)


def test_walkable_row_zero_is_min_y():
    g = occupancy(np.array([[150, -950]] * 3), (-1000, -1000, 1000, 1000), cell=200)  # low y, right of centre
    walkable = (g >= 3).astype(int).ravel().tolist()  # the frame's row-major layout
    assert walkable.index(1) == 0 * g.shape[1] + 5


def _haven_db(tmp_path):
    db = tmp_path / "t.duckdb"
    ingest(write_dataset(tmp_path / "data"), db, workers=1)
    con = duckdb.connect(str(db))
    rows = [("g1", 1, "202", 30.0, mx + dx, my) for mx, my in ((-4000, 0), (0, 4000), (4000, 0)) for dx in (-50, 0, 50)]
    con.executemany("INSERT INTO plants VALUES (?, ?, ?, ?, ?, ?)", rows)
    return con


def test_mapframe_carries_verified_flag(tmp_path, monkeypatch):
    con = _haven_db(tmp_path)
    monkeypatch.setattr(mapframe, "_callouts", lambda m: {"sites": 3, "flip": False, "verified": True})
    assert build_mapframe(con, "haven").site_letters_verified is True
    monkeypatch.setattr(mapframe, "_callouts", lambda m: {"sites": 3})  # no "verified" key: unverified
    assert build_mapframe(con, "haven").site_letters_verified is False


def test_callouts_cover_listed_maps():
    cfg = json.loads((files("tells") / "data" / "callouts.json").read_text("utf-8"))
    listed = {"split", "ascent", "pearl", "sunset", "bind", "icebox", "fracture", "corrode", "breeze", "abyss", "haven", "lotus"}
    assert set(cfg) == listed
    for name, entry in cfg.items():
        assert set(entry) == {"sites", "flip", "verified"}, name
        assert entry["sites"] == (3 if name in ("haven", "lotus") else 2), name
        assert isinstance(entry["flip"], bool) and isinstance(entry["verified"], bool), name
