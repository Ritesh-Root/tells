import numpy as np

from tells.analysis import setups as setups_mod
from tells.analysis.setups import (
    formation,
    group_formations,
    matched_distance,
    nearest_site,
    site_area,
    stability,
)
from tells.analysis.snapshots import RoundSnapshots

SITES = [{"label": "A", "x": -5000, "y": 0}, {"label": "B", "x": 0, "y": 5000}, {"label": "C", "x": 5000, "y": 0}]

L1 = [(-5000, 0), (-4500, 500), (0, 5000), (5000, 0), (0, 0)]  # 2 A · 1 B · 1 C · 1 Mid
L2 = [(-5000, 0), (0, 5000), (500, 4500), (5000, 0), (0, 0)]  # 1 A · 2 B · 1 C · 1 Mid
L3 = [(-5000, 0), (0, 5000), (5000, 0), (0, 0), (0, -1500)]  # 1 A · 1 B · 1 C · 2 Mid


def _round(rng, round_no, layout, early=False, sd=100.0):
    pts = np.array(layout, dtype=float) + rng.normal(0, sd, (len(layout), 2))
    opening = [(f"p{i}", float(x), float(y)) for i, (x, y) in enumerate(pts)]
    return RoundSnapshots("g1", round_no, "t1", 8.0, 25.0, early, False, opening, opening)


def test_formation_label():
    pts = [("1", -5000, 0), ("2", -4800, 100), ("3", 0, 5000), ("4", 5000, 0), ("5", 0, 0)]
    assert formation(pts, SITES) == "2 A · 1 B · 1 C · 1 Mid"


def test_matched_distance_permutation_invariant():
    a = np.array([[0, 0], [100, 0], [0, 100]])
    assert matched_distance(a, a[::-1]) == 0.0


def test_matched_distance_unequal_sizes_penalises_unmatched():
    a = np.array([[0, 0], [100, 0]])
    b = np.array([[0, 0]])
    assert matched_distance(a, b) == matched_distance(b, a) == 2000.0 / 2


F1, F2, F3 = "2 A · 1 B · 1 C · 1 Mid", "1 A · 2 B · 1 C · 1 Mid", "1 A · 1 B · 1 C · 2 Mid"


def _series(rounds, per_round=None):
    """One series per round by default; pass a list of series ids to override."""
    ids = per_round or [f"s{i}" for i in range(len(rounds))]
    return {(r.game_id, r.round_no): sid for r, sid in zip(rounds, ids, strict=True)}


def test_site_area_is_mid_beyond_radius():
    sites = [{"label": "A", "x": 0, "y": 0}]
    assert site_area(2001, 0, sites) == "Mid"
    assert site_area(1999, 0, sites) == "A"


def test_nearest_site_ignores_radius():
    sites = [{"label": "A", "x": 0, "y": 0}, {"label": "B", "x": 18500, "y": 0}]
    assert nearest_site(9000, 0, sites) == "A"  # 9000 from A, 9500 from B


def test_nearest_site_nan_is_none():
    assert nearest_site(float("nan"), 0, SITES) is None
    assert nearest_site(0, float("inf"), SITES) is None
    assert nearest_site(0, 0, []) is None


def test_group_formations_floor_and_other():
    rng = np.random.default_rng(0)
    rounds = [_round(rng, i + 1, lay) for i, lay in enumerate([L1] * 4 + [L2] * 3 + [L3] * 2)]
    formations, other = group_formations(rounds, SITES, _series(rounds))
    assert [(f.formation, len(f.members)) for f in formations] == [(F1, 4), (F2, 3)]
    assert [(label, len(m)) for label, m in other] == [(F3, 2)]
    assert all(f.medoid in f.members for f in formations)


def test_group_formations_ids_and_medoids():
    rng = np.random.default_rng(0)
    rounds = [_round(rng, i + 1, lay) for i, lay in enumerate([L1] * 4 + [L2] * 3)]
    formations, _ = group_formations(rounds, SITES, _series(rounds))
    assert [f.formation for f in formations] == [F1, F2]
    assert all(v.setup_id == f"{f.formation}#{rank}" for f in formations for rank, v in enumerate(f.variants, 1))
    assert all(v.medoid in v.members for f in formations for v in f.variants)


