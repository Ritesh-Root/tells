# Methodology

Tells is a local, pre-match VALORANT scouting tool. It reads GRID match data, finds the defensive setups a team repeats on a map, and shows every number with the rounds behind it. This document explains how it does that. The code is the source of truth: each rule below names the file that implements it, and every constant comes from `src/tells/analysis/params.py` unless another file is named.

## 1. The problem

Before a match, Cloud9's VALORANT coaches learn an opponent's defensive habits by scrubbing VODs round by round: where the five players stand when the round starts, how they shift once the attackers show up, and how those rounds were lost. That takes hours per opponent and map, and it ends in impressions with no counts behind them.

Tells does the counting. A coach picks a team and a map and sees the team's recurring defensive formations, how often each one appears, how it lost, which players move after contact, and the actual rounds behind every number, each replayable in 2D.

## 2. Pipeline

```mermaid
flowchart LR
    feed["GRID series feeds<br/>+ ability supplement"] --> ingest["Ingest<br/>src/tells/ingest/"]
    ingest --> db[("DuckDB<br/>.cache/tells.duckdb")]
    db --> analysis["Analysis<br/>src/tells/analysis/"]
    analysis --> api["FastAPI on 127.0.0.1<br/>src/tells/api/app.py"]
    api --> ui["React + canvas UI<br/>web/src/"]
```

`uv run tells ingest` builds the database once (about three minutes for the full data set). `uv run tells serve` computes a team's setups on a map at the first request and caches the answer in memory (`create_app` in `src/tells/api/app.py`). The server opens the database read-only and writes nothing back.

## 3. Data pipeline

### What is read

- `val/series.csv` lists each series with its feed file and ability supplement; `meta/games.csv` gives each game's validity and team ids; `meta/teams.csv` gives team names (`src/tells/ingest/store.py`).
- A feed is zstd-compressed JSON lines of event envelopes, read with the Python 3.14 standard library (`src/tells/ingest/feed.py`). Each series is parsed in its own worker process, and one writer loads the results into DuckDB.
- The supplement gives one position and aim vector per ability cast. Tells takes the interpolated frame, or the nearer raw frame when the gap was too wide, and drops casts with neither (`src/tells/ingest/supplement.py`). Casts join feed ability events on `grid_event_id`.

### Rounds, time, sides and economy

`src/tells/ingest/series.py` makes one pass over each feed:

- A round runs from `game-started-round` to `game-ended-round`. Barrier drop is `round-ended-freezetime`, and round time `t` is seconds since barrier drop.
- At barrier drop, the full game state gives each team's side, team loadout value and score, and each active player's agent and whether an Operator is in their inventory. Benched or substituted players are ignored.
- The winner comes from `team-won-round`. With no such event the winner is unknown (null), never guessed.
- Economy word (`economy_bucket` in `src/tells/analysis/outcomes.py`): rounds 1 and 13 are `pistol`; otherwise a team loadout under 10,000 credits is `eco`, under 20,000 is `half`, and the rest `full`. These cut near the 10th and 30th percentiles of non-pistol team loadouts in the data.

### Positions, life, contact and plants

- **Positions.** The feed has no movement events, but almost every event carries every player's position in its game state. Each one becomes a sample. Samples outside barrier drop to round end are dropped, and a run of identical positions keeps only its first and last sample.
- **Life.** Kills and self-kills mark a player dead; revives mark them alive again.
- **Contact.** A `player-damaged-player` or `player-killed-player` event whose actor and target are on different teams, between barrier drop and round end. Each round stores its first contact time. The data has no line-of-sight information, so contact is the only in-round evidence that the two teams met.
- **Plants.** `player-completed-plantBomb`, placed at the planter's position in the same event. A missing position stays missing (NaN).

### Validity filtering

- Only VALORANT games marked `session_valid = True` in `meta/games.csv` are kept (`ingest` in `store.py`).
- A rolled-back game (`series-!started-game`) loses everything recorded under its id; a later restart under the same id counts as a new game.
- An event with `revertedEventId` removes the rows the reverted event created. A round whose start, barrier drop or end was reverted, or never arrived, is dropped. A round number that starts again replaces the earlier attempt.
- Reversal events carry restored state stamped with the wrong time, so their positions are not sampled.
- The database is built in a side file and swapped in only when every series has parsed. A failed series is named, and the old database stays untouched.

### Sampling caveat

Positions are event-sampled, not tracked. During design we measured a fresh position per player about every 1.6 s at the median (10th percentile 0.3 s, 90th 6–7 s; long gaps are mostly dead or stationary players). Tells interpolates linearly between samples and holds the first or last value outside them (`position_at` in `src/tells/analysis/snapshots.py`). The replay uses the same rule (`web/src/replay/interpolate.ts`) and states the sampling on screen.

### Data stays local

