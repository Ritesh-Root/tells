# Tells — design

Status: draft for approval · 2026-12-02
Hackathon: Cloud9 x JetBrains "Sky's The Limit" 2026, Category 1 (VALORANT / Game Changers tactical scouting)
Deadline: 2027-01-12 11:00 PT (target submission 2027-01-09)

"Tells" is a working product name (my call; renameable).

## 1. Intent and why

Win Category 1. Cloud9 says winners are picked "based on design and usability for Cloud9 staff", and scores five equal criteria: technological implementation (use of JetBrains tools), design, potential impact, quality of the idea, presentation (3-minute video).

The problem Cloud9 states: before every match, VALORANT and Game Changers coaches scrub VODs by hand to find where opponents place utility and where their Operator player sets up. They want a visual tool (heatmaps, filters, hard numbers, sample sizes; explicitly not a chatbot) that turns GRID match data into tactical insight, ideally with anti-strat suggestions and self-scouting.

Why a different angle: two Category 1 entries were already public on 2026-12-02 (SIGHTLINE, SiteSight). Between them they ship the whole featured blueprint: utility heatmaps with k/N counts, maps rebuilt from player positions, landing estimates fitted from damage events, Operator time windows, anti-strat cards, C9 self-scout and printable briefs. More entries will converge on the same list. The blueprint is the floor, not the win.

Tells works at the level coaches think in: **whole-team setups and executes**, the **tells** that predict which one is coming, **what has beaten each one**, and **the actual rounds behind every number**, replayed in 2D so a coach can verify a claim without opening a VOD.

## 2. Audience

- Primary: Cloud9 VALORANT (VCT Americas) and Cloud9 Game Changers coaches and analysts preparing for a specific opponent on a specific map.
- Secondary: players, via a printable per-map scouting packet.
- Judges: Cloud9 staff (CEO, LoL head coach, AGM, engineers, events) and JetBrains staff (ML, architecture, marketing). Most will judge from the video and text; some may run it.

## 3. Goals, non-goals, anti-goals

Goals
1. A coach picks "us", an opponent and a map, and within two minutes sees the opponent's recurring defensive setups and attack executes, how often each happens, what predicts them, and what has beaten them.
2. Every number carries its evidence: k/N rounds, how many distinct series and opponents those rounds come from, date range, an interval that accounts for rounds from the same series being alike, data-quality flags, and a click-through list of the rounds, each replayable in 2D.
2a. Every tell states how Cloud9 could know it (its witness) and which Cloud9 decision is still open when they learn it (its deadline).
3. The tool answers both of Cloud9's example insights directly and visually:
   - "Opponent A most often (60%) uses their Sentinel utility at point (X, Y) on Map B."
   - "Team C's primary Operator player holds aggressive angles at location D 80% of the time between 0–20 s, and only 10% between 20–40 s."
4. The featured blueprint is fully covered underneath (utility heatmaps by ability class, Operator profiler, dynamic filters, anti-strat suggestions, self-scouting).
5. Self-scouting shows Cloud9's own predictability: which of Cloud9's setups an opponent could read from tells.
6. Player tendencies follow a player across roster changes (Game Changers rosters churn).
7. A printable per-map scouting packet for players.
8. Judges can install and run it from the README in a handful of commands against their own copy of the data.
9. Genuine, documented, substantial use of JetBrains tools (PyCharm, Air, Junie where available) and a strong "AI-powered workflow" bonus write-up.

Non-goals
- LLM chat or prompt interface. Text in the app is templated from statistics.
- Live, in-match use. Tells is pre-match and between-maps prep.
- League of Legends.
- Accounts, multi-user sync, cloud hosting of data.
- Exact utility landing reconstruction (organizers say it is not required).

