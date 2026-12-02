import numpy as np

from tells.analysis import setups as setups_mod
from tells.analysis.setups import cluster_setups, formation, matched_distance
from tells.analysis.snapshots import RoundSnapshots

SITES = [{"label": "A", "x": -5000, "y": 0}, {"label": "B", "x": 0, "y": 5000}, {"label": "C", "x": 5000, "y": 0}]

L1 = [(-5000, 0), (-4500, 500), (0, 5000), (5000, 0), (0, 0)]  # 2 A · 1 B · 1 C · 1 Mid
L2 = [(-5000, 0), (0, 5000), (500, 4500), (5000, 0), (0, 0)]  # 1 A · 2 B · 1 C · 1 Mid
L3 = [(-5000, 0), (0, 5000), (5000, 0), (0, 0), (0, -1500)]  # 1 A · 1 B · 1 C · 2 Mid


def _round(rng, round_no, layout, early=False):
    pts = np.array(layout, dtype=float) + rng.normal(0, 100, (len(layout), 2))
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


def test_cluster_two_setups_and_other():
    rng = np.random.default_rng(0)
    layouts = [L1] * 4 + [L2] * 3
    rounds = [_round(rng, i + 1, lay) for i, lay in enumerate(layouts)]
    rounds += [_round(rng, 8, L1, early=True), _round(rng, 9, L3)]
    setups, other = cluster_setups(rounds, SITES)
    assert [len(s.members) for s in setups] == [4, 3]
    assert setups[0].formation == "2 A · 1 B · 1 C · 1 Mid"
    assert len(other) == 1  # L3; the early-contact round is excluded entirely
    assert all(not r.early_contact for s in setups for r in s.members)
    assert setups[0].setup_id == "2 A · 1 B · 1 C · 1 Mid#1"
    assert setups[1].formation == "1 A · 2 B · 1 C · 1 Mid"
    assert all(s.medoid in s.members for s in setups)


def test_same_formation_setups_ranked_by_size(monkeypatch):
    # SITE_RADIUS caps how far a layout can move and keep its label, so pin the threshold below the shift.
    monkeypatch.setattr(setups_mod, "CLUSTER_THRESHOLD", 600.0)
    rng = np.random.default_rng(0)
    shifted = [(x, y + 1200) for x, y in L1]  # same 2 A · 1 B · 1 C · 1 Mid label, 1200 units away
    rounds = [_round(rng, i + 1, lay) for i, lay in enumerate([shifted] * 3 + [L1] * 4)]
    setups, other = cluster_setups(rounds, SITES)
    assert [(s.setup_id, len(s.members)) for s in setups] == [
        ("2 A · 1 B · 1 C · 1 Mid#1", 4),
        ("2 A · 1 B · 1 C · 1 Mid#2", 3),
    ]
    assert other == []