- The data repo is read from `STL_DATA_DIR`. The database lives at `.cache/tells.duckdb`; `TELLS_DB` can move it, but the name must end in `.duckdb`, and inside the repo it must stay under `.cache/` (`src/tells/config.py`).
- `.gitignore` excludes the data and every derived format. `scripts/check-no-data.sh` runs as a pre-commit hook (`.githooks/pre-commit`) and blocks feed, table and database files by name and extension.
- The server binds `127.0.0.1` only and refuses any Host header that is not a loopback name. The front end calls only the local API.
- Tests run on a synthetic data set in which every value is invented (`tests/fixtures/synth.py`). The repository ships code only.

## 4. Map frame

Tells draws each map from the data, never from game artwork (`src/tells/analysis/mapframe.py`). Game units are centimetres.

- **Silhouette.** Every position sample on the map, from every team and game in the cache, is counted on a grid of 200-unit (2 m) cells inside the map bounds from the feed. A cell with at least 3 samples is walkable. The UI fills the walkable cells and traces their outline (`web/src/map/canvas.ts`).
- **Spawns.** The mean position of each side's players at barrier drop.
- **Sites.** k-means (`scipy.cluster.vq.kmeans2`, k-means++ start, fixed seed) on every plant with a known position. k is 3 for Haven and Lotus and 2 elsewhere.
- **Letters.** Site centroids are lettered A, B, C from the attacker's right to left, facing the defender spawn. `src/tells/data/callouts.json` holds only our own per-map annotation: the site count, an optional flip and a `verified` flag. Every map in it is marked checked against public callout positions of its sites and spawns. An unchecked map would show "Site letters unverified".
- A map is offered for a team only when the cache holds at least 10 games on it (`MAP_MIN_GAMES`).
- The frame is computed when first requested and cached in memory. It is never written to disk.

## 5. Snapshots and contact

For each round a team played on defense, `snapshots_for` (`src/tells/analysis/snapshots.py`) reads two moments:

- **Opening snapshot:** at 8.0 s after barrier drop, or 1 s before first contact if that is earlier (`min(8.0, first_contact − 1.0)`). It shows the plan the team chose before the attackers revealed anything.
- **Later snapshot:** at 25.0 s. A round that ended before 25 s has no later snapshot.

Each snapshot lists the players alive at that moment at their interpolated positions. A player with no samples is left out.

**Early contact.** A round whose first contact comes before 5.0 s would put its opening before 4.0 s, while players are still leaving spawn. These rounds are kept out of formations, variants and reactions. They still count in the team's defense round total, its win baseline and its Operator rate, and the headline says how many there were. Every opening used for setups therefore falls between 4.0 and 8.0 s.

**Contact between the snapshots** is the first contact after the opening and no later than 25 s. The contacts table has no position, so Tells places the contact where the subject team's player in it stood at that moment: the victim if a defender was hit, the attacker if a defender dealt the damage. It also records which player that was.

## 6. Setups: formations and variants

`group_formations` in `src/tells/analysis/setups.py` groups a team's rounds without early contact at two levels.

### Formations

- Each player in the opening is given a **site area**: the nearest site if its centroid is within 2,000 units (20 m), else "Mid". "Mid" therefore means "not near any site", including connectors and the defender side of the map.
- A **formation** is the head-count per area, for example "2 A · 1 B · 1 C · 1 Mid". Rounds with the same label form one formation.
- A formation is listed when it has at least 3 rounds. Smaller ones are pooled under "Other formations", which shows its round total and expands to list them. Listed formations and that pool hold every eligible round exactly once.
- A formation is drawn by its **medoid**, the member round with the smallest total matched distance (below) to the other members. Every member round is drawn faintly behind it.

### Variants

Rounds can share a head-count yet use different spots. Variants split a formation by position:

- **Matched distance** between two openings: the optimal one-to-one pairing of players (Hungarian assignment, `scipy.optimize.linear_sum_assignment`), as the mean distance per player. Each unpaired player costs 2,000 units.
- Average-linkage hierarchical clustering on that distance, cut at 1,000 units (10 m mean per player).
- A cluster is a candidate when it has at least 3 rounds from at least 2 series. Resampling cannot test a one-series cluster, so it is never shown.
- **Stability check:** 200 series-bootstrap resamples with a fixed seed. Each resample draws the formation's series with replacement and reclusters the distinct rounds drawn. For a candidate, a resample is usable when at least 2 of its rounds were drawn. It then scores the best Jaccard overlap between those rounds and any resample cluster of at least 3 rounds (0 if there is none). A candidate becomes a variant when at least half the resamples are usable and its mean score is at least 0.6.
- An unstable candidate is dropped, and its rounds stay in the formation. Variants are ranked by size.

## 7. Reactions

`find_reactions` in `src/tells/analysis/reactions.py` asks whether a defender's later position depends on where contact came.

