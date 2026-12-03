"""Group a team's rounds into recurring whole-team setups by where its players stand at the opening moment."""

import math
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist, squareform

from tells.analysis.params import (
    CLUSTER_THRESHOLD,
    FORMATION_MIN_ROUNDS,
    MIN_SETUP_ROUNDS,
    SITE_RADIUS,
    STABILITY_MIN_JACCARD,
    STABILITY_MIN_USABLE,
    STABILITY_N,
    STABILITY_SEED,
    VARIANT_MIN_SERIES,
)
from tells.analysis.snapshots import PlayerPos, RoundSnapshots


@dataclass
class Setup:
    setup_id: str
    formation: str
    members: list[RoundSnapshots]
    medoid: RoundSnapshots
    stability: float | None = None


@dataclass
class Formation:
    formation: str
    members: list[RoundSnapshots]
    medoid: RoundSnapshots
    variants: list[Setup]


def _nearest(x: float, y: float, sites: list[dict]) -> tuple[float, str]:
    return min(((float(np.hypot(x - s["x"], y - s["y"])), s["label"]) for s in sites), default=(np.inf, "Mid"))


def site_area(x: float, y: float, sites: list[dict]) -> str:
    """Nearest site label within SITE_RADIUS, else "Mid"."""
    dist, label = _nearest(x, y, sites)
    return label if dist <= SITE_RADIUS else "Mid"


def nearest_site(x: float, y: float, sites: list[dict]) -> str | None:
    """Nearest site label with no radius limit; None for a non-finite point or no sites."""
    if not (math.isfinite(x) and math.isfinite(y) and sites):
        return None
    return _nearest(x, y, sites)[1]


def formation(opening: list[PlayerPos], sites: list[dict]) -> str:
    """Players per nearest site within SITE_RADIUS (else Mid), e.g. "2 A · 1 B · 1 C · 1 Mid"."""
    counts: Counter[str] = Counter()
    for _, x, y in opening:
        counts[site_area(x, y, sites)] += 1
    order = sorted(k for k in counts if k != "Mid") + (["Mid"] if counts["Mid"] else [])
    return " · ".join(f"{counts[k]} {k}" for k in order)


def matched_distance(a: np.ndarray, b: np.ndarray) -> float:
    """Mean distance of the optimal one-to-one matching; each unmatched player costs SITE_RADIUS."""
    n = max(len(a), len(b))
    if n == 0:
        return 0.0
    total = SITE_RADIUS * abs(len(a) - len(b))
    if len(a) and len(b):
        cost = cdist(a, b)
        rows, cols = linear_sum_assignment(cost)
        total += cost[rows, cols].sum()
    return float(total / n)


def _xy(r: RoundSnapshots) -> np.ndarray:
    return np.array([(x, y) for _, x, y in r.opening], dtype=float).reshape(-1, 2)


def _key(r: RoundSnapshots) -> tuple[str, int]:
    return r.game_id, r.round_no


def cluster_setups(rounds: list[RoundSnapshots], sites: list[dict]) -> tuple[list[Setup], list[RoundSnapshots]]:
    """Setups (size desc) and the leftover "other" rounds; early-contact rounds are in neither."""
    groups: dict[str, list[RoundSnapshots]] = defaultdict(list)
    for r in sorted(rounds, key=_key):
        if not r.early_contact:
            groups[formation(r.opening, sites)].append(r)

    setups: list[Setup] = []
    other: list[RoundSnapshots] = []
    for form, group in groups.items():
        if len(group) < 2:
            other += group
            continue
        pts = [_xy(r) for r in group]
        d = np.zeros((len(group), len(group)))
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                d[i, j] = d[j, i] = matched_distance(pts[i], pts[j])
        labels = fcluster(linkage(squareform(d), method="average"), CLUSTER_THRESHOLD, "distance")
        found = []
        for lab in np.unique(labels):
            idx = np.flatnonzero(labels == lab)
            members = [group[i] for i in idx]
            if len(idx) < MIN_SETUP_ROUNDS:
                other += members
                continue
            medoid = min(idx, key=lambda i: (d[i, idx].sum(), _key(group[i])))
            found.append((members, group[medoid]))
        found.sort(key=lambda f: (-len(f[0]), _key(f[1])))
        setups += [Setup(f"{form}#{rank}", form, m, med) for rank, (m, med) in enumerate(found, 1)]

    # Stable sort: setups sharing a formation and size keep their rank order.
    setups.sort(key=lambda s: (-len(s.members), s.formation))
    return setups, sorted(other, key=_key)


