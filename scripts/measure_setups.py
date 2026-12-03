"""Measure M2 part 1 on the real cache: formation coverage, variant survival, reaction share, cold latency.

Usage: TELLS_DB=.cache/tells.duckdb uv run python scripts/measure_setups.py
Opens the DB read-only and prints aggregates only: no team names, ids, rounds or positions.
"""

import os
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
from fastapi.testclient import TestClient

from tells.analysis.mapframe import build_mapframe
from tells.analysis.params import MAP_MIN_GAMES, MIN_SETUP_ROUNDS, STABILITY_N
from tells.analysis.setups import _distances, _labels, group_formations
from tells.analysis.snapshots import snapshots_for
from tells.api.app import _ROUND_META, create_app

MIN_DEFENSE = 60  # design spec 7: team-maps with at least this many defense rounds
LATENCY_MAPS = 10  # design spec 4.8: p95 over the largest team-maps
_TEAM_MAPS = (
    "SELECT rt.team_id, g.map, count(*) FILTER (WHERE rt.side = 'defender') AS d"
    " FROM round_teams rt JOIN games g USING (game_id)"
    " WHERE g.map IN (SELECT map FROM games GROUP BY map HAVING count(*) >= ?)"
    " GROUP BY rt.team_id, g.map HAVING d >= ? ORDER BY d DESC, 1, 2"
)


def _get(client: TestClient, team_id: str, map_name: str) -> dict:
    r = client.get("/api/setups", params={"team_id": team_id, "map": map_name})
    r.raise_for_status()
    return r.json()


def _survival(cur, team_id: str, map_name: str) -> tuple[int, int]:
    """(variants kept, M1 clusters) for one team-map; M1 clusters = average-linkage clusters of >= MIN_SETUP_ROUNDS
    inside each listed formation, before the series and stability filters."""
    series = {(g, n): s for g, n, s, *_ in cur.execute(_ROUND_META, [team_id, team_id, map_name]).fetchall()}
    eligible = [r for r in snapshots_for(cur, team_id, map_name) if not r.early_contact]
    if len(eligible) < MIN_SETUP_ROUNDS:
        return 0, 0
    found, _ = group_formations(eligible, build_mapframe(cur, map_name).sites, {(r.game_id, r.round_no): series[(r.game_id, r.round_no)] for r in eligible})
    kept = sum(len(f.variants) for f in found)
    total = 0
    for f in found:
        lab = _labels(_distances(f.members))
        total += sum(1 for v in np.unique(lab) if (lab == v).sum() >= MIN_SETUP_ROUNDS)
    return kept, total


def measure(db: Path, min_defense: int = MIN_DEFENSE, map_min_games: int = MAP_MIN_GAMES) -> dict:
    con = duckdb.connect(str(db), read_only=True)
    cands = con.execute(_TEAM_MAPS, [map_min_games, min_defense]).fetchall()
    coverage, sizes, reacted, kept, total = [], [], 0, 0, 0
    # one app for the sweep: its caches are irrelevant here, only the answers are used
    with TestClient(create_app(db, None, map_min_games), base_url="http://127.0.0.1") as client, con.cursor() as cur:
        for tid, m, _ in cands:
            body = _get(client, tid, m)
            if body["eligible_rounds"] == 0:
                continue
            sizes.append((body["defense_rounds"], tid, m))
            coverage.append(sum(f["rounds"] for f in body["formations"]) / body["eligible_rounds"])
            reacted += any(f["reactions"] for f in body["formations"])
            k, t = _survival(cur, tid, m)
            kept, total = kept + k, total + t
    # cold latency: a fresh create_app (empty setups and mapframe caches) per team-map, over the largest ones
    latency = []
    for _, tid, m in sorted(sizes, reverse=True)[:LATENCY_MAPS]:
        with TestClient(create_app(db, None, map_min_games), base_url="http://127.0.0.1") as client:
            t0 = time.perf_counter()
            _get(client, tid, m)
            latency.append(time.perf_counter() - t0)
    con.close()
    return {
        "team_maps": len(coverage), "coverage": coverage, "m1_setups": total, "variants_kept": kept,
        "survival": kept / total if total else 0.0, "reaction_share": reacted / len(coverage) if coverage else 0.0,
        "latency": latency,
    }


def check(r: dict) -> None:
    assert r["coverage"] and all(0 <= c <= 1 for c in r["coverage"]), "coverage shares outside [0, 1]"
    assert 0 <= r["survival"] <= 1, "survival share outside [0, 1]"
    assert 0 <= r["reaction_share"] <= 1, "reaction share outside [0, 1]"
    assert r["latency"] and all(t > 0 for t in r["latency"]), "latency must be positive"


def _report() -> int:
    r = measure(Path(os.environ["TELLS_DB"]))
    check(r)
    q25, med, q75 = np.percentile(r["coverage"], [25, 50, 75])
    p95 = float(np.percentile(r["latency"], 95))
    ok_cov, ok_lat = med >= 0.60, p95 < 2.0
    print(f"team-maps with >= {MIN_DEFENSE} defense rounds on maps with >= {MAP_MIN_GAMES} games: {r['team_maps']}")
    print(f"STABILITY_N: {STABILITY_N}")
    print(f"coverage (share of eligible rounds in listed formations): median {med:.3f}, p25 {q25:.3f}, p75 {q75:.3f}  -> {'PASS' if ok_cov else 'FAIL'} (median >= 0.60)")
    print(f"variant survival: {r['variants_kept']} of {r['m1_setups']} M1 setups = {r['survival']:.3f}")
    print(f"team-maps with a reaction finding: {r['reaction_share']:.3f}")
    print(f"cold latency over the {len(r['latency'])} largest team-maps (fresh app each): p95 {p95:.3f} s, max {max(r['latency']):.3f} s, median {np.median(r['latency']):.3f} s  -> {'PASS' if ok_lat else 'FAIL'} (p95 < 2 s)")
    return 0 if ok_cov and ok_lat else 1


def main() -> int:
    try:
        return _report()
    except Exception as e:  # noqa: BLE001 - errors can carry team ids, maps or URLs; say only what kind of failure it was
        print(f"{type(e).__name__}: sweep failed (details withheld)", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