Anti-goals (failure even if it "works")
- A number shown without its sample size, or an estimate shown as a measurement.
- Any GRID data, decompressed copy or derived dataset committed to git or hosted publicly.
- Riot artwork, Riot map images, Cloud9 or JetBrains logos, or copyrighted music in the app or video.
- A setup list that looks like noise to a coach (clusters that don't read as recognisable setups).
- A tell Cloud9 could not have observed in time, or one that "predicts" part of its own setup definition.
- A counter whose success is really explained by a player advantage before entry, or by failed attempts being filed elsewhere.
- A one-match habit presented as a repeatable pattern.
- A demo that only runs on the builder's machine.

## 4. Constraints

Hackathon rules
- Must be built with at least one JetBrains tool. "Technological Implementation" judges how thoroughly and skillfully JetBrains tools are used. Committing `.idea`, `.junie` or `.air` folders is encouraged as evidence.
- Public repo (GitHub), open-source license file at root, detectable in the About section.
- Text description incl. which JetBrains tools were used and what each did; methodology write-up; demo video ≤ 3:00 public on YouTube (no third-party trademarks or copyrighted music without permission); working build for judges.
- Bonus prize: a direct URL to a write-up (e.g. `AI_SHOWCASE.md`) or a short video on how JetBrains IDEs / Junie / Air were used.
- Riot developer policies apply; original names, art and presentation.

Data license (proprietary, Cloud9)
- Licensed only to registered participants, only for building and judging the project, only during the hackathon period.
- No redistribution in any form: no committing data or derived datasets that contain or allow reconstruction of it; no hosting it publicly. Results, statistics, charts and screenshots may be shown to judges; small excerpts only where needed to demonstrate.
- AI tools: training/retention opt-out must be enabled (user confirmed for Claude on 2026-12-02).
- Data must be processed on the user's machine, not uploaded to cloud compute or storage.
- AI agents may read raw feed rows, ingest logs and query results while building (license section 4(c); the Claude training opt-out is on). This covers Claude Code and every subagent it spawns. Junie may be used on the data only with JetBrains AI detailed data sharing switched off.
- Projects load data from a local clone of the data repo (`STL_DATA_DIR`, default `../stl-hackathon-2026-grid-starter`). The README pins the data commit the project was built against (`af23558`, 2026-11-21).

Consequence: **no public hosted demo**. The judge build is the repo plus install steps; the data README tells judges to get the data from the data repo. Rules let judges score from the video and text alone, so the video must carry the whole story. A judge-only, password-protected demo with aggregate excerpts is built only if organizers confirm it is allowed (the user asks on the Cloud9 Discord).

Environment
- macOS arm64, 10 cores, ~270 GB free. Python 3.14 available (stdlib `compression.zstd`). PyCharm 2026.3.0.2 with Air bundled is installed. Node via `~/.local/bin`.
- User has a GitHub Student Pack JetBrains license; hackathon All Products Pack + AI Ultimate codes pending (AI Ultimate does not activate on student licenses). Air works with the user's Claude subscription in terminal mode regardless.

## 5. Data facts (verified 2026-12-02 on series 2972936 and 2843069)

- 857 VALORANT series, 2,078 games. Cloud9: 19 series (VCT Americas 2025, 1 Hz movement in the supplement). Cloud9 GC: 9 series (Game Changers NA Split 2 2026, 5 Hz).
- A series file is ~1.3 MB compressed and parses in ~1.2 s single-core with stdlib JSON. Full corpus ≈ 15–20 min single-core, a few minutes on 10 cores.
- **Positions:** every live-round event's `seriesState` carries all 10 players' `position` (some events carry more than one game; filter to the current game). Per player, a fresh position arrives every 1.6 s median (p10 0.3 s, p90 6–7 s; long gaps are mostly dead or stationary players). There are no dedicated movement events. This supports approximate 2D round replay and position snapshots at any round time.
- **Supplement:** each ability cast has precise 3D position, unit aim vector and velocity (5 Hz frames; 1 Hz in VCT Americas 2025), with quality flags. Joins on `grid_event_id`.
- **Round clock:** `round-ended-freezetime` marks barrier drop; `game-set-gameClock` gives `currentSeconds`. Round time t = event time − barrier drop.
- **Economy and weapons:** player `inventory.items` (names include Operator, Outlaw, Marshal, Odin, shields), team `loadoutValue` / `netWorth`. Item pickup/drop events exist (Operator handoffs).
- **Damage:** `damageDealtSources` with source names and damage types (lets us tie ability damage to target positions for throw-distance fitting).
- Kill, plant (positions via snapshot), defuse, round win, game win events are present. Partial states must be merged; rolled-back games (`series-!started-game`) and `session_valid = false` sessions must be dropped.

## 6. Approaches considered

A. **Blueprint, best polish.** Build exactly the featured feature list, out-execute rivals on UX and video. Low risk. Two rival entries show the blueprint is easy to replicate, but that alone does not prove a simpler product scores worse; what decides it is whether a coach gets more from B in two minutes. Milestone 1 tests exactly that on a thin slice before the rest is built.

B. **Setup scout (chosen).** Group each opponent round into recurring whole-team setups (defense) and executes (attack); attach tells, counters and round-level evidence with 2D replay; keep the blueprint layers underneath; add self-scout predictability and roster carry-over. Higher novelty and coach relevance; risks are clustering quality and replay fidelity (replay verified feasible above).

C. **Live series companion.** Replay a feed as if live, predict next-round setups, flag deviations. Biggest demo wow, but thin on the scouting the brief asks for, and in-match tools may conflict with league rules. Possible stretch feature of B only if time remains.

Chosen: B, by the user, 2026-12-02.

## 7. Product

### 7.1 Screens

1. **Match Prep (home).** Pick "us" (Cloud9, Cloud9 GC, or any team for demo), the opponent, and a date range. Per map: games and rounds available, opponent's map record, data quality (share of 5 Hz rounds), recency, and the top three findings with evidence chips. Click a map to open the Map Room.
2. **Map Room (core).** The map drawn from data (see 7.3). Side toggle (opponent on defense / on attack). Tabs:
   - **Setups** (defense): ranked list of the opponent's recurring setups, defined by their **opening** positions (before any contact). Each card: plain description (e.g. "2 A · 1 Mid · 2 B, trip on A Main, Op Mid"), k/N rounds across m series with interval, round win rate, typical economy, Operator presence, agents. Selecting one draws the opening snapshot and the later snapshot side by side, the sentinel utility, the Op position, and a ghost overlay of every member round for consistency.
   - **Reactions** (defense): how a setup changes after contact, as findings in their own right ("Mid player rotates to A on early A contact: 6 of 8 rounds with A contact before 20 s, 4 series").
   - **Executes** (attack): recurring executes by site, timing bucket (fast / default / late) and utility sequence; frequency and success, failed attempts included.
   - **Tells**: conditions that shift which setup or execute comes next. Each tell shows its witness, its deadline, and how it held up on later matches it was not discovered on ("After losing the previous round on B: B-heavy opening 64% vs 31% base. Known: before the round. Informs: Cloud9's attack plan. Later matches: held 5 of 7").
   - **Counters**: per setup, what has beaten it across the league and for Cloud9 specifically. Every counter shows the player count before entry, includes failed attempts, and lists losing rounds next to winning ones.
   - **Utility** (blueprint): heatmaps by ability class (placeable sentinel first, then recon, smokes, stall, flashes), cast origin vs estimated landing, time window, player/agent/composition/patch/side filters; hover shows hard numbers per zone ("trip in A Main: 18/24 defense rounds").
   - **Operator** (blueprint): buy rate by economy and side, primary holders and handoffs, holder positions by time window (setup, 0–20 s, 20–40 s, 40 s+), forward vs passive classification, first engagements and outcomes.
3. **Evidence drawer** (from any number): the rounds behind it (match, date, map, round number, side, economy, score, result). Click a round for the **2D replay**: interpolated player movement, ability casts at precise supplement positions with aim rays, kills, plant/defuse, round timeline, speed control, jump to snapshot time. A clear label states positions are event-sampled (median 1.6 s).
4. **Self-scout.** The same views with Cloud9 as subject, plus a predictability panel: Cloud9 setups an opponent could read from tells, ranked by how readable they are.
5. **Scouting packet.** Print-ready per-map page: top setups with mini-maps, Operator profile, top tells, counters, evidence counts.

Filter state lives in the URL so any view is linkable and reproducible in the video.

### 7.2 Analysis methods

Round model
- Live round start = `round-ended-freezetime`; t = seconds since then. Side per team per game from state. Economy bucket per team from loadout value at barrier drop (pistol, eco, half/force, full; thresholds builder's call, documented). Outcome from `team-won-round`. Plant site = nearest site centroid to the planter's position.

Map frame (no Riot artwork)
- Per map, an occupancy grid from all player positions renders the playable silhouette. Site centroids from k-means on plant positions (k = number of sites for that map). Spawns from freezetime positions by side.
- Zones: the walkable area is partitioned into roughly 20–40 zones (method builder's call, e.g. k-means on occupancy-weighted cells). Zone labels come from a committed per-map callouts file (a few dozen named anchor points per map, nearest wins) that we author by hand from the rendered silhouettes, editable in-app; sites and spawns are auto-labelled. The callouts file is our own annotation: it holds no event data and cannot reconstruct any (my call; the occupancy grids and silhouettes themselves are computed locally and never committed).

Contact
- "Contact" = any damage or kill event between the two teams, or enemy ability damage on a player, with its time and zone. The data has no line-of-sight information, so contact is the only in-round evidence that one team observed the other.

Setups (defense)
- Two snapshots per defensive round (nearest position sample within ±2 s):
  - **Opening**: before contact, at the earlier of a fixed early time (about 8 s after barrier drop; exact value builder's call) and one second before the round's first contact. This is the plan the team chose with no information.
  - **Later**: about 25 s after barrier drop (builder's call).
  - Plus a flag and the zone(s) of any contact between them.
- Setups are clustered on the opening snapshot plus the estimated landing zones of sentinel utility placed before it. Two levels: **formation** (players per site area, e.g. 2-1-2) groups rounds coarsely; within a formation, rounds are clustered by a distance that combines optimal player-to-player matching of positions (Hungarian assignment) and utility zones. Clustering method and thresholds are the builder's call; minimum cluster size 3 rounds; everything else is "other".
- Each setup is shown by its medoid round, its member rounds, and an auto-generated description.

Reactions (defense)
- For rounds of a setup, compare opening and later snapshots per player. A reaction = a player's zone change, grouped by where contact happened between the snapshots (e.g. "on A contact before 20 s, the Mid player moves to A"). Reported with rounds, series and the no-contact baseline (how often the same player moves anyway).

Executes and attempts (attack)
- An **attempt** on a site = at least two attackers entering that site's approach zones or the site itself, or contact there, within a window (thresholds builder's call). Outcomes: planted, failed entry (died or retreated before planting), or rotated away. A round can contain several attempts.
- Per attempt: player count alive on each side at the moment of entry, timing bucket (fast / default / late), and the ordered utility classes used in the ~10 s before entry.
- Executes = recurring patterns of site × timing × utility among an opponent's attempts. Rounds classified by the fallback rule (no clear attempt) are flagged, never silently merged.

Tells
- Each candidate tell records:
  - **Witness**, how Cloud9 could know it. Pre-round public: previous round result and where it was lost, score, half, pistol. Pre-round inferred: enemy economy reconstructed from earlier rounds (labelled "inferred"). In-round: only facts established by contact with a Cloud9 player, at the contact time.
  - **Deadline**, the Cloud9 decision still open when the witness arrives (e.g. where to attack, before Cloud9's own first attempt; or where to rotate, before the enemy's plant).
  - **Target**, an enemy behaviour determined strictly after the witness time that does not reuse the witnessed fact. No tell may predict part of its own definition.
- Start with pre-round tells (clear witness and deadline). Add in-round tells only where both hold.
- **Discovery and testing are split by time.** Tells are found on an opponent's earlier series, their definition frozen, then measured on later series: shown as "held k of m in later matches" next to the base rate there. Ranking uses that later-match performance, not in-sample lift. Tells with no later data are labelled "untested"; the number of conditions searched is shown.
- When all evidence comes from one series, the app says so in words ("seen 5 times vs Team X, one match") instead of a percentage.
- No opaque model. An optional combined "next round" estimate may be shown only if clearly labelled.

Counters
- League-wide: assign every attempt any team made against this opponent's defense to the opponent's nearest setup (by opening snapshot); report outcomes by site and timing, with failed attempts included.
- Player count before entry is shown on every counter; the default view compares even or near-even entries, with a toggle for all.
- Winning and losing rounds are listed side by side so the coach can inspect both before trusting a counter.
- Structural: the least-defended area at the opening snapshot, and utility coverage gaps.
- For heavily trapped zones: whether clearing utility (recon, flash, damage) into that zone before entry changed outcomes, with the same player-count control.
- Cloud9-specific: Cloud9's own attempts against rounds matching that setup.
- Every counter is a templated sentence with n, series count and a link to its rounds.

Utility and landing estimates
- Cast origin from the supplement (`interpolated` when quality is `ok`; otherwise the closer frame; drop `missing_both`).
- Ability taxonomy (ID → class) is a committed mapping we author.
- Landing estimate: placeables projected along the aim vector to the floor within the ability's deploy range; thrown damaging abilities use a throw distance fitted from damage events (target positions after ability damage). All estimates are labelled ESTIMATE with an uncertainty radius; cast-origin view is always available.

Operator profiler
- Op presence per player per round from inventory at barrier drop; buy rate by side and economy; holder share; handoffs from pickup/drop events.
- Holder positions per time window; "forward" vs "passive" from the holder's position relative to the nearest site and the defenders' median along the spawn-to-spawn axis (exact rule builder's call, documented).
- First engagement: the holder's first kill or death with time, location and result.

Evidence and honesty
- Every proportion shows rounds, distinct series and distinct opponents. Intervals come from resampling whole series (rounds within one series are not independent), not from per-round formulas. "Thin evidence" badge under 5 rounds or a single series; date range; patch filter; share of 1 Hz vs 5 Hz rounds; optional recency weighting.

Roster carry-over
- For each player on the opponent's current roster with few rounds on that team, player-level tendencies (Operator habits, sentinel placements by agent) are pulled from their earlier teams via `players.csv` history and labelled "from previous team". Team-level setups do not carry over.

Self-scout predictability
- Run tells mining with Cloud9 as subject and rank Cloud9 setups/executes by how strongly they are predicted.

### 7.3 Visual direction

Coach-tool aesthetic: dense but calm, dark-first, legible at a glance, built for a second monitor in a scrim room. Maps are clean vector silhouettes from data, with heat and markers on top. Detailed art direction comes from the `ritesh-design` pass at the start of implementation. No Riot or Cloud9 artwork; team names appear as text only.

## 8. Architecture

- **Ingest (Python 3.14):** streams each series feed and supplement in parallel worker processes, merges partial states, drops rolled-back games and invalid sessions, and writes normalized tables to a local DuckDB file under a git-ignored `.cache/`. Tables (indicative): series, games, rounds, round_teams, player_games, position samples, casts, damage, kills, plants/defuses, inventory at barrier drop, Operator pickups/drops. A `--teams`/`--events` subset flag keeps judge setup fast.
- **Analysis (Python):** map frames, zones, setups, executes, tells, counters, utility, Operator profiler, evidence. Heavy results precomputed after ingest; filters answered by queries.
- **API (Python, local):** JSON endpoints, also serves the built front end. One command starts everything and opens the browser.
- **Front end (TypeScript, React, Vite):** Canvas 2D for maps, heatmaps and replay (devicePixelRatio aware); print stylesheet for the packet.
- **Tests:** unit and invariant tests on small **synthetic** fixtures we author (never real data); front-end logic tests; an end-to-end smoke test that runs only when `STL_DATA_DIR` exists. CI runs on synthetic fixtures only.
- **Data guard:** `.gitignore` patterns from the data README, a pre-commit check and a CI check that fail if any data-like file is tracked.
- Library choices and exact versions are looked up from primary sources and audited at plan time.

## 9. JetBrains tools (must be true, and documented in TOOLING.md)

- **PyCharm (2026.3):** main IDE for Python and TypeScript. Committed `.idea` with run configurations (ingest, API, web dev, tests), an inspection profile, HTTP Client `.http` files for the API, and a DuckDB data source used to explore derived tables. Debugger used on ingest.
- **JetBrains Air in PyCharm:** all product code is written from Air agent sessions: the orchestrating Claude Code session runs in Air's terminal mode inside PyCharm, and the subagents and git worktrees it spawns run under that session. Changes are reviewed in the IDE. TOOLING.md describes this exactly, including that research, design and planning happened earlier in a plain Claude Code terminal session.
- **Junie:** independent review and test-writing passes on selected modules, if the AI Ultimate code activates; otherwise stated honestly as not used.
- Bonus: `AI_SHOWCASE.md` (and optionally a short vertical video) with concrete evidence: sessions, what each agent did, what failed and how it was caught.

## 10. Submission deliverables

- Public GitHub repo on the user's account; MIT license; README with judge quickstart; `METHODOLOGY.md`; `TOOLING.md`; `AI_SHOWCASE.md`; Riot "not endorsed" notice.
- Demo video ≤ 3:00 (problem → pick opponent → setups and reactions → tells with witness and deadline → counter with losses shown → evidence replay → the two example insights → self-scout → packet). Voiceover generated with the user's ElevenLabs account; no copyrighted music. User uploads to YouTube.
- Devpost text and methodology fields drafted; the user submits.

## 11. Milestones

| Dates | Milestone |
|---|---|
| Dec 2–6 | Repo, PyCharm + Air setup, ingest + data model, map frame. **Vertical slice:** one opponent, one map (FlyQuest Red on Haven, defense: 8 games across 8 series; my call), one setup card with opening and later snapshots, its evidence rounds and a basic 2D replay. **Two-minute test #1** (see section 12) |
| Dec 7–13 | Setups and reactions for all teams and maps, API + UI shell, utility heatmaps with landing estimates, Operator profiler; direction adjusted by test #1 |
| Dec 14–20 | Tells (witness, deadline, later-match testing), attempts and counters, executes, Match Prep; **two-minute test #2** |
| Dec 21–27 | Self-scout, roster carry-over, scouting packet, design polish |
| Dec 28–Jan 3 | QA, insight sanity checks, performance, accessibility, security review, docs |
| Jan 4–9 | Video, write-ups, bonus story, submission (buffer to Jan 12) |

## 12. Validation and cut order

Validation of setups, tells and counters
- Automatic checks: cluster stability under resampling of whole series, separation between clusters, and that medoid rounds sit close to their members. A setup that fails stability is merged into its formation. Tells and counters must pass the later-match test before they are featured.
- Builder review: every finding shown in the video is checked by replaying its rounds and confirming the description matches what the players did.
- **Two-minute test** (end of Milestone 1, again in Milestone 3): a VALORANT player gets two minutes with the current build, then answers "What would you tell your players before this match, and which rounds convinced you?" The answers, not rival feature lists, decide where the next week goes. Testers: the user (active VALORANT player); optionally a higher-level player or Cloud9 staff via the Cloud9 Discord office hours for a pro-level read.
- Fallback rule: if fine-grained setups are not stable by Dec 20, ship formation-level setups only.

Cut order if time runs short (first cut first; my call): roster carry-over → executes → scouting packet → self-scout predictability panel → counters beyond league-wide win rates. Never cut: setups (at least formation level) with opening and later snapshots, reactions, evidence drawer with 2D replay, utility heatmaps, Operator profiler, the two example insights, the video.

## 13. Risks

- Setup clusters don't read as real setups → formation-first grouping, minimum support, medoid display, tune on teams with many rounds; fall back to formation-level only if needed.
- Replay fidelity (event-sampled positions) → interpolate, label sampling, never derive precise claims from interpolated paths.
- Overfitting from searching many conditions, and one-series habits looking repeatable → discovery/test split by time, series-level resampling, series counts on every claim.
- Early contact makes the opening snapshot very early (players still leaving spawn) → enforce a minimum time, flag such rounds, exclude them from clustering if they distort it.
- Judges don't run it → the video and screenshots must carry the story; ask organizers about a judge-only demo.
- Feature convergence with rivals → lead the video with setups, tells, counters and evidence replay.
- License breach by accident → ignore rules, pre-commit and CI guards, no hosting.
- JetBrains AI codes late or blocked by student license → Air with Claude subscription still covers the requirement.

## 14. Decisions that were my calls

Product name; Category 1 framing around setups and tells; Python + DuckDB + local API + React/TypeScript/Canvas; local-only judge build; MIT license; contact (damage/kill) as the only in-round witness; vertical slice on FlyQuest Red / Haven; minimum support 5 rounds; series-level resampling for intervals; templated text instead of any LLM; PyCharm as the single IDE; ElevenLabs voiceover; callouts file committed as our annotation; cut order (section 12); Air-session rule covering spawned subagents.

## 15. Left to the builder

Exact opening and later snapshot times; attempt thresholds and approach-zone definitions; economy thresholds; zone count and partition method; clustering algorithm and thresholds; forward/passive rule; throw-distance fitting details; ability taxonomy contents; callout names per map; component library and art direction (via `ritesh-design`); library versions (via `dependency-auditor`).