def test_same_formation_variants_ranked_by_size(monkeypatch):
    # SITE_RADIUS caps how far a layout can move and keep its label, so pin the threshold below the shift.
    monkeypatch.setattr(setups_mod, "CLUSTER_THRESHOLD", 600.0)
    rng = np.random.default_rng(0)
    shifted = [(x, y + 1200) for x, y in L1]  # same 2 A · 1 B · 1 C · 1 Mid label, 1200 units away
    rounds = [_round(rng, i + 1, lay) for i, lay in enumerate([shifted] * 6 + [L1] * 8)]
    (f,), other = group_formations(rounds, SITES, _series(rounds))
    assert [(v.setup_id, len(v.members)) for v in f.variants] == [(f"{F1}#1", 8), (f"{F1}#2", 6)]
    assert len(f.members) == 14 and other == []


def test_group_formations_skips_early_contact():
    rng = np.random.default_rng(0)
    rounds = [_round(rng, i + 1, L1) for i in range(3)] + [_round(rng, 4, L1, early=True), _round(rng, 5, L3, early=True)]
    formations, other = group_formations(rounds, SITES, _series(rounds))
    assert [len(f.members) for f in formations] == [3]
    assert other == []
    assert all(not r.early_contact for f in formations for r in f.members)


def test_formation_medoid_min_total_distance():
    rng = np.random.default_rng(0)
    # Collinear: shifts 0, 800, 400. The 400 round (round 3) is the centre, so it has the smallest row sum.
    rounds = [_round(rng, i + 1, [(x, y + dy) for x, y in L1], sd=0.0) for i, dy in enumerate([0, 800, 400])]
    (f,), _ = group_formations(rounds, SITES, _series(rounds))
    assert f.medoid.round_no == 3


def test_variants_need_two_series():
    rng = np.random.default_rng(0)
    rounds = [_round(rng, i + 1, L1) for i in range(3)]
    (f,), _ = group_formations(rounds, SITES, _series(rounds, ["s0"] * 3))
    assert len(f.members) == 3
    assert f.variants == []


def test_separated_variants_are_stable(monkeypatch):
    # SITE_RADIUS caps how far a layout can move and keep its label, so pin the threshold below the shift.
    monkeypatch.setattr(setups_mod, "CLUSTER_THRESHOLD", 600.0)
    rng = np.random.default_rng(0)
    shifted = [(x, y + 1200) for x, y in L1]
    rounds = [_round(rng, i + 1, lay) for i, lay in enumerate([L1] * 8 + [shifted] * 8)]
    (f,), _ = group_formations(rounds, SITES, _series(rounds))
    assert [(v.setup_id, len(v.members)) for v in f.variants] == [(f"{F1}#1", 8), (f"{F1}#2", 8)]
    assert all(v.stability is not None and v.stability >= 0.6 for v in f.variants)
    assert all(v.medoid in v.members for v in f.variants)


def test_stability_low_when_cluster_needs_every_series():
    # 4 series x 2 rounds. The fake clusterer only keeps the cluster together when all 4 series are drawn.
    def labels(dm):
        return np.ones(len(dm), dtype=int) if len(dm) == 8 else np.arange(1, len(dm) + 1)

    sid = [f"s{i // 2}" for i in range(8)]
    (score,) = stability(np.zeros((8, 8)), sid, [list(range(8))], labels=labels)
    assert score is not None and score < 0.6


def test_stability_ignores_resample_clusters_below_the_round_floor():
    # rounds 0-1 are series s0, round 2 is s1; everything always clusters together. Drawing only s0 leaves a
    # 2-round cluster, below MIN_SETUP_ROUNDS, so it is no match: that resample scores 0 instead of 1.
    sid = ["s0", "s0", "s1"]
    (score,) = stability(np.zeros((3, 3)), sid, [[0, 1, 2]], labels=lambda dm: np.ones(len(dm), dtype=int))
    assert score is not None and 0.5 < score < 0.8  # 1 of 3 usable resamples is a 0, the other 2 are 1


def test_stability_none_when_rarely_usable():
    # 2-round cluster in 2 of 20 series: both are drawn in ~40% of resamples, below the 50% floor.
    sid = [f"s{i}" for i in range(20)]
    (score,) = stability(np.zeros((20, 20)), sid, [[0, 1]], labels=lambda dm: np.arange(len(dm)))
    assert score is None
