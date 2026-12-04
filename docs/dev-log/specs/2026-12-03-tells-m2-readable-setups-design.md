# Tells M2 part 1: readable setups for every team and map (design)

Parent spec: `docs/dev-log/specs/2026-12-02-tells-design.md` (sections 7.1, 7.2 and 12 still hold; this doc narrows them for M2 part 1). Evidence: `docs/dev-log/tests/two-minute-test-1.md`.

## 1. Intent and why

Two-minute test #1 ran with three proxy testers. All three answered "they have no default" and could not build a plan, for four reasons:

- **Coverage.** The setups list covers too little of what the team does. On FlyQuest Red / Haven, 6 setups hold 23 of 112 eligible rounds, and the top one is 5%. Across all 191 team-maps with at least 60 defense rounds, fine setups cover a median of 24% of eligible rounds.
- **No baseline.** "Won 6 of 6" and "0 of 4" cannot be judged without the team's own win rate on the map.
- **No reason why.** Nothing says how this team's defense loses.
- **Hard reading.** Share wording reads like a win rate, 141 vs 112 rounds is unexplained, the layout jumps when a setup is picked, and labels overlap.

M2 part 1 makes the setups screen answer "what will they show us on defense here, and how has it lost" within two minutes, for any team and any map.

M2 order, agreed 2026-12-03: (1) this doc, (2) Operator profiler, (3) utility heatmaps, (4) app shell (Match Prep home, Map Room tabs). Each part gets its own design doc.

## 2. Goals, non-goals, anti-goals

Goals
- Formation-first setups: every formation with at least 3 eligible rounds is listed. Fine setups appear as variants inside their formation, and only if they are stable.
- A baseline for every win line: the team's defense round win rate on the map.
- "How it lost" for every formation: what attackers did in the rounds this formation lost.
- Reactions (parent spec 7.2) for every formation, using site areas.
- A one-sentence headline per team and map.
- Every team and every map with at least 10 games in the cache.
- The test #1 reading fixes listed in section 6.

Non-goals (later parts or milestones)
- Attack side: executes, attempts and league-wide counters stay in M3.
- Named callout zones such as "A Main". Part 1 uses site areas only (A, B, C, Mid). Zones come with utility heatmaps (part 3).
- Sentinel utility inside the clustering distance. It needs landing estimates from part 3; until then the distance uses positions only.
- Tabs, Match Prep home and the date-range filter: part 4.
- Cleaning up duplicate team names in the source data (e.g. two spellings of one organisation). Teams stay keyed by their data id.

Anti-goals
- A "how it lost" line that reads as a recommendation. It is description, and it shows players alive at the plant, so a 5v3 plant is never presented as a beaten setup.
- A percentage that can be mistaken for a win rate.
- Any summary or description from a language model. Every sentence is a template over counted facts.
- Any number shown without its rounds and series behind it (parent spec, "Evidence and honesty").

## 3. Approaches considered

| | Approach | Coverage (median, 191 team-maps) | Trade-off |
|---|---|---|---|
| **A (chosen)** | Formation first (opening head-count per site area), fine setups nested as stable variants | ~69% of eligible rounds in formations with ≥5 rounds and ≥2 games; more at the ≥3-round listing floor | Two levels to show; matches the parent spec's two-level design and its fallback rule |
| B | Loosen the one-level clustering (larger threshold, softer site boundaries) | Rises, but formation splits still fragment it | Setups blur together; cannot reach A's coverage without merging different plans |
| C | Coarse stack labels only ("C-heavy", "balanced") | Near 100% | Too vague to brief players on; parent spec keeps it only as a last resort |

The user left the method to the builder ("okey continue" after the options), so A is my call.

## 4. Analysis

### 4.1 Formations

- Formation = the existing `formation()` label: defenders per nearest site within `SITE_RADIUS`, else Mid, read at the opening snapshot. Unchanged.
- A formation is listed when it has at least 3 eligible rounds (parent spec minimum). Smaller formations are pooled into one "Other formations" line that shows its round count and can be expanded to list them.
- A formation is marked **Thin evidence** when it has fewer than 5 rounds or all its rounds come from one series. One-series formations use words instead of a percentage ("seen 4 times vs Team X, one match"), as in M1.
- Formation medoid: the member round with the smallest total `matched_distance` to the other members (the same rule M1 uses for setups). The maps draw it, with every member round as ghosts.
- Early-contact rounds stay out of formations, as in M1. They count in the baseline and in the headline's round total.

### 4.2 Variants (fine setups)

