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