- **Unit:** one player, one opening area and one contact side. Opening and later areas use the formation rule above, and the player must be alive at both snapshots.
- **Contact side:** the site nearest the contact position, with no radius limit, so a fight in A Main is "A-side contact". Contact is never labelled Mid. Rounds with no contact between the snapshots form the **no-contact base**.
- **Rounds left out:** early contact, no later snapshot, and contact with no known position. For each player, rounds where that player was the team's player in the first contact are also left out, because their own fight cannot explain their own move.
- **Finding:** a move to a different area under one contact side. It is shown only when it has at least 3 moved rounds, from at least 2 series, against a no-contact base of at least 3 rounds, and when the move rate beats the base by a one-sided Fisher exact test (`scipy.stats.fisher_exact`, `alternative="greater"`) at p < 0.10. The table is [[moved, not moved], [base moved, base not moved]]. For example, 4 of 5 against 1 of 6 gives p = 0.067 and passes; 3 of 5 against 2 of 6 gives p = 0.39 and fails.
- **Pooling:** single formations are too small for these floors, so reactions pool every eligible round of the team on the map. A formation lists the findings whose player and opening area occur in its rounds, and the UI says the counts are pooled.
- **Wording** (`web/src/setups/Reactions.tsx`): "On A-side contact before 25 s, *player* (*agent*, Mid) moves to A: 4 of 5 rounds, 3 series. Without contact: 1 of 6." Each finding links to its rounds.

## 8. How a setup lost

`lost_round_facts` and `how_lost` in `src/tells/analysis/outcomes.py` describe the member rounds the team is known to have lost. A round with an unknown winner is not counted as a loss.

- For each lost round: the first plant, its site (nearest site centroid, or unknown if the planter had no position), its time, and the players alive on each side at that moment, written attackers v defenders, such as "4v3".
- Plants are grouped by site, with a count, the median plant time and each round's alive counts. Lost rounds with no plant are counted separately.
- This is description, not advice. The alive counts are shown so that a plant made 5v3 does not read as a beaten setup.
- It appears for every formation and for every variant with at least one loss. Each part filters the rounds table to its rounds.

## 9. Evidence and honesty

Shares and intervals come from `src/tells/analysis/evidence.py` and `src/tells/api/app.py`; the wording lives in `web/src/setups/`.

- **Share:** a formation's or variant's rounds over the team's rounds without early contact on that map. The UI writes it as "12% of rounds without early contact" next to "12 of 100 rounds", so it cannot be read as a win rate.
- **Interval:** rounds from one series are alike, so per-round formulas would be too narrow. `series_interval` resamples whole series with replacement 2,000 times (seed 7) and takes the 2.5th and 97.5th percentiles of the share. The UI writes "could be 6–17% in other matches", and a disclosure explains the method.
- **Counts:** every formation shows its rounds, series and distinct opponents, for example "12/100 rounds · 6 series · 5 opponents".
- **One series:** when all of a formation's rounds come from one series, the UI shows words, never a percentage: "seen 4 times vs *opponent*, one match".
- **Thin evidence:** a badge on any formation with fewer than 5 rounds or a single series.
- **Win line:** "Won k of n", or "Won k of d decided" when some rounds have no recorded winner. Formations add the team's own defense win rate on the map as a baseline. The baseline counts every defense round, early contact included, and leaves out rounds with no winner.
- **Operator:** "Operator in k of n" counts member rounds where any defender held an Operator at barrier drop. The headline gives the same rate over all defense rounds.
- **Headline:** one sentence per team and map, assembled from counted facts (`web/src/setups/Headline.tsx`), with the team's most common five-agent lineup on the line below.
- **Rounds behind every number:** the rounds table filters to the rounds behind any "how it lost" part or reaction. Every round opens a 2D replay with kills, the plant, and ability casts at their recorded origin and aim.

No sentence in the app comes from a language model. Every line is a template filled with counts.

## 10. Parameters

