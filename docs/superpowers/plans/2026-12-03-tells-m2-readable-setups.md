# Tells M2 part 1: readable setups — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Formation-first defensive setups with baseline win rates, "how it lost", pooled reactions and a headline, for every team and every map with at least 10 games, plus the reading fixes from two-minute test #1.

**Architecture:** Analysis stays in pure functions under `src/tells/analysis/`:
- `setups.py`: formations, variants and stability.
- `outcomes.py` (new): economy, baseline and how it lost.
- `reactions.py` (new): pooled reactions.

`src/tells/api/app.py` assembles one `/api/setups` body per team and map, cached as today. The web app replaces setup cards with formation cards (variants nested), adds a headline and a reactions section, and fixes layout and labels in the existing redesign theme.

**Tech Stack:**
- Python 3.14 via uv: DuckDB, NumPy, SciPy, FastAPI; pytest and ruff.
- React 19, Vite, TypeScript, Vitest, Biome.
- No new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-03-tells-m2-readable-setups-design.md`. Parent spec: `docs/superpowers/specs/2026-12-02-tells-design.md`. Theme: `docs/superpowers/specs/2026-12-03-tells-ui-redesign.md`. Test evidence: `docs/tests/two-minute-test-1.md`.

## Global Constraints

- Gate for every task: `uv run ruff check . && uv run pytest -q && npm --prefix web run check` passes, plus `scripts/check-no-data.sh --all`.
- Licensed data (`../stl-hackathon-2026-grid-starter`, `.cache/*.duckdb`) never leaves the machine, is never committed, and is never printed in bulk.
  - Screenshots and renders go only under `/private/tmp/claude-501/-Users-ritesh-code-tells/2a2fba0f-5dd8-498d-a03a-3b92eaa01ad0/scratchpad/`.
  - Never send data or data screenshots to any external tool or service.
- No new runtime or dev dependency.
- No reference-project names, and no AI or Claude attribution, in code, comments, docs or commits. No `Co-Authored-By` lines.
- Every sentence shown to the user is a template over counted facts. No language-model text.
- Every number is shown with its rounds and series (parent spec, "Evidence and honesty").
- Theme: tokens, fonts, chamfer shapes and the motion budget from the redesign spec.
  - New UI uses existing tokens only.
  - Red text only at 24 px and up, or 19 px bold and up.
  - Player colours never colour text.
- Keyboard order follows DOM order. Every control has an accessible name. Focus is visible (an inset ring on clipped shapes).
- Before grepping, run `graphify query "<question>"` (the code graph is in `graphify-out/`). Run `graphify update .` after your commit.
- Commit on branch `m2-readable-setups`, one or more commits per task, in conventional-commit style. Never push.

## Review Focus

1. **No formation reaches 3 rounds.** Every eligible round sits in formations of 1–2 rounds. The API returns `formations: []`, the pooled list in `other_formations`, and reason "No recurring setup yet". The UI shows that empty state with the other-formations list; it does not crash or show a blank panel. *(Tests: Task 4, Task 6.)*
2. **Contact with no position.** The round had contact between the snapshots, but the subject-team player in it has no position sample. That round counts in neither the contact-side condition nor the "no contact" baseline. *(Test: Task 3.)*
3. **Rounds with an unknown winner.** They are not losses. `how_lost` only reads rounds with `won is False`. Win lines show "k of d decided" when any member has `won === null`. *(Tests: Task 2, Task 6.)*
4. **Plant with a NaN position.** It counts as a plant with site `null` ("site unknown"), never as "no plant", and never crashes `nearest_site`. *(Test: Task 2.)*
5. **Old links.** `?setup=<formation>#<n>` from M1 opens that formation, and that variant if it still exists. A `setup` or `formation` value that matches nothing selects nothing and does not throw. *(Test: Task 6.)*

---

### Task 1: Formations, variants and stability

**Files:**
- Modify: `src/tells/analysis/params.py`
- Modify: `src/tells/analysis/setups.py`
- Test: `tests/test_setups.py`

**Interfaces:**
- Produces (all in `tells.analysis.setups`):
  - `site_area(x: float, y: float, sites: list[dict]) -> str`: the label of the nearest site within `SITE_RADIUS`, else `"Mid"`.
  - `nearest_site(x: float, y: float, sites: list[dict]) -> str | None`: the nearest site label with no radius; `None` if `x` or `y` is not finite or `sites` is empty.
  - `formation(opening, sites) -> str`: output unchanged; rewritten on top of `site_area`.
  - `@dataclass Setup`: gains `stability: float | None = None`.
  - `@dataclass Formation(formation: str, members: list[RoundSnapshots], medoid: RoundSnapshots, variants: list[Setup])`.
  - `group_formations(rounds: list[RoundSnapshots], sites: list[dict], series: dict[tuple[str, int], str]) -> tuple[list[Formation], list[tuple[str, list[RoundSnapshots]]]]`. It returns the listed formations (size descending, then label) and the other formations as `(label, members)` (size descending). Early-contact rounds are in neither.
  - `stability(d: np.ndarray, series_ids: list[str], clusters: list[list[int]], n_boot: int = STABILITY_N, seed: int = STABILITY_SEED, labels: Callable[[np.ndarray], np.ndarray] = _labels) -> list[float | None]`: one mean Jaccard per cluster, or `None` when fewer than `STABILITY_MIN_USABLE` of the resamples are usable.
  - `params.py` gains: `FORMATION_MIN_ROUNDS = 3`, `THIN_ROUNDS = 5`, `STABILITY_N = 200`, `STABILITY_SEED = 11`, `STABILITY_MIN_JACCARD = 0.6`, `STABILITY_MIN_USABLE = 0.5`, `VARIANT_MIN_SERIES = 2`.
  - Each new constant gets a one-line comment that cites the spec section.
  - `STABILITY_N` may be lowered in Task 8 if latency needs it.

Algorithm (spec 4.1–4.2):
- Group the eligible rounds by `formation()`. Groups below `FORMATION_MIN_ROUNDS` go to "other".
- For each listed group:
  - Build the pairwise `matched_distance` matrix once.
  - The medoid is the member with the minimum row sum (ties by `(game_id, round_no)`).
  - Variants come from today's clustering (average linkage at `CLUSTER_THRESHOLD`, size at least `MIN_SETUP_ROUNDS`, the existing medoid rule).
  - Keep a variant only if it has at least `VARIANT_MIN_SERIES` distinct series and its `stability` is not `None` and at least `STABILITY_MIN_JACCARD`.
  - Variant ids stay `f"{formation}#{rank}"`, ranked by size within the formation.
- `stability()` per resample:
  1. Draw the series with replacement and take the distinct rounds of the drawn series.
  2. Call `labels(d[sub][:, sub])` (default `_labels`: average linkage, `fcluster` at `CLUSTER_THRESHOLD`, no size filter).
  3. For each cluster, take its drawn rounds. With fewer than 2, the resample is unusable for that cluster. Otherwise score the best Jaccard between those drawn rounds and any resample cluster, both restricted to the drawn rounds.
- Keep `cluster_setups` working for now; Task 4 removes it.

- [ ] **Step 1: Write the failing tests** in `tests/test_setups.py`. Reuse the file's existing round builders.

```python
def test_site_area_is_mid_beyond_radius(): ...      # point 2001 from the only site -> "Mid"; 1999 -> that site
def test_nearest_site_ignores_radius(): ...         # 9000 from A, 9500 from B -> "A"
def test_nearest_site_nan_is_none(): ...            # nearest_site(float("nan"), 0, sites) is None
def test_group_formations_floor_and_other(): ...    # 4 rounds of F1, 3 of F2, 2 of F3 -> [F1(4), F2(3)]; other == [(F3, 2 rounds)]
def test_group_formations_skips_early_contact(): ...# early-contact rounds appear in neither list
def test_formation_medoid_min_total_distance(): ... # the medoid is the central round of 3 collinear rounds
def test_variants_need_two_series(): ...            # a tight 3-round cluster, all one series -> formation.variants == []
def test_separated_variants_are_stable(): ...       # two far-apart 3-round clusters over 3 series each -> 2 variants, stability >= 0.99
def test_stability_low_when_cluster_needs_every_series(): ...
    # fake labels(): one cluster only when all 4 series are drawn, else singletons -> stability([...])[0] < 0.6
def test_stability_none_when_rarely_usable(): ...   # a cluster whose rounds all sit in 1 of 10 series -> None
```

- [ ] **Step 2: Run them and confirm they fail.** Run `uv run pytest tests/test_setups.py -q`. Expected: FAIL (names not defined).
- [ ] **Step 3: Implement** the interfaces above in `setups.py` and `params.py`.
- [ ] **Step 4: Run the gate.** Expected: PASS. The existing `formation` and `cluster_setups` tests still pass unchanged.
- [ ] **Step 5: Commit** with message `feat: formation-first setups with stable variants`.

### Task 2: Economy, baseline and "how it lost"

**Files:**
- Create: `src/tells/analysis/outcomes.py`
- Modify: `src/tells/analysis/params.py`
- Test: `tests/test_outcomes.py`

**Interfaces:**
- Consumes: `nearest_site` (Task 1), `series_interval` (`tells.analysis.evidence`), `alive_at` (`tells.analysis.snapshots`).
- Produces (all in `tells.analysis.outcomes`):
  - `economy_bucket(round_no: int, loadout_value: float | None) -> str | None`: `"pistol"` if `round_no in PISTOL_ROUNDS`; else `"eco"` below `ECO_MAX`, `"half"` below `HALF_MAX`, else `"full"`; `None` when the value is missing or not finite.
  - `params.py` gains `PISTOL_ROUNDS = (1, 13)`, `ECO_MAX = 10_000`, `HALF_MAX = 20_000`, with a comment that the cache's non-pistol team loadouts have p10 9,750 and p30 20,500.
  - `baseline(won: list[bool | None], series_ids: list[str]) -> dict`: returns `{"won": k, "decided": d, "rate": k/d or None, "interval": [lo, hi] or None, "series": distinct series}`. The interval comes from `series_interval` over the decided rounds only; it is `None` when `d == 0`.
  - `@dataclass LostRound(game_id: str, round_no: int, plant: tuple[float, float, float] | None, attackers_alive: int | None, defenders_alive: int | None)`. `plant` is `(t, x, y)`; `x` and `y` may be NaN.
  - `lost_round_facts(con, team_id: str, map_name: str, keys: list[tuple[str, int]]) -> list[LostRound]`: the first plant per round, and players alive on each side at the plant time (from `life`, sides from `round_teams` and `players`).
  - `how_lost(rounds: list[LostRound], sites: list[dict]) -> dict`:

```python
{"lost": n,
 "plants": [{"site": "C" | None, "count": k, "median_t": float, "alive": ["5v4", ...], "rounds": [[game_id, round_no], ...]}],
 "no_plant": {"count": k, "rounds": [[game_id, round_no], ...]}}
```

  - `plants` is sorted by count descending, then site, with `None` last.
  - `alive` strings are `f"{attackers}v{defenders}"`, or `"?"` when either is unknown.

- [ ] **Step 1: Write the failing tests** in `tests/test_outcomes.py`.

```python
def test_economy_buckets(): ...        # (1, 3000)->"pistol", (13, 30000)->"pistol", (2, 9999)->"eco", (2, 10000)->"half", (2, 20000)->"full", (2, None)->None, (2, nan)->None
def test_baseline_ignores_undecided(): ...  # won=[True, False, None, True], 2 series -> won 2, decided 3, rate 2/3, series 2
def test_baseline_no_decided(): ...    # all None -> rate None, interval None
def test_how_lost_groups_by_site(): ...# 3 plants near C (t 40, 52, 60), 1 near A, 1 no plant -> plants[0] == {"site": "C", "count": 3, "median_t": 52.0, ...}; no_plant.count == 1
def test_how_lost_nan_plant_is_site_unknown(): ...  # plant (50, nan, nan) -> {"site": None, "count": 1}; no_plant.count == 0
def test_how_lost_alive_strings(): ... # attackers 5, defenders 4 -> "5v4"; None -> "?"
```

  Also add `test_lost_round_facts_reads_plants_and_alive` to `tests/test_outcomes.py`, using the session fixture `fixture_db` from `tests/conftest.py`. It reads the synth round that has a plant (`tests/fixtures/synth.py`, the `"plant"` event) and asserts that the plant `t` equals the synth plant time and that both alive counts are integers between 0 and 5.
- [ ] **Step 2: Run them and confirm they fail.**
- [ ] **Step 3: Implement** `outcomes.py`.
- [ ] **Step 4: Run the gate.** Expected: PASS.
- [ ] **Step 5: Commit** with message `feat: economy words, win baseline and how a formation lost`.

### Task 3: Contact side and pooled reactions

**Files:**
- Modify: `src/tells/analysis/snapshots.py`
- Create: `src/tells/analysis/reactions.py`
- Modify: `src/tells/analysis/params.py`
- Test: `tests/test_snapshots.py`, `tests/test_reactions.py`

**Interfaces:**
- Consumes: `site_area`, `nearest_site` (Task 1).
- Produces:
  - `RoundSnapshots` gains a last field, `contact_xy: tuple[float, float] | None = None`. It is the interpolated position, at contact time, of the subject-team player in the first contact with `opening_t < t <= LATER_T`. That player is the `target_id` if the target is a team player, else the `actor_id`. The field is `None` when there is no such contact, or when that player has no samples.
  - `params.py` gains `REACTION_MIN_ROUNDS = 3` and `REACTION_MIN_SERIES = 2`.
  - `@dataclass Reaction(player_id: str, from_area: str, to_area: str, side: str, moved: int, rounds: int, series: int, base_moved: int, base_rounds: int, round_keys: list[tuple[str, int]])`. `round_keys` are the moved rounds.
  - `find_reactions(rounds: list[RoundSnapshots], sites: list[dict], series: dict[tuple[str, int], str]) -> list[Reaction]`.

Algorithm (spec 4.5):
- **Eligible:** not `early_contact`, and `later` is non-empty.
- **Side per round:**
  - `nearest_site(*contact_xy)` when `contact_xy` is set.
  - `"none"` when `contact_between` is False.
  - Otherwise the round is skipped: it had contact, but the contact's place is unknown.
- **Per player present in both snapshots:** `from_area = site_area(opening)`, `to_area = site_area(later)`.
- **Group** by `(player_id, from_area, side)`. For each side other than `"none"` and each `to_area != from_area`:
  - `moved`: the rounds that went to `to_area`.
  - `rounds`: the group size.
  - `series`: the distinct series among the moved rounds.
  - `base_rounds`: the rounds in the matching `"none"` group (0 if there is none).
  - `base_moved`: the rounds in that group that went to `to_area`.
- **Keep** a finding when `moved >= REACTION_MIN_ROUNDS`, `series >= REACTION_MIN_SERIES`, and `moved/rounds > base_moved/base_rounds`. Treat the base rate as 0 when `base_rounds == 0`.
- **Sort** by `moved/rounds` descending, then by `moved` descending.

- [ ] **Step 1: Write the failing tests.**

```python
# tests/test_snapshots.py (fixture DB)
def test_contact_xy_is_team_player_position(): ...  # first between-contact's team player position; None when no contact

# tests/test_reactions.py (synthetic RoundSnapshots)
def test_reaction_found_over_baseline(): ...       # Mid player moves to A in 4 of 5 A-side rounds over 3 series; 1 of 6 no-contact -> one Reaction(moved=4, rounds=5, series=3, base_moved=1, base_rounds=6)
def test_reaction_below_floors_dropped(): ...      # 2 moved rounds -> []; 3 moved rounds in 1 series -> []
def test_reaction_not_above_baseline_dropped(): ...# moves 3/5 with contact, 4/5 without -> []
def test_contact_without_position_counts_nowhere(): ...  # contact_between=True, contact_xy=None -> in neither rounds nor base_rounds
def test_round_without_later_skipped(): ...        # later == [] -> not counted
def test_contact_side_uses_nearest_site_not_mid(): ...   # contact 3000 from A, 6000 from B -> side "A" even though site_area would be "Mid"
```

- [ ] **Step 2: Run them and confirm they fail.**
- [ ] **Step 3: Implement.** Extend the contacts query in `snapshots_for` to select `actor_id` and `target_id`. Team players are the `samples` keys for that round, so no new query is needed. Use `position_at` for the position.
- [ ] **Step 4: Run the gate.** Expected: PASS. Existing snapshot tests pass unchanged.
- [ ] **Step 5: Commit** with message `feat: contact side per round and pooled reactions`.

### Task 4: `/api/setups` body for formations

**Files:**
- Modify: `src/tells/api/app.py`
- Modify: `src/tells/analysis/setups.py` (delete `cluster_setups` once nothing calls it)
- Test: `tests/test_api.py`, `tests/test_setups.py` (drop the `cluster_setups` tests and keep their assertions, moved onto `group_formations`)

**Interfaces:**
- Consumes: Tasks 1–3.
- Produces the `GET /api/setups?team_id=&map=` body (JSON, NaN becomes null via `_finite`):

```text
team, map, defense_rounds, series, excluded_early_contact, eligible_rounds, reason (str|null)
baseline: {won, decided, rate, interval, series}          # all defense rounds, early contact included
op_rate: float|null                                     # share of defense rounds with any Operator
comp: [agent, ...]                                      # most common sorted 5-agent lineup over eligible rounds
formations: [{
  formation, rounds, series, opponents, share, interval, evidence, thin, one_series,
  wins, decided, medoid: {game_id, round_no}, opening: Stand[], later: Stand[],
  op_share, contact_between_share, agents: [agent, ...] (medoid lineup, sorted),
  members: RoundRef[] (+ "economy": str|null), how_lost: {...Task 2},
  reactions: [{player_id, name, agent, from, to, side, moved, rounds, series, base_moved, base_rounds, round_keys: [[game_id, round_no]]}],
  variants: [{setup_id, rounds, series, opponents, share, interval, evidence, wins, decided, medoid, opening, later,
              op_share, stability, members, how_lost}]
}]
other_formations: [{formation, rounds}]
```

Field rules:
- `share` and `interval` are over `eligible_rounds` for formations and variants alike (series resampling as in M1).
- `thin = rounds < THIN_ROUNDS or series == 1`. `one_series = series == 1`.
- `evidence` uses the existing `evidence_text`.
- Reactions:
  - `find_reactions` runs once on all eligible rounds of the team and map.
  - Each formation lists the findings whose `(player_id, from_area)` occurs in at least one of its member rounds' openings.
  - `name` and `agent` come from the player's most recent game in the member rounds.
- `reason`:
  - `"Not enough defensive rounds"` when `eligible_rounds < FORMATION_MIN_ROUNDS`.
  - `"No recurring setup yet"` when `formations` is empty.
  - `null` otherwise.
- `create_app(db_path, static_dir=None, map_min_games: int = MAP_MIN_GAMES)`. Task 5 uses `map_min_games`; this task only adds the parameter and the `MAP_MIN_GAMES = 10` constant.

- [ ] **Step 1: Write the failing tests** in `tests/test_api.py`, against the synth fixture.

```python
def test_setups_formations_partition_eligible(): ...  # sum(f["rounds"]) + sum(o["rounds"]) == body["eligible_rounds"]
def test_setups_baseline_counts_all_defense_rounds(): ...  # baseline["decided"] <= body["defense_rounds"]; rate == won/decided
def test_setups_members_have_economy_words(): ...     # every member["economy"] in {"pistol", "eco", "half", "full", None}
def test_setups_how_lost_counts_only_losses(): ...    # how_lost["lost"] == sum(m["won"] is False for m in members)
def test_setups_thin_flag(): ...                      # thin == (rounds < 5 or series == 1)
def test_setups_no_recurring_formation_reason(): ...  # monkeypatch FORMATION_MIN_ROUNDS high -> formations == [], other_formations non-empty, reason == "No recurring setup yet"
def test_setups_reactions_scoped_to_formation(): ...  # every listed reaction's (player_id, from) occurs in that formation's member openings
```

- [ ] **Step 2: Run them and confirm they fail.**
- [ ] **Step 3: Implement.** `_setups` builds the body from `group_formations`, `baseline`, `how_lost(lost_round_facts(...))`, `find_reactions` and `economy_bucket`. Keep one cursor per call and the `lru_cache` per (team, map).
- [ ] **Step 4: Run the gate.** Expected: PASS. Web checks still pass, because `web/src/api.ts` is unchanged until Task 6.
- [ ] **Step 5: Commit** with message `feat: formation setups API with baseline, how it lost and reactions`.

### Task 5: Site letters for every map; maps need 10 games

**Files:**
- Modify: `src/tells/data/callouts.json`
- Modify: `src/tells/analysis/mapframe.py`
- Modify: `src/tells/api/app.py` (`/api/maps` only)
- Test: `tests/test_mapframe.py`, `tests/test_api.py`

**Interfaces:**
- Produces:
  - `MapFrame` gains `site_letters_verified: bool`, from `callouts.json` key `"verified"` (default `false`). `/api/mapframe/{map}` carries it.
  - `/api/maps?team_id=` lists only maps with at least `map_min_games` games across the whole cache. This is a call made by this plan: the flag lives on the map frame, not on the setups body.
- `callouts.json`:
  - Haven and Lotus gain `"verified": true` (checked in M1).
  - Add `split`, `ascent`, `pearl`, `sunset`, `bind`, `icebox`, `fracture`, `corrode`, `breeze` and `abyss`, each with `"sites": 2`, `"flip"` and `"verified"`.
  - Leave out `summit` (3 games).

Check method (spec 4.8):
- For each map, render its silhouette with site letters and both spawns to a PNG under the scratchpad (a throwaway script there, not committed).
- Set `flip` so the letters match public knowledge of where each site sits relative to the spawns.
- Set `"verified": true` only when you are sure. Otherwise set `false`, and the UI shows "site letters unverified".
- Put one line per map in the commit body, stating the evidence used (e.g. "ascent: A is the site nearer the attacker-side market long, flip=false").
- Never view or send these renders outside the machine.

- [ ] **Step 1: Write the failing tests.**

```python
def test_mapframe_carries_verified_flag(): ...   # fixture map with callouts {"verified": true} -> frame.site_letters_verified is True; unknown map entry -> False
def test_callouts_cover_listed_maps(): ...       # every key in callouts.json has "sites" in (2, 3), bool "flip", bool "verified"
def test_maps_endpoint_min_games(): ...          # create_app(..., map_min_games=10**6) -> /api/maps returns []; default fixture app (map_min_games=1) lists the fixture map
```

- [ ] **Step 2: Run them and confirm they fail.**
- [ ] **Step 3: Implement**, then do the per-map check and fill in `callouts.json`.
- [ ] **Step 4: Run the gate.** Expected: PASS.
- [ ] **Step 5: Commit** with message `feat: site letters for all maps and a 10-game map floor`, with the per-map evidence lines in the body.

### Task 6: Formation list, cards, headline and URL state (web)

**Files:**
- Modify: `web/src/api.ts`, `web/src/App.tsx`, `web/src/styles.css`
- Create: `web/src/setups/FormationCard.tsx`, `web/src/setups/FormationList.tsx`, `web/src/setups/Headline.tsx`
- Delete: `web/src/setups/SetupCard.tsx` and `web/src/setups/SetupList.tsx` once unused. Move `agentName` and `Empty` into the new files.
- Test: `web/src/setups/FormationCard.test.tsx`, `web/src/setups/Headline.test.tsx`, `web/src/App.test.tsx`

**Interfaces:**
- Consumes: the Task 4 body and the Task 5 `site_letters_verified`.
- Produces:
  - `api.ts` types: `Formation`, `Variant`, `HowLost`, `Reaction`, `Baseline`, and a new `SetupsResponse` shape matching Task 4.
  - `MapFrame` gains `site_letters_verified: boolean`.
  - `RoundRef` gains `economy: "pistol" | "eco" | "half" | "full" | null`.
  - App state: `{team, map, formation, variant, round}` in the URL (keys in that order).
  - `readUrl()` maps a legacy `setup=<label>#<n>` to `formation=<label>` and `variant=<label>#<n>`.
  - The selected drawing source is the selected variant if any, else the selected formation.
  - Exported for Task 7: `selectedRounds(f: Formation, v: Variant | null): RoundRef[]`, plus a `roundFilter` state of type `{label: string, keys: string[]} | null`, with setter `onFilter`, passed down to the rounds table.

Exact copy (spec 6):
- **Headline:** `On {Map}, {Team} won {rate}% of {defense_rounds} defense rounds ({series} series). Most common opening: {formation} ({share}%). Operator in {op}% of defense rounds. {excluded} rounds had contact before the opening snapshot: they count in the win rate, not in setups.`
  - Omit the last sentence when `excluded === 0`.
  - Use "Most common opening: none recurring yet" when `formations` is empty.
  - When every card shares `comp`, add the line `Comp: {agents joined by ", "}`.
- **Card how-often:** `{k} of {eligible} rounds` beside the share numeral, then `likely {lo}–{hi}%`.
  - One-series formations show the `evidence` words instead of a numeral and range (M1 rule).
- **Win line:** `Won {wins} of {rounds} · team {rate}% on defense here`.
  - Use `Won {wins} of {decided} decided` when any member's `won` is null.
- **Thin badge:** `Thin evidence`. A chamfered mono tag, `--text-dim` on `--surface-2`.
- **Operator line:** `Operator in {round(op_share × rounds)} of {rounds}`.
- **How it lost:** `Lost {lost}: planted {site} ×{count} (median {t} s; {alive joined ", "})`. Join the parts with `, `.
  - Write a null site as `site unknown`.
  - Add `no plant ×{n}` when `n` is non-zero.
  - Each part is a button that calls `onFilter` with that part's round keys.
  - Use `No losses` when `lost === 0`.
- **First card subtitle:** `Defenders per site at the opening snapshot`.
- **Agent chips:** show a card's chip row only when the card's `agents` differ from `comp`.
- **Variants:** a nested list inside the selected card only. Each entry shows:
  - its label (`Variant {n}`);
  - `{k} rounds`;
  - its win line;
  - its how-it-lost line when `how_lost.lost > 0` (spec 4.4).

  Selecting a variant sets `variant`. Selecting the formation again clears it.
- **Other formations:** after the list, a `<details>` with summary `Other formations ({total} rounds)`. It lists `{formation} · {rounds}`.

- [ ] **Step 1: Write the failing tests.**

```tsx
// Headline.test.tsx
it("renders the headline sentence from counts")        // exact string for a fixture body
it("omits the early-contact sentence when excluded is 0")
it("says none recurring yet with no formations")
// FormationCard.test.tsx
it("shows k of n rounds and the likely range, never the word range alone")
it("uses k of d decided when a member winner is unknown")
it("shows Thin evidence under 5 rounds or one series")
it("hides agent chips when agents equal comp, shows them when they differ")
it("how-it-lost parts are buttons that call onFilter with their round keys")
it("site unknown and no plant parts render")
// App.test.tsx
it("legacy ?setup=label#2 selects that formation and variant")
it("unknown formation in the URL selects nothing and renders the list")
it("no recurring formation shows the empty state and Other formations")
```

- [ ] **Step 2: Run them and confirm they fail.** Run `npm --prefix web run test -- --run`.
- [ ] **Step 3: Implement** in the existing theme. Reuse the chamfer, tab, numeral and whisker styles from the setup cards, and delete their dead CSS.
- [ ] **Step 4: Run the gate.** Expected: PASS.
- [ ] **Step 5: Commit** with message `feat: formation cards, headline and formation URL state`.

### Task 7: Map stage: reactions, legend, labels, rounds filter, no layout jump (web)

**Files:**
- Create: `web/src/setups/Reactions.tsx`
- Modify: `web/src/App.tsx`, `web/src/evidence/EvidenceList.tsx`, `web/src/map/MapCanvas.tsx`, `web/src/map/canvas.ts`, `web/src/styles.css`
- Test: `web/src/setups/Reactions.test.tsx`, `web/src/evidence/EvidenceList.test.tsx` (new), `web/src/map/canvas.test.ts`

**Interfaces:**
- Consumes: Task 6's `selectedRounds`, `roundFilter` and `onFilter`, and `MapFrame.site_letters_verified`.
- Produces: none for later tasks.

Behaviour and copy (spec 6):
- **Reactions** section, directly under the map panels (and the legend), titled with the `Tab` component: `Reactions`.
  - Subline: `Pooled over all formations of this team on this map.`
  - Each finding: `On {side}-side contact before 25 s, {name} ({agent}, {from}) moves to {to}: {moved} of {rounds} rounds, {series} series. Without contact: {base_moved} of {base_rounds}.`
  - Each finding is a button that calls `onFilter` with its round keys.
  - With no findings: `No reaction passes the floors (3 rounds, 2 series, above the no-contact rate).`
- **Legend:** moves to directly under the map panels, above Reactions.
- **Unverified letters:** when `site_letters_verified` is false, each map panel shows the tag `Site letters unverified` in mono `--text-dim`.
- **Rounds table:**
  - New column `Economy` with the word, or `—` when null.
  - With `roundFilter` set, show only those rounds, under the line `Showing {k} of {n} rounds · {label}`, followed by a `Clear filter` button.
  - Changing formation or variant clears the filter.
- **No overlap:**
  - In `canvas.ts`, place agent tags with a deterministic collision pass. Try the default offset first, then the other 3 quadrants. Keep the first one whose box overlaps no site-letter circle and no already placed tag.
  - If none is free, fall back to the default offset. Never skip a tag.
- **No layout jump:** selecting a card, variant or filter must not change `window.scrollY` or move the selected card's top by more than 1 px.
  - Find the cause first (superpowers:systematic-debugging): focus, `scrollIntoView`, height changes above the card, or the rounds table resizing the grid.
  - Fix the cause. Do not restore the scroll after the fact.
  - At ≥ 760 px the map panels stay in the viewport after a selection, at 1280×800, 1440×900 and 1920×1080.

- [ ] **Step 1: Write the failing tests.**

```tsx
// Reactions.test.tsx
it("renders the reaction sentence with counts")
it("each finding filters the rounds")
it("shows the floors line when there are no findings")
// EvidenceList.test.tsx
it("shows the economy word or a dash")
it("filters rows and shows Showing k of n with Clear filter")
// canvas.test.ts
it("placeTags moves a tag off a site letter and off another tag")
it("placeTags keeps every tag when no position is free")
```

  Export `placeTags(dots: {x: number, y: number, w: number, h: number}[], blocked: {x: number, y: number, r: number}[]): {x: number, y: number}[]` from `canvas.ts` so the test can call it.
- [ ] **Step 2: Run them and confirm they fail.**
- [ ] **Step 3: Implement.** For the layout jump:
  1. Build and serve: `npm --prefix web run build`, then `uv run tells serve --no-browser --port 8802`.
  2. Drive headless Chrome with the scratchpad CDP helper `.../scratchpad/test1/tb.mjs`. Run Chrome with `--remote-debugging-port=9335` and `--window-size` set to each size, and point it at port 8802.
  3. Prove that `scrollY` and the selected card's top are unchanged after clicking a second card, at all three sizes.
  4. Stop the server and Chrome afterwards. Keep screenshots in the scratchpad.
- [ ] **Step 4: Run the gate.** Expected: PASS.
- [ ] **Step 5: Commit** with message `feat: reactions, rounds filter and economy words; fix layout jump and tag overlap`.

### Task 8: Measurements

**Files:**
- Create: `scripts/measure_setups.py`. It prints aggregate numbers only: no team names, rounds or positions.
- Modify: `docs/tests/two-minute-test-1.md` (a new dated "M2 part 1 measurements" section), and `src/tells/analysis/params.py` only if latency forces a lower `STABILITY_N`.

**Interfaces:**
- Consumes: the API body via `create_app` and FastAPI's `TestClient`, or the analysis functions directly against the real cache, read-only.

The script reports, over team-maps with at least 60 defense rounds on maps that pass the 10-game floor:
- the median, p25 and p75 share of eligible rounds inside listed formations (pass: median ≥ 0.60);
- the share of M1 setups (today's clustering, before stability) that survive as variants;
- the share of team-maps with at least one reaction finding;
- p95 cold latency of `/api/setups` over the 10 largest team-maps (pass: under 2 s; lower `STABILITY_N` if needed, and say so).

- [ ] **Step 1:** Write the script. Its self-check asserts that each reported share is in [0, 1] and that latency is positive.
- [ ] **Step 2:** Run `uv run python scripts/measure_setups.py`. Expected: the four numbers print, and coverage and latency pass.
- [ ] **Step 3:** Record the numbers in the test doc's new section. If coverage or latency fails, stop and report it; do not tune the floors in the spec.
- [ ] **Step 4:** Run the gate, then commit with message `test: measure formation coverage, variant survival, reactions and latency`.

### After Task 8: proxy re-test (controller, not an implementer)

Re-run the proxy two-minute test from `docs/tests/two-minute-test-1.md`, with the same brief and tool (`scratchpad/test1/brief.md`, `tb.mjs`):
- Testers A and B use FlyQuest Red / Haven.
- Tester C uses the team and map with the most defense rounds among 2-site maps where `site_letters_verified` is true.

Pass (spec 7): every answer names a formation with its share and one "how it lost" fact, and nobody reports the layout jump or the share wording. Record the results as a dated section in the test doc, then commit.

### Task 9: Re-test fixes (web)

Added after the proxy re-test (`docs/tests/two-minute-test-1.md`, "Proxy re-test after M2 part 1"). Spec 7 requires that no tester finds the share wording confusing; that criterion failed, and the other items below were reported by two or three testers.

**Files:**
- Modify: `web/src/setups/FormationCard.tsx`, `web/src/setups/FormationList.tsx`, `web/src/evidence/EvidenceList.tsx`, `web/src/App.tsx`, `web/src/replay/Replay.tsx`, `web/src/map/canvas.ts`, `web/src/styles.css`
- Test: the matching `*.test.ts(x)` files

**Interfaces:**
- Consumes: Tasks 6–7 (`roundFilter`, `onFilter`, `placeTags`, `FormationCard`, `EvidenceList`, `Replay`).
- Produces: `placeTags(dots, blocked, bounds: {w: number, h: number})`. The third parameter keeps every tag box inside the canvas.

Exact copy and behaviour:
- **Share:**
  - The share numeral is followed by the label `of their defense rounds`.
  - The line under it reads `{k} of {eligible} rounds · could be {lo}–{hi}% in other matches`, replacing `likely {lo}–{hi}%`.
  - One-series formations keep the evidence words (M1 rule).
- **Variants:** on every card with variants, the rows are headed `Variants · same head-count, players in nearly the same spots`.
- **How it lost:**
  - Render it as a list: a lead line `Lost {n}`, then one item per part. No comma separators, so no stray punctuation when items wrap.
  - Part copy: `planted {site} ×{count} · median {t} s · alive at plant (atk v def): {alive joined ", "}`, `site unknown`, `no plant ×{n}`. Keep `No losses`.
- **Filter feedback:**
  - While `roundFilter` is set, show a bar pinned to the top of the workspace column (`position: sticky`) reading `Showing {k} of {n} rounds · {label}`, with a `Clear filter` button. It stays visible however that column is scrolled.
  - The button that set the filter shows `aria-pressed="true"` until the filter clears.
  - Setting a filter must not scroll anything (R11's rule still holds).
  - Keep R12's suffix. Clearing keeps focus on the rounds table region (Task 7 fix).
- **Replay:**
  - The replay heading line adds the round's formation label, e.g. `Round 25 vs SEN Otters · Lost · 1 A · 1 B · 2 C · 1 Mid`.
  - The marker legend (kill ✕, plant ◆, snapshot ticks) is always shown directly under the replay map, not only after a jump.
- **Tag bounds:** `placeTags` never places a tag box outside the canvas. Try the 4 offsets, then clamp the default into bounds. Never skip a tag.

- [ ] **Step 1: Write the failing tests.** Cover:
  - the share label and the `could be` line;
  - the variants heading;
  - how-it-lost rendered as a list with no comma separator, and the `alive at plant (atk v def):` copy;
  - the sticky filter bar shown while a filter is set, with `aria-pressed` on its source button;
  - the replay heading carrying the formation;
  - the replay legend shown before any jump;
  - `placeTags` keeping a tag near the right edge inside `bounds`.
- [ ] **Step 2: Run them and confirm they fail.**
- [ ] **Step 3: Implement**, keeping R11 (no height change on selection) and the theme rules.
- [ ] **Step 4: Run the gate.** Expected: PASS. Then check FlyQuest Red / Haven at 1280×800 in headless Chrome: a filter click shows the bar without scrolling, and no tag is clipped.
- [ ] **Step 5: Commit** with message `fix: plain share wording, filter bar, variant and alive keys, replay formation`.