- Inside each formation, cluster exactly as M1 does today (`cluster_setups` logic, `CLUSTER_THRESHOLD`, minimum 3 rounds).
- **Stability (parent spec 12):** resample the formation's series with replacement and recluster the distinct rounds of the drawn series. A series drawn twice adds its rounds once, and only distinct rounds count toward the 3-round minimum. For each variant, take the variant's rounds that were drawn. Score them by their best Jaccard overlap with any cluster in the resample, comparing only those drawn rounds. Skip a resample that draws fewer than 2 of the variant's rounds. A variant is stable when at least half the resamples are usable and its mean Jaccard over the usable ones is at least 0.6. Unstable variants are dropped, and their rounds stay in the formation. Builder's call: number of resamples (enough for a stable mean within the latency budget) and the seed (fixed, so results reproduce).
- A variant needs rounds from at least 2 series. A one-series variant is never shown: resampling one series cannot test it.
- A formation with no stable variant shows no variant list.

### 4.3 Baseline and win lines

- Baseline = the team's defense round win rate on this map over all defense rounds, including early-contact ones, with a whole-series resampling interval.
- Every formation and variant shows "Won k of n" next to "team: p% on defense here". Rounds with an unknown winner are left out of both, with "k of d decided", as in M1.

### 4.4 How it lost

For the rounds a formation lost:
- Count the plants by site and give the median plant time.
- Give players alive on each side at the plant moment (e.g. "5v4").
- Count rounds lost without a plant (all defenders dead, or time).
- Each count links to its rounds (it filters the rounds table).
- Template: "Lost 5: planted C ×3 (median 52 s; 5v5, 5v4, 4v4), A ×1 (4v3), no plant ×1."
- Shown for variants too, when the variant has at least 1 loss.

### 4.5 Reactions (site areas)

- Subject: a player, by player id, shown with name and agent. The opening area is the player's site area at the opening snapshot. The later area is the player's site area at the later snapshot (`LATER_T`). Both use `formation()` areas: a site within `SITE_RADIUS`, else Mid. The player must be alive at both.
- Condition: the **side** of the first contact between the snapshots, or "no contact".
  - The `contacts` table has no position, so the contact is placed at the interpolated position, at contact time, of the subject team's player in it. That player is the victim when a defender is hit, or the actor when a defender deals the damage.
  - The side is the nearest site to that position, with no radius limit, so a fight in A Main reads as "A-side contact".
  - Contact is never labelled "Mid". Mid stays a player area only, and the copy says "A-side contact", never "contact on A".
- A reaction finding = a player whose later area differs from their opening area under one contact side. Report it with that side's count, the no-contact count, and series.
- Template: "On A-side contact before 25 s, <player> (Omen, Mid) moves to A: 4 of 5 rounds, 3 series. Without contact: 1 of 6."
- Show a finding only if it has at least 3 rounds and 2 series under the condition, and its move rate under contact exceeds the no-contact rate.
- **Amended after final review:** a finding also needs a no-contact base of at least 3 rounds, and its move rate under contact must beat the base's by a one-sided Fisher exact test (`alternative="greater"`) at p < 0.10 on [[moved, rounds - moved], [base_moved, base_rounds - base_moved]]. The example above (4 of 5 against 1 of 6, p = 0.067) passes; 3 of 5 against 2 of 6 (p about 0.28) does not. Why: comparing point estimates alone passed 37% to 51% of cells in a null check, and 83% when there was no base.
- **Circular condition (amended after final review):** for player P, a round where P is the team player at the first contact (hit or hitting) counts nowhere for P, because P's own fight cannot be a cause of P's later move. It still counts for the other players.
- **Pooling:** formations are too small for these floors (the largest on FlyQuest Red / Haven has 12 rounds). So reactions pool every eligible round of the team and map, keyed by player and opening area. Under the selected formation, the Reactions section lists the findings whose player and opening area occur in that formation; each finding links to its rounds. The section also says it is counted over every round of this team on this map ("Counted over every round of this team on this map; listed for players whose opening spot occurs in this formation.").
- The builder reports how many team-maps have at least one finding. If most have none, record that in the ledger; do not lower the floors.

### 4.6 Headline

One template sentence per team, map and side:

> "On Haven, FlyQuest Red won 52% of 141 defense rounds (12 series). Most common opening: 1 A · 1 B · 2 C · 1 Mid (11%). Operator in 85% of defense rounds. 29 rounds had contact before the opening snapshot: they count in the win rate, not in setups."

The values here are examples; real ones come from the data.

### 4.7 Economy words

The rounds table shows an economy bucket word (pistol, eco, half, full) instead of the raw loadout value. Pistol rounds are rounds 1 and 13; the other thresholds are the builder's call. Document them in `params.py` next to the other tunables.

### 4.8 Every team and map

- Maps: every map with at least 10 games in the cache (Summit has 3 today and is excluded). The map list stays per team, as it is now.
- Teams: no filter. `/api/teams` keeps listing every team. A team with too few rounds on a map gets the existing empty states ("Not enough defensive rounds", "No recurring setup yet").
- Site letters: `callouts.json` has entries only for Haven and Lotus. Add an entry, with sites and `flip`, for every other listed map. Check each map's letters by rendering its silhouette and comparing with public knowledge of where each site sits relative to the spawns. This is our own annotation: no artwork, no data. A map whose letters are not yet checked is still listed, with a visible "site letters unverified" note.
- Latency: setups for one team and map, including stability resampling, must answer in under 2 s on this machine for the largest team-map (measure p95 over the 10 largest). Cached per team and map, as now. Builder's call whether to precompute instead.