| Constant | Value | Role |
|---|---|---|
| `OPENING_MAX_T` | 8.0 s | Latest opening snapshot |
| `OPENING_MIN_T` | 4.0 s | Earliest opening; first contact before 5.0 s marks early contact |
| `LATER_T` | 25.0 s | Later snapshot; end of the contact window |
| `SITE_RADIUS` | 2,000 units (20 m) | Site-area radius; cost of an unpaired player |
| `CLUSTER_THRESHOLD` | 1,000 units (10 m) | Variant clustering cut |
| `FORMATION_MIN_ROUNDS` | 3 | Rounds to list a formation |
| `MIN_SETUP_ROUNDS` | 3 | Rounds per variant and per matching resample cluster |
| `VARIANT_MIN_SERIES` | 2 | Series per variant |
| `STABILITY_N` / `STABILITY_SEED` | 200 / 11 | Stability resamples |
| `STABILITY_MIN_JACCARD` | 0.6 | Mean best Jaccard to keep a variant |
| `STABILITY_MIN_USABLE` | 0.5 | Share of resamples that must be usable |
| `BOOTSTRAP_N` / `BOOTSTRAP_SEED` | 2,000 / 7 | Share and win-rate intervals |
| `THIN_ROUNDS` | 5 | Thin-evidence badge below this |
| `REACTION_MIN_ROUNDS` | 3 | Moved rounds, and no-contact base rounds |
| `REACTION_MIN_SERIES` | 2 | Series among the moved rounds |
| `REACTION_MAX_P` | 0.10 | One-sided Fisher exact test |
| `PISTOL_ROUNDS` | 1, 13 | Pistol economy word |
| `ECO_MAX` / `HALF_MAX` | 10,000 / 20,000 credits | Eco, half and full |
| `OCC_CELL` / `OCC_MIN_COUNT` | 200 units / 3 samples | Map silhouette |
| `MAP_MIN_GAMES` | 10 | Games for a map to be offered |

## 11. What Tells does not do

### By design

- **No language model or chatbot.** All text is templated from counts.
- **No exact utility landing reconstruction.** Casts appear in the replay at their recorded origin with their aim direction, and nothing is extrapolated from there.
- **No in-match use.** Tells is for preparation before a match or between maps.
- **No game artwork and no hosting.** Maps are drawn from position data, and the tool runs only on the coach's machine.

### Not built yet

Attack-side executes, pre-round predictors and counters, utility heatmaps, an Operator profiler beyond the per-formation Operator count, named callout zones, and date, roster or patch filters.

### Known limits

- **Sampling.** Interpolated positions can be off for a player who moved fast between samples (see section 3).
- **No line of sight.** Contact means damage or a kill. A team reacting to sound, utility or a sighting without damage looks like a no-contact round.
- **"Mid" is broad.** It covers everything more than 20 m from every site centroid.
- **Reactions are screened, not proven.** Each team-map tests many player, area, side and destination combinations at p < 0.10, with no correction for the number tested, so some findings will be chance. The counts and round links let a coach check a finding before trusting it.
- **Rounds are pooled over time.** All rounds in the cache count equally, though rosters change.
- **Few series, coarse intervals.** Intervals from a handful of series are coarse, which is why the series count is always shown.
- **Team identity is the data's team id.** Two spellings of one organisation stay separate teams.
- **Defense only.** The attack side is not analysed yet.

## 12. How to verify

The checks:

```bash
uv run pytest -q
uv run ruff check .
npm --prefix web run check
scripts/check-no-data.sh --all
```

Tests that pin the behaviour described above, all on synthetic data:

| Test file | What it pins |
|---|---|
| `tests/test_series.py` | Rolled-back games, reverted rounds and kills, repeated rounds, same-team damage not being contact, samples inside the live window |
| `tests/test_snapshots.py` | Opening time, the early-contact rule, interpolation at the edges, which player places a contact, empty later snapshot for short rounds |
| `tests/test_setups.py` | Formation labels, matched distance, the 3-round floor and "Other", the two-series rule, stability scoring |
| `tests/test_reactions.py` | The base of 3 rounds, the Fisher test, the own-contact exclusion, contact side never Mid |
| `tests/test_evidence.py`, `tests/test_outcomes.py` | Reproducible series interval, one-series wording, economy words, baseline without undecided rounds, how-it-lost grouping and alive counts |
| `tests/test_api.py` | Formations partition the eligible rounds, baseline over all defense rounds, thin flag, how-it-lost over losses only, reactions scoped to a formation |
| `tests/test_config.py` | `test_analysis_params_values` pins the core constants |
| `tests/test_data_guard.py` | The pre-commit data guard |
| `web/src/replay/interpolate.test.ts` | Replay interpolation matching the analysis |

`scripts/measure_setups.py` runs the analysis on the real cache. Start it with `TELLS_DB=.cache/tells.duckdb uv run python scripts/measure_setups.py`. It opens the cache read-only and prints aggregates only, never team names, ids, rounds or positions. Its scope is every team-map with at least 60 defense rounds on maps with at least 10 games. It fails when median formation coverage is under 60% or p95 cold latency is 2 s or more. The last recorded run, on 2026-12-03 over 191 team-maps:

| Measure | Result |
|---|---|
| Eligible rounds inside listed formations | Median 85.6% (25th percentile 75.0%, 75th 90.9%) |
| Fine clusters that survive as stable variants | 514 of 940 (54.7%) |
| Team-maps with at least one reaction finding | 79.1% |
| Cold `/api/setups` latency, 10 largest team-maps | p95 0.460 s |

The design history, including the two-minute tester runs that shaped these rules, is in `docs/dev-log/`.
