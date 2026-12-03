"""How a player's later position changes with where first contact came, against what they do with no contact."""

from collections import defaultdict
from dataclasses import dataclass

from scipy.stats import fisher_exact

from tells.analysis.params import (
    REACTION_MAX_P,
    REACTION_MIN_ROUNDS,
    REACTION_MIN_SERIES,
)
from tells.analysis.setups import nearest_site, site_area
from tells.analysis.snapshots import RoundSnapshots

NO_CONTACT = "none"


@dataclass
class Reaction:
    player_id: str
    from_area: str
    to_area: str
    side: str
    moved: int
    rounds: int
    series: int
    base_moved: int
    base_rounds: int
    round_keys: list[tuple[str, int]]  # the moved rounds


def _side(r: RoundSnapshots, sites: list[dict]) -> str | None:
    """Site nearest the contact; "none" with no contact; None when it had contact of unknown place."""
    if r.contact_xy is not None:
        return nearest_site(*r.contact_xy, sites)
    return None if r.contact_between else NO_CONTACT


def _beats_base(moved: int, rounds: int, base_moved: int, base_rounds: int) -> bool:
    table = [[moved, rounds - moved], [base_moved, base_rounds - base_moved]]
    return fisher_exact(table, alternative="greater")[1] < REACTION_MAX_P


def find_reactions(rounds: list[RoundSnapshots], sites: list[dict], series: dict[tuple[str, int], str]) -> list[Reaction]:
    """Moves from an opening area to a later one that follow a contact side more often than they follow no contact."""
    # (player, from_area, side) -> [(round key, to_area)]
    groups: dict[tuple[str, str, str], list[tuple[tuple[str, int], str]]] = defaultdict(list)
    for r in rounds:
        if r.early_contact or not r.later:
            continue
        side = _side(r, sites)
        if side is None:
            continue
        later = {pid: (x, y) for pid, x, y in r.later}
        for pid, x, y in r.opening:
            if pid in later and pid != r.contact_player:  # a player's own contact round says nothing about reacting to it
                groups[pid, site_area(x, y, sites), side].append(((r.game_id, r.round_no), site_area(*later[pid], sites)))
    found = []
    for (pid, from_area, side), members in groups.items():
        if side == NO_CONTACT:
            continue
        base = groups.get((pid, from_area, NO_CONTACT), [])
        for to_area in sorted({to for _, to in members} - {from_area}):
            keys = [k for k, to in members if to == to_area]
            n_series = len({series[k] for k in keys})
            base_moved = sum(to == to_area for _, to in base)
            if (
                len(keys) >= REACTION_MIN_ROUNDS
                and n_series >= REACTION_MIN_SERIES
                and len(base) >= REACTION_MIN_ROUNDS
                and _beats_base(len(keys), len(members), base_moved, len(base))
            ):
                found.append(Reaction(pid, from_area, to_area, side, len(keys), len(members), n_series, base_moved, len(base), keys))
    return sorted(found, key=lambda f: (-f.moved / f.rounds, -f.moved))
