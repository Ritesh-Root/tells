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
| M1 setups that survive as stable variants | 514 of 940 (54.7%) | reported only |
| Team-maps with at least one reaction finding | 79.1% | reported only |
| Cold `/api/setups` latency, 10 largest team-maps | p95 0.460 s (median 0.406 s, max 0.482 s) | p95 under 2 s: pass |

How these were counted:

- "M1 setups" are the average-linkage clusters of at least `MIN_SETUP_ROUNDS` rounds inside each listed formation at `CLUSTER_THRESHOLD`, before the series and stability filters. Survival is variants kept over those clusters, over the same 191 team-maps.
- Latency is cold: a fresh `create_app` (empty setups and map-frame caches) per team-map, timed through `TestClient`. With 10 samples the p95 is interpolated between the two slowest.
- The reaction share counts every one of the 191 team-maps in its denominator, including any with no listed formation.
- Survival is 54.7% after the final-review fixes: stability now counts only resample clusters of at least `MIN_SETUP_ROUNDS` rounds as matches (ruling R16), so a variant that shrinks below 3 rounds in a resample scores 0 there. The re-test, not this number, shows whether variants read as distinct setups.
- Reaction share is 79.1% after the final-review fixes (ruling R15: a no-contact base of at least 3 rounds, a one-sided Fisher exact test at p < 0.10, and the contact player's own rounds left out for them). It is still high: pooling over a team's whole map gives many (player, opening area, side) cells, so some pass by chance. The reaction line carries its counts, and two-minute test #2 shows whether coaches read them as findings.
- Before final review (first measurement above, point-estimate rule and no size filter): survival 900 of 940 (95.7%), reaction share 99.0%, latency p95 0.472 s (median 0.411 s, max 0.504 s). Coverage was the same, median 85.6%.

## Proxy re-test after M2 part 1 (2026-12-03)

Same brief and three roles as the first run, against the M2 part 1 build (formation cards, baseline, how it lost, reactions). Testers A and B used FlyQuest Red / Haven. Tester C used Team Liquid Visa / Split, the largest verified 2-site team-map (218 defense rounds). Tester A's scroll command moved only the window, which no longer scrolls in the new layout; B and C used a mouse-wheel scroll over the column they wanted.

### Against the pass criteria (spec 7)

| Criterion | A | B | C |
|---|---|---|---|
| Names a formation with its share | 1 A · 1 B · 2 C · 1 Mid, 11% | same, 11% (top two tie) | 1 A · 1 B · 3 Mid, 35% |
| Gives a "how it lost" fact | lost rounds were mostly A plants at 45–56 s | losses mostly A plants | 18 losses split 9 A plants, 9 B plants |
| Reports the layout jump | no | no | no |
| Reports the share wording as confusing | yes: "11% reads like a win rate at first glance" | numbers on different bases (141 vs 112) | "likely 30–41%" is jargon |

Result: three of four criteria pass. The share wording still confuses at first glance, so part 1 is not done until that is fixed and re-tested.

### Answers in short

- A: no default (two openings at 11%); Operator on the C side early in about a third of rounds; the 1 A · 2 B · 2 C look lost 0 of 4; a late A hit looks promising. All hedged on small samples.
- B: won 56% of 141 defense rounds; no default; losses mostly A plants; one replay (round 25 vs SEN Otters) matched "lost, planted A".
- C: won 63% on Split defense; most common opening 1 A · 1 B · 3 Mid (35%); losses split evenly between A and B plants, so no clear weak site.

### What was confusing (new or still open)

- Clicking a "planted A" or reaction filter shows no visible change: the rounds table is below the maps, off-screen in its own scrolling column (A, C).
- "Variant" is unexplained, and "Variant 1: won 6 of 6" beside "won 8 of 12" is hard to read (A, B, C).
- "4v2" in how-it-lost is unexplained (C). A stray comma sits between the A and B lines (C).
- The replay does not show which formation the round belongs to, and its markers have no legend in view (B, C). B misread round 25's opening as 2 A / 2 C / 1 Mid; the data gives 1 A · 1 B · 2 C · 1 Mid at 8.0 s, the same time the replay uses.
- An agent tag is clipped at the right edge of the Later map (C).
- The two columns scroll separately, and the first scroll often hits the wrong one (C).

### What was missing (for later parts)

- A plain "what to do" line or weakest-site call, and attack-side advice (all three). Counters are M3.
- Roster and date filters, since older rounds have other players (A, B). The date range is part 4.
- Utility habits (A, C). Utility heatmaps are part 3.
- A lost-only filter and a way to see the excluded early-contact rounds (B).

## Proxy re-test 2 after the re-test fixes (2026-12-03)

Same brief, roles, screens and team-maps as the re-test above, after Task 9 (plain share wording, sticky filter bar, variant and alive keys, formation in the replay). All three scrolled with a mouse wheel.

| Criterion | A | B | C |
|---|---|---|---|
| Names a formation with its share | 1 A · 1 B · 2 C · 1 Mid, about 1 in 9 rounds | same, 11% | 1 A · 1 B · 3 Mid, 35% |
| Gives a "how it lost" fact | 1 A · 2 B · 2 C plants came early (about 30 s) | win/loss only (1 A · 2 B · 2 C lost 5 of 6) | losses split between A and B plants |
| Reports the layout jump | no | no | no |
| Reports the share wording as confusing | "could be 4–18% in other matches took a moment to parse" | no | "could be 30–41%" and the "95% intervals from resampling whole series" caption are stats language |

Change from the first re-test: nobody read the share as a win rate, and the filter bar made filter clicks visible. Still open:
- The technical caption under the list ("95% intervals from resampling whole series").
- `team 56% on defense here` repeated on every variant, which reads as the variant's own rate (A, B).
- Every formation's first variant is called "Variant 1", which reads as one shared thing (A).
- A player's agent differs between the map legend, Reactions and the replay, because each uses a different round (C).
- The replay's controls sit below the fold at 1280×800 and 1920×1080 (B, C).
- "Pooled over all formations" under a selected formation reads as being about that formation (B).

Missing, as before: a "what to do" line (counters, M3), date and roster filters (part 4), and utility (part 3).

Verdict: formation and share passed 3/3, how it lost 2/3, the layout jump 0/3, and the share wording was mild for 2/3. The spec-7 gate is not met as written. Ruling R14 waives it in favour of two-minute test #2 with a player (parent spec section 12, M3).
