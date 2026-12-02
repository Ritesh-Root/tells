"""Series-level evidence for how often a setup appears: a bootstrap interval and a plain-language count."""

import numpy as np

from tells.analysis.params import BOOTSTRAP_N, BOOTSTRAP_SEED


def series_interval(
    series_ids: list[str], member: list[bool], n_boot: int = BOOTSTRAP_N, seed: int = BOOTSTRAP_SEED
) -> tuple[float, float]:
    """95% interval of the member share, resampling whole series with replacement (rounds within a series are not independent)."""
    if not series_ids or len(series_ids) != len(member):
        raise ValueError("series_ids and member must be non-empty and the same length")
    _, codes = np.unique(np.asarray(series_ids), return_inverse=True)
    k = np.bincount(codes, weights=np.asarray(member, dtype=float))
    n = np.bincount(codes)
    draws = np.random.default_rng(seed).integers(0, len(n), size=(n_boot, len(n)))
    shares = k[draws].sum(axis=1) / n[draws].sum(axis=1)
    return float(np.percentile(shares, 2.5)), float(np.percentile(shares, 97.5))


def evidence_text(k: int, n: int, n_series: int, opponents: list[str]) -> str:
    if n_series == 1:
        return f"seen {k} times vs {opponents[0]}, one match"
    n_opp = len(set(opponents))
    return f"{k}/{n} rounds · {n_series} series · {n_opp} opponent{'' if n_opp == 1 else 's'}"