## 5. API

`GET /api/setups?team_id=&map=` keeps its path. Its body changes shape:

- `headline` facts: baseline (k, n, interval, series), defense rounds, early-contact count, most common formation and its share, Op rate. The UI renders the sentence from these.
- `formations[]`: `formation`, `members`, `share` + `interval`, `wins`, `thin`, `one_series`, `op_share`, `medoid`, `opening`, `later`, `how_lost` (plants by site with times and alive counts, no-plant count, round keys), `reactions[]`, `variants[]`.
- `variants[]`: the M1 setup fields plus `stability` (mean Jaccard) and `how_lost`.
- `other_formations`: count and list of `{formation, rounds}`.
- `site_letters_verified: bool`.

The exact field names are the builder's call. The TS types in `web/src/api.ts` change in the same task.

## 6. UI (theme from the redesign spec unchanged)

- **Headline** above the setups list: the template sentence. Explaining early-contact rounds there replaces the bare "141 vs 112".
- **Formation cards** replace setup cards, in the same chamfered style:
  - Title: the formation, plus "at the opening (≈6 s)" in the first card's subtitle.
  - "How often": "12 of 112 rounds", a share numeral and "likely 6–17%". The word "range" is replaced.
  - Win line against the baseline.
  - Operator line.
  - "How it lost" line.
  - Thin-evidence badge where it applies.
  - Variants appear as a short nested list inside the selected card. Selecting a variant redraws the maps with that variant.
- **Agent chips:** drop them from cards when every card has the same five agents. Show the team's comp once in the headline. Show a chip row only on a card whose agents differ from that comp.
- **Reactions:** a section under the map panels for the selected formation, each finding with a link to its rounds.
- **No layout jump:** selecting a card or variant must not scroll the page or move the selected card. At 1280×800, 1440×900 and 1920×1080, the map panels stay in view after a selection. Find and fix the cause; do not mask it.
- **Labels:** agent tags never overlap site letters or each other. Move the tag; never hide it.
- **Legend:** directly under the map panels, not at the bottom of the page.
- **Rounds table:** an economy word column; filtering from "how it lost" and reaction links, with a visible "Showing 3 of 12, clear filter" control.

## 7. Validation (done means all of these)

- The project's checks pass: `uv run ruff check . && uv run pytest -q && npm --prefix web run check`, and `scripts/check-no-data.sh --all`.
- Coverage: across team-maps with at least 60 defense rounds, the median share of eligible rounds inside listed formations is at least 60% (this doc measured 69% with a stricter floor). Report the measured number.
- Stability: report how many M1 setups survive the Jaccard ≥ 0.6 rule across all team-maps.
- Latency: p95 under 2 s, as in 4.8.
- Re-run the proxy two-minute test from `docs/dev-log/tests/two-minute-test-1.md` with the same three roles and screens:
  - Testers A and B use FlyQuest Red / Haven, so the results compare with test #1.
  - Tester C uses the team and map with the most defense rounds among 2-site maps whose site letters are verified.
  - Pass: every tester's answer names a formation with its share and one "how it lost" fact, and no tester reports the layout jump or the share wording as confusing.
  - Record it as a dated section in the same file.

## 8. Constraints carried from the parent spec and repo

- Licensed data never leaves the machine and is never committed. Screenshots go only to the scratchpad.
- Pinned exact versions. No new runtime dependency is expected; if one is needed, run the dependency audit first.
- Copy: no reference project names, no AI attribution.
- Theme: `docs/dev-log/specs/2026-12-03-tells-ui-redesign.md` tokens, fonts, shapes and motion budget.
- Keyboard order, accessible names and URL state rules from M1. The URL gains `formation` and `variant` (replacing `setup`). Old `setup=` links fall back to their formation.

## 9. Calls I made (check these)

- Formation listing floor 3 rounds; thin under 5 rounds or one series.
- Variant stability: mean Jaccard ≥ 0.6 on drawn rounds, half the resamples usable, at least 2 series per variant.
- Baseline includes early-contact rounds.
- Reactions are pooled per team and map, keyed by player and opening area. The contact side is the nearest site to the subject-team player in the contact, and contact is never labelled Mid.
- Maps need at least 10 games. Teams are not filtered.
- Re-run test: A and B on FlyQuest Red / Haven, C on the largest verified 2-site team-map.
- Latency budget 2 s p95.
- "How it lost" is in part 1 (agreed); league-wide counters stay in M3.

## 10. Left to the builder

- Field names, module split, and whether to precompute.
- Economy thresholds other than pistol.
- Resample count and seed.
- How the formation list and nested variants look within the redesign theme.
- Callouts check method per map, as long as it is documented in the commit.
