import duckdb
import numpy as np
import pytest

from tells.analysis.mapframe import (
    build_mapframe,
    label_sites,
    occupancy,
    site_centroids,
)
from tells.ingest.store import ingest
from tests.fixtures.synth import PLAYERS, write_dataset


def test_label_sites_left_to_right():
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
    with pytest.raises(KeyError):
        build_mapframe(con, "nowhere")


def test_build_mapframe_needs_enough_plants(tmp_path):
    db = tmp_path / "t.duckdb"
    ingest(write_dataset(tmp_path / "data"), db, workers=1)
    with pytest.raises(ValueError, match="1 plants, need at least 3"):
        build_mapframe(duckdb.connect(str(db), read_only=True), "haven")
