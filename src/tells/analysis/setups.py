"""Group a team's rounds into recurring whole-team setups by where its players stand at the opening moment."""

from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist, squareform

from tells.analysis.params import CLUSTER_THRESHOLD, MIN_SETUP_ROUNDS, SITE_RADIUS
from tells.analysis.snapshots import PlayerPos, RoundSnapshots


@dataclass
class Setup:
    setup_id: str
    formation: str
    members: list[RoundSnapshots]
    medoid: RoundSnapshots


def formation(opening: list[PlayerPos], sites: list[dict]) -> str:
    """Players per nearest site within SITE_RADIUS (else Mid), e.g. "2 A · 1 B · 1 C · 1 Mid"."""
    counts: Counter[str] = Counter()
    for _, x, y in opening:
        dist, label = min(((np.hypot(x - s["x"], y - s["y"]), s["label"]) for s in sites), default=(np.inf, "Mid"))
        counts[label if dist <= SITE_RADIUS else "Mid"] += 1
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
