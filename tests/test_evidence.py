from tells.analysis.evidence import evidence_text, series_interval


def test_interval_deterministic_and_brackets_share():
    sids = ["s1"] * 10 + ["s2"] * 10 + ["s3"] * 10
    member = [True] * 6 + [False] * 4 + [True] * 2 + [False] * 8 + [True] * 5 + [False] * 5
    lo, hi = series_interval(sids, member)
    assert (lo, hi) == series_interval(sids, member) and lo <= 13 / 30 <= hi


def test_one_series_wording():
    assert evidence_text(4, 9, 1, ["Bravo"]) == "seen 4 times vs Bravo, one match"
    assert evidence_text(11, 38, 5, ["X", "Y", "X"]) == "11/38 rounds · 5 series · 2 opponents"


def test_one_opponent_is_singular():
    assert evidence_text(3, 3, 2, ["Bravo", "Bravo"]) == "3/3 rounds · 2 series · 1 opponent"
