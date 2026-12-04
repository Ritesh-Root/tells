from tells.analysis.reactions import Reaction, find_reactions
from tells.analysis.snapshots import RoundSnapshots

SITES = [{"label": "A", "x": -5000, "y": 0}, {"label": "B", "x": 0, "y": 5000}]
MID = (-2500.0, 2500.0)  # 3500 from A, 3500 from B: site_area says Mid
AT_A = (-5000.0, 0.0)
A_SIDE = (-4000.0, 0.0)


def _rounds(groups):
    """groups: lists of (moved, contact_xy, extra) round specs; series cycle s0, s1, s2 within a group."""
    snaps, series, n = [], {}, 0
    for group in groups:
        for i, (moved, contact_xy, extra) in enumerate(group):
            n += 1
            snaps.append(RoundSnapshots(
                "g1", n, "t1", 8.0, 25.0, extra.get("early", False), extra.get("contact", contact_xy is not None),
                [("p1", *MID)], [] if extra.get("no_later") else [("p1", *(AT_A if moved else MID))], contact_xy,
                extra.get("contact_player"),
            ))
            series["g1", n] = f"s{extra.get('series', i % 3)}"
    return find_reactions(snaps, SITES, series)


def _group(n_moved, n_total, contact_xy=A_SIDE, **extra):
    return [(i < n_moved, contact_xy, extra) for i in range(n_total)]


def test_reaction_found_over_baseline():
    got = _rounds([_group(4, 5), _group(1, 6, None)])
    assert got == [Reaction("p1", "Mid", "A", "A", 4, 5, 3, 1, 6, [("g1", 1), ("g1", 2), ("g1", 3), ("g1", 4)])]


def test_reaction_below_floors_dropped():
    assert _rounds([_group(2, 5)]) == []
    assert _rounds([_group(3, 5, series=0)]) == []


def test_reaction_not_above_baseline_dropped():
    assert _rounds([_group(3, 5), _group(4, 5, None)]) == []


def test_reaction_needs_a_base_of_three_rounds():
    assert _rounds([_group(4, 5), _group(0, 2, None)]) == []
    assert _rounds([_group(4, 5)]) == []


def test_reaction_must_beat_base_by_fisher_test():
    # 3/5 vs 2/6 is above the base by point estimate but one-sided Fisher p is about 0.39
    assert _rounds([_group(3, 5), _group(2, 6, None)]) == []


def test_contact_players_own_rounds_excluded_for_them():
    # p1 is the contact player in 2 rounds: those count nowhere for p1, leaving 3 of 3 against a 0 of 6 base
    got = _rounds([_group(3, 3), _group(1, 2, contact_player="p1"), _group(0, 6, None)])
    assert [(r.moved, r.rounds, r.base_moved, r.base_rounds) for r in got] == [(3, 3, 0, 6)]


def test_contact_without_position_counts_nowhere():
    # contact happened but its place is unknown: in neither the A-side group nor the baseline
    unknown = [(False, None, {"contact": True}) for _ in range(4)]
    got = _rounds([_group(3, 3), unknown, _group(0, 6, None)])
    assert [(r.moved, r.rounds, r.base_moved, r.base_rounds) for r in got] == [(3, 3, 0, 6)]


def test_round_without_later_skipped():
    got = _rounds([_group(3, 3), _group(0, 3, no_later=True), _group(0, 3, early=True), _group(0, 6, None)])
    assert [(r.moved, r.rounds) for r in got] == [(3, 3)]


def test_contact_side_uses_nearest_site_not_mid():
    # 3000 from A, 6000 from B: site_area says Mid but the contact side is A
    got = _rounds([_group(3, 3, contact_xy=(-2000.0, 0.0)), _group(0, 6, None)])
    assert [(r.side, r.moved) for r in got] == [("A", 3)]
