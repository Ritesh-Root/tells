"""Tunable analysis constants. Times are seconds since barrier drop; distances are game units (1 unit = 1 cm)."""

OPENING_MAX_T = 8.0
OPENING_MIN_T = 4.0
LATER_T = 25.0
SITE_RADIUS = 2000.0
# 1000 (was 800): at 800 FlyQuest Red/Haven had 1 setup covering 4% of eligible rounds; 1000 gives 6 setups
# (21%) for FQR and 16 (35%) for team 4313, same-formation medoids ~1730 apart vs ~700 member-to-medoid spread,
# <= 1 one-series setup, no setup above 7.4% of rounds. Revisit after two-minute test #1.
CLUSTER_THRESHOLD = 1000.0
MIN_SETUP_ROUNDS = 3
OCC_CELL = 200.0
OCC_MIN_COUNT = 3
BOOTSTRAP_N = 2000
BOOTSTRAP_SEED = 7
# Design spec 4.1: a formation is listed from 3 eligible rounds; smaller ones pool into "Other formations".
FORMATION_MIN_ROUNDS = 3
# Design spec 4.1: a formation with fewer than 5 rounds is marked thin evidence.
THIN_ROUNDS = 5
# Design spec 4.2: series-bootstrap resamples per formation (may be lowered if latency needs it).
STABILITY_N = 200
# Design spec 4.2: fixed seed so stability scores reproduce.
STABILITY_SEED = 11
# Design spec 4.2: a variant is stable at mean best-Jaccard >= 0.6.
STABILITY_MIN_JACCARD = 0.6
# Design spec 4.2: a variant needs at least half the resamples usable (>= 2 of its rounds drawn).
STABILITY_MIN_USABLE = 0.5
# Design spec 4.2: a variant needs rounds from at least 2 series; one series cannot be resampled.
VARIANT_MIN_SERIES = 2
# Design spec 4.7: rounds 1 and 13 are pistol rounds (first of each half).
PISTOL_ROUNDS = (1, 13)
# Design spec 4.7: team loadout value (credits) below ECO_MAX is "eco", below HALF_MAX "half", else "full".
# Cache's non-pistol team loadouts have p10 9,750 and p30 20,500, so these cut near the 10th and 30th percentiles.
ECO_MAX = 10_000
HALF_MAX = 20_000
# Design spec 4.5 (as amended after final review): a reaction needs this many moved rounds, from this many series,
# and a no-contact base of at least REACTION_MIN_ROUNDS rounds; the move rate must beat the base's by a one-sided
# Fisher exact test at p < REACTION_MAX_P.
REACTION_MIN_ROUNDS = 3
REACTION_MIN_SERIES = 2
REACTION_MAX_P = 0.10
# Design spec 5: a map is offered for a team from this many games.
MAP_MIN_GAMES = 10