def _labels(d: np.ndarray) -> np.ndarray:
    """Average-linkage clusters of a distance matrix cut at CLUSTER_THRESHOLD, with no size filter."""
    if len(d) < 2:
        return np.ones(len(d), dtype=int)
    return fcluster(linkage(squareform(d), method="average"), CLUSTER_THRESHOLD, "distance")


def stability(
    d: np.ndarray,
    series_ids: list[str],
    clusters: list[list[int]],
    n_boot: int = STABILITY_N,
    seed: int = STABILITY_SEED,
    labels: Callable[[np.ndarray], np.ndarray] = _labels,
) -> list[float | None]:
    """Mean best-Jaccard of each cluster over series-bootstrap resamples; None if too few resamples are usable.

    A resample draws the series with replacement and reclusters the distinct rounds of the drawn series. A cluster
    needs at least 2 of its rounds drawn to score; it then scores the best Jaccard between those drawn rounds and
    any resample cluster, both restricted to the drawn rounds.
    """
    ids = sorted(set(series_ids))
    rows = {s: [i for i, x in enumerate(series_ids) if x == s] for s in ids}
    sets = [set(c) for c in clusters]
    scores: list[list[float]] = [[] for _ in clusters]
    rng = np.random.default_rng(seed)
    for _ in range(n_boot if ids else 0):
        drawn = {ids[k] for k in rng.integers(len(ids), size=len(ids))}
        sub = sorted(i for s in drawn for i in rows[s])
        lab = labels(d[np.ix_(sub, sub)])
        groups = [{sub[j] for j in np.flatnonzero(lab == v)} for v in np.unique(lab)]
        present = set(sub)
        for c, cs in enumerate(sets):
            kept = cs & present
            if len(kept) >= 2:
                scores[c].append(max(len(kept & g) / len(kept | g) for g in groups))
    return [float(np.mean(s)) if len(s) >= STABILITY_MIN_USABLE * n_boot else None for s in scores]


def _distances(group: list[RoundSnapshots]) -> np.ndarray:
    pts = [_xy(r) for r in group]
    d = np.zeros((len(group), len(group)))
    for i in range(len(group)):
        for j in range(i + 1, len(group)):
            d[i, j] = d[j, i] = matched_distance(pts[i], pts[j])
    return d


def _medoid(idx: list[int] | np.ndarray, d: np.ndarray, group: list[RoundSnapshots]) -> int:
    return min(idx, key=lambda i: (d[i, idx].sum(), _key(group[i])))


def _variants(form: str, group: list[RoundSnapshots], d: np.ndarray, series: dict[tuple[str, int], str]) -> list[Setup]:
    lab = _labels(d)
    sids = [series[_key(r)] for r in group]
    clusters = [idx.tolist() for v in np.unique(lab) if len(idx := np.flatnonzero(lab == v)) >= MIN_SETUP_ROUNDS]
    clusters = [c for c in clusters if len({sids[i] for i in c}) >= VARIANT_MIN_SERIES]
    found = []
    for c, score in zip(clusters, stability(d, sids, clusters), strict=True):
        if score is not None and score >= STABILITY_MIN_JACCARD:
            found.append(([group[i] for i in c], group[_medoid(c, d, group)], score))
    found.sort(key=lambda f: (-len(f[0]), _key(f[1])))
    return [Setup(f"{form}#{rank}", form, m, med, sc) for rank, (m, med, sc) in enumerate(found, 1)]


def group_formations(
    rounds: list[RoundSnapshots], sites: list[dict], series: dict[tuple[str, int], str]
) -> tuple[list[Formation], list[tuple[str, list[RoundSnapshots]]]]:
    """Listed formations (size desc, then label) and the smaller ones as (label, rounds); early contact is in neither.

    Each listed formation carries its stable variants. `series` maps (game_id, round_no) to a series id.
    """
    groups: dict[str, list[RoundSnapshots]] = defaultdict(list)
    for r in sorted(rounds, key=_key):
        if not r.early_contact:
            groups[formation(r.opening, sites)].append(r)

    listed: list[Formation] = []
    other: list[tuple[str, list[RoundSnapshots]]] = []
    for form, group in groups.items():
        if len(group) < FORMATION_MIN_ROUNDS:
            other.append((form, group))
            continue
        d = _distances(group)
        medoid = group[_medoid(range(len(group)), d, group)]
        listed.append(Formation(form, group, medoid, _variants(form, group, d, series)))
    listed.sort(key=lambda f: (-len(f.members), f.formation))
    other.sort(key=lambda o: (-len(o[1]), o[0]))
    return listed, other
