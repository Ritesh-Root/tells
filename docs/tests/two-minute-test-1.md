# Two-minute test 1

## Setup

- Team: FlyQuest Red. Map: Haven.
- Fresh page load of the served app, nothing selected beforehand.
- Tester: the user, an active VALORANT player (spec section 12); optionally a higher-level player for a pro-level read.

## Timer

Start a two-minute timer when the page is ready. Stop at zero.

## Question

What would you tell your players before this match, and which rounds convinced you?

## Run (2026-12-03)

The user's own answers were not written down. At the user's request, the test was run as a proxy instead: three scripted testers who had not seen the tool or its code. Each was limited to 15 browser actions in place of the two-minute timer, and each used a different role and screen:

| Tester | Role | Screen |
|---|---|---|
| A | In-game leader preparing tomorrow's match | 1440 × 900 |
| B | Coach who distrusts stats tools and checks a replay | 1920 × 1080 |
| C | High-ranked player who has never used a scouting tool | 1280 × 800 |

This is not a player's read. Repeat it with a VALORANT player before test #2.

## Answer

All three testers gave the same core answer:

- "They have no default." The most common setup covers 5% of eligible rounds (6 of 112), and the others cover 3–4% each.
- "Expect the Operator and early contact." Every tester picked out the Operator, which appears in most setups, and fights before 25 s.
- "1 A · 2 B · 2 C went 0 for 4; 1 A · 1 B · 2 C · 1 Mid went 6 for 6." All three called both hints, not habits, because the samples are tiny.
- All three said they could not build a plan from two minutes on this screen.

## Rounds cited

- Round 7 vs Ghost Gaming (2026-05-30), lost: replayed by A. The attackers took C, and the replay matched the card.
- Round 12 vs Ghost Gaming (2026-05-30), lost: replayed by B. Positions matched the setup card. B noted that two of the setup's four losses come from the same series.
- Round 4 vs Wadadaa (2026-02-27), lost: replayed by C. C could not see how the attackers won it.

## What was confusing

- **Share wording.** All three were confused by "share of 112 rounds with a range (95% interval, resampling whole series)", and percentages read as win rates.
- **141 vs 112.** The header says 141 defense rounds, the cards use 112, and nothing explains why 29 early-contact rounds are dropped.
- **Layout jump.** All three lost the map panels or the Team/Map pickers off-screen after picking a setup.
- **Labels.** Agent tags overlap site letters (e.g. "NE Op" on C).
- **Late legend.** The legend for faint dots, replay marks and ticks is reached only by scrolling.
- **Formation names.** "1 A · 1 B · 2 C · 1 Mid" takes a moment, and it is unclear whether it describes the opening or 25 s.
- **Agent chips.** Every card shows the same five agents, so the chips carry no information.

## What was missing

Most asked for first:

1. **How to attack them.** A, B and C all asked what beat this setup: where and when attackers won, and what they did in the lost rounds.
2. **A baseline.** The team's overall defense win rate on the map, so 0 of 4 and 6 of 6 can be judged, plus a small-sample warning.
3. **A plain headline.** One sentence: "On Haven, FlyQuest Red defends …, usually …".
4. **More context.** Economy labels (pistol, eco, full buy), a side-by-side setup comparison, recency and roster changes, and attack-side setups.
5. **Movement and habits.** Rotations and retakes between the two snapshots, and utility habits.

## Builder notes

- The API confirms the coverage problem. On FlyQuest Red / Haven defense, 6 setups hold 23 of 112 eligible rounds (21%), 89 rounds fall into "other", and 29 are early-contact.
- At formation level (opening head-count per site, no position clustering), the same 112 rounds fall into 29 formations. The two largest hold 12 rounds each (11%), and formations with at least 5 rounds cover 67 rounds (60%). The team does vary, but the fine clustering hides most of what it does. "No default" is partly a fact about the team and partly the tool's coverage.
- `CLUSTER_THRESHOLD` in `src/tells/analysis/params.py` was set to be revisited after this test.

## M2 part 1 measurements (2026-12-03)

Run with `TELLS_DB=.cache/tells.duckdb uv run python scripts/measure_setups.py` (read-only; aggregates only). Scope: 191 team-maps with at least 60 defense rounds, on maps with at least 10 games. `STABILITY_N` stayed at 200.

| Measure | Result | Criterion |
|---|---|---|
| Share of eligible rounds inside listed formations | median 85.6% (p25 75.0%, p75 90.9%) | median at least 60%: pass |
| M1 setups that survive as stable variants | 900 of 940 (95.7%) | reported only |
| Team-maps with at least one reaction finding | 99.0% | reported only |
| Cold `/api/setups` latency, 10 largest team-maps | p95 0.472 s (median 0.411 s, max 0.504 s) | p95 under 2 s: pass |

How these were counted:

- "M1 setups" are the average-linkage clusters of at least `MIN_SETUP_ROUNDS` rounds inside each listed formation at `CLUSTER_THRESHOLD`, before the series and stability filters. Survival is variants kept over those clusters, over the same 191 team-maps.
- Latency is cold: a fresh `create_app` (empty setups and map-frame caches) per team-map, timed through `TestClient`. With 10 samples the p95 is interpolated between the two slowest.
- The reaction share counts every one of the 191 team-maps in its denominator, including any with no listed formation.
- Survival is high (95.7%): the 2-series rule and the Jaccard 0.6 rule remove few clusters at this threshold. The re-test, not this number, shows whether variants read as distinct setups.
