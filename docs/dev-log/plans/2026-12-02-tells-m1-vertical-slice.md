# Tells — Milestone 1 (vertical slice) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One opponent, one map, end to end: FlyQuest Red defending on Haven shown as setup cards (opening and later snapshots), each with its evidence rounds and a basic 2D replay, ready for two-minute test #1.

**Architecture:** A Python 3.14 ingest streams the licensed GRID feeds and ability supplements (stdlib `compression.zstd`) in worker processes and writes normalized tables to a git-ignored local DuckDB file. Pure analysis functions (map frame, snapshots, setups, evidence) run over those tables. A local FastAPI app serves JSON plus the built React/TypeScript front end, which draws the data-derived map, setup cards, evidence list and replay on Canvas 2D.

**Tech Stack:** Python 3.14, uv, DuckDB, NumPy, SciPy, FastAPI, Uvicorn, pytest, ruff, httpx · Node, React, Vite, TypeScript, Vitest, Biome. Exact pins in Task 1 and Task 9.

**Spec:** `docs/dev-log/specs/2026-12-02-tells-design.md` (approved 2026-12-02). Read sections 4, 5, 7.2 and 12 before any task.

**Scope:** Milestone 1 only. Later milestones get their own plans after two-minute test #1 (spec section 11). Deferred on purpose: utility in setup clustering and landing estimates (M2), reactions, tells, attempts/counters (M2–M3), CI workflow (M2).

## Global Constraints

- Work runs from Claude Code inside JetBrains Air (terminal mode) in PyCharm, project `~/code/tells`; subagents spawned from that session count (spec section 9).
- Data: read only from `STL_DATA_DIR` (default `../stl-hackathon-2026-grid-starter`, pinned data commit `af23558`). Never copy, commit, print in bulk, or upload data or derived tables. Derived files live only under `.cache/` (git-ignored).
- Never stage with `git add -A` or `git add .`; stage explicit paths. The pre-commit data guard (Task 1) must pass on every commit.
- Test fixtures are synthetic and generated at test time (Task 2). No real data in `tests/`.
- Python `==3.14.*`; all dependencies pinned exactly with `uv.lock` / `package-lock.json`.
- Local only: the server binds `127.0.0.1`. All SQL uses bound parameters; no string-built SQL with request values.
- Units: positions in game units (1 unit = 1 cm); round time `t` in seconds since barrier drop (`round-ended-freezetime`).
- Initial analysis constants (tunable, keep them in `src/tells/analysis/params.py`): `OPENING_MAX_T = 8.0`, `OPENING_MIN_T = 4.0`, `LATER_T = 25.0`, `SITE_RADIUS = 2000.0`, `CLUSTER_THRESHOLD = 800.0`, `MIN_SETUP_ROUNDS = 3`, `OCC_CELL = 200.0`, `OCC_MIN_COUNT = 3`, `BOOTSTRAP_N = 2000`, `BOOTSTRAP_SEED = 7`.
- Before every commit: `uv run ruff check . && uv run pytest -q` (plus `npm --prefix web run check` once `web/` exists) pass; run `/ponytail-review` on the staged diff. Run the `security-reviewer` agent on Task 4 and Task 8 diffs (file paths, worker processes, HTTP surface) and fix what it reports.
- No team logos, Riot artwork or Cloud9 branding in the UI; team names as text only. Footer text: "Not endorsed by Riot Games. Match data provided by GRID."
- No AI attribution or reference-project credits in code, comments or commits.

## Review Focus

1. **Abandoned and replayed maps** (`series-!started-game`): events from the rolled-back attempt must not create games or rounds. Test in Task 3.
2. **Revived players** (`player-revived-player`, `player-selfrevived-player`): a player killed then revived is alive in later snapshots and in the replay. Tests in Task 3 and Task 6.
3. **Sides are read per round, not inferred from round number** (half swap, overtime). Test in Task 3.
4. **Contact before `OPENING_MIN_T + 1`**: round flagged `early_contact`, excluded from clustering, still counted and listed. Test in Task 6 and Task 7.
5. **A team/map with too few defensive rounds or no cluster of `MIN_SETUP_ROUNDS`**: API returns an empty `setups` list with a `reason`, UI shows the reason instead of breaking. Tests in Task 8 and Task 10.

---

### Task 0: PyCharm + Air setup (user, with the orchestrator)

No code. Done when the next session runs inside Air.

- [ ] **Step 1:** User launches PyCharm 2026.3.0.2, signs in, and activates a license (the trial or the student license for now; switch to the hackathon All Products Pack code when it arrives).
- [ ] **Step 2:** Open `~/code/tells` as a project. Confirm Air is enabled (Agent Sessions tool window).
- [ ] **Step 3:** In Agent Sessions, switch Claude to the terminal surface (Claude subscription), start a session in `~/code/tells`, and tell it: "Execute docs/dev-log/plans/2026-12-02-tells-m1-vertical-slice.md with superpowers:subagent-driven-development."
- [ ] **Step 4:** In PyCharm settings, turn off JetBrains AI detailed data collection (needed before Junie ever touches the data).
- [ ] **Step 5:** User states the copyright holder name for the MIT `LICENSE` and the GitHub account the repo will live on.

---

### Task 1: Python project, config and data guard

**Files:**
- Create: `pyproject.toml`, `uv.lock`, `LICENSE` (MIT, copyright holder as the user states in Task 0 Step 5), `README.md` (stub: what it is + "Quickstart coming in Task 11"), `src/tells/__init__.py`, `src/tells/config.py`, `src/tells/analysis/params.py`, `scripts/check-no-data.sh`, `.githooks/pre-commit`
- Modify: `.gitignore` (add `.idea/workspace.xml`, `.idea/shelf/`, `.idea/usage.statistics.xml`, `.idea/dataSources.local.xml`, `.idea/dataSources/`, `graphify-out/`)
- Test: `tests/test_config.py`, `tests/test_data_guard.py`

**Interfaces:**
- Produces: `tells.config.DataDirError(Exception)`; `tells.config.data_dir() -> pathlib.Path` (env `STL_DATA_DIR`, else `<repo>/../stl-hackathon-2026-grid-starter`; raises `DataDirError` naming `STL_DATA_DIR` and the missing file unless `val/series.csv` and `meta/games.csv` exist); `tells.config.cache_db() -> pathlib.Path` (env `TELLS_DB`, else `<repo>/.cache/tells.duckdb`, parent created); constants in `tells.analysis.params` exactly as listed in Global Constraints.

- [ ] **Step 1: Init the uv project.** `pyproject.toml`: name `tells`, `requires-python = "==3.14.*"`, src layout, script `tells = "tells.cli:main"`. Runtime deps pinned: `duckdb==2.0.1`, `fastapi==0.165.0`, `uvicorn==0.54.0`, `numpy==2.5.5`, `scipy==1.18.1`. Dev group: `pytest==9.2.0`, `ruff==0.17.6`, `httpx==0.28.1`. Run `uv lock && uv sync`. Expected: `.venv` with Python 3.14.

- [ ] **Step 2: Write failing tests**

```python
# tests/test_config.py
def test_data_dir_from_env(tmp_path, monkeypatch):
    (tmp_path / "val").mkdir(); (tmp_path / "meta").mkdir()
    (tmp_path / "val/series.csv").write_text("series_id\n"); (tmp_path / "meta/games.csv").write_text("title\n")
    monkeypatch.setenv("STL_DATA_DIR", str(tmp_path))
    assert data_dir() == tmp_path

def test_data_dir_missing_layout_names_variable(tmp_path, monkeypatch):
    monkeypatch.setenv("STL_DATA_DIR", str(tmp_path))
    with pytest.raises(DataDirError, match=r"STL_DATA_DIR.*val/series\.csv"):
        data_dir()

def test_cache_db_env_override(tmp_path, monkeypatch):
    monkeypatch.setenv("TELLS_DB", str(tmp_path / "x.duckdb"))
    assert cache_db() == tmp_path / "x.duckdb"
```

```python
# tests/test_data_guard.py — runs scripts/check-no-data.sh inside a throwaway git repo
@pytest.mark.parametrize("name", ["events_1_grid.jsonl.zst", "a.jsonl", "t.parquet", "x.duckdb", "series.csv"])
def test_guard_blocks_data_files(tmp_path, name): ...  # git init, stage file, run script → returncode 1, stdout names the file
def test_guard_allows_code(tmp_path): ...             # stage src/x.py → returncode 0
def test_guard_blocks_data_repo_dir(tmp_path): ...    # stage stl-hackathon-2026-grid-starter/README.md → returncode 1
```

- [ ] **Step 3: Run** `uv run pytest tests/test_config.py tests/test_data_guard.py -q`. Expected: FAIL (module/script missing).

- [ ] **Step 4: Implement** `config.py`, `params.py`, and `scripts/check-no-data.sh`: reads `git diff --cached --name-only` (or `git ls-files` with `--all`), fails on `\.(zst|jsonl|parquet|sqlite|duckdb)$`, on any path containing `stl-hackathon-2026-grid-starter`, and on staged files named `series.csv`, `games.csv`, `rosters.csv`, `players.csv`, `teams.csv`, `tournaments.csv`, `characters.csv`. `.githooks/pre-commit` calls it; set `git config core.hooksPath .githooks`.

- [ ] **Step 5: Run** the same tests plus `uv run ruff check .`. Expected: PASS, no lint errors.

- [ ] **Step 6: Commit** `pyproject.toml uv.lock LICENSE README.md .gitignore src/ scripts/ .githooks/ tests/` with message `chore: python project, config and data guard`.

---

### Task 2: Synthetic fixture and feed reader

**Files:**
- Create: `tests/fixtures/synth.py`, `src/tells/ingest/__init__.py`, `src/tells/ingest/feed.py`
- Test: `tests/test_feed.py`

**Interfaces:**
- Produces (tests): `tests.fixtures.synth.write_dataset(root: Path) -> Path` writes a complete mini data repo under `root`: `val/events_900001_grid.jsonl.zst`, `val-ability-supplements/900001.jsonl.zst`, `val/series.csv`, `meta/games.csv`, `meta/teams.csv`, `meta/players.csv`; returns `root`. Shapes copy the real schema (spec section 5 and below).
- Produces (code): `tells.ingest.feed.iter_events(path: Path) -> Iterator[FeedEvent]` where `FeedEvent` is a frozen dataclass `(ts: float, seq: int, event: dict)`; `ts` is epoch seconds from the envelope `occurredAt`. Events yield in file order, envelope by envelope.

Synthetic scenario (exact values; later tasks assert on them). Base time `2026-09-02T23:59:06.000Z`. Series `900001`, teams `100` "Alpha" (players `101`–`105`) and `200` "Bravo" (players `201`–`205`), agents: 101 `cypher`, 102 `sova`, 103 `omen`, 104 `sage`, 105 `jett`, Bravo all `phoenix`.
- Game `g-dead` starts (`series-started-game`, one `game-started-round`, a damage event) and is rolled back by `series-!started-game` targeting `g-dead`.
- Game `g1`, map `haven`, bounds min (-6000,-6000) max (6000,6000). Three rounds, each: `game-started-round` (target `round-N`, `state.sequenceNumber` N), `round-ended-freezetime` with `includesFullState: true` (barrier drop at base + 100·(N−1) s), live events, `team-won-round`, `game-ended-round`.
  - Round 1: Alpha `defender`, Bravo `attacker`; team `loadoutValue` 4000 each; scores 0–0. Damage 201→101 at t=6.0; kill 201→101 at t=7.0; `player-revived-player` 104→101 at t=20.0; `player-completed-plantBomb` by 202 at t=30.0, 202 at (1000, 4000); Bravo wins at t=40.0.
  - Round 2: sides swapped (Alpha `attacker`); damage 101→201 at t=10.0; Alpha wins at t=35.0.
  - Round 3: Alpha `defender`; damage 201→102 at t=2.0; Alpha wins at t=30.0.
  - In the round 1 barrier-drop full state, player 105's `inventory.items` includes `{"name": "Operator"}`; nobody else holds one in any round.
  - Every live event's `seriesState.games[0].teams[*].players[*]` carries `id` and `position` for all 10 players. Player 101 stands at (-4000, 3000) until t=10.0 and is at (-3000, 3000) from t=11.0; every other player keeps a fixed position.
- Supplement: three casts by 201 in round 1 at t=3.0 (`ability` `shock-bolt`): (a) `quality` `ok`, `interpolated.position` (1000, 2000, 50), `view` (1, 0, 0), `in_grid` true with a matching `player-used-ability` event; (b) `gap_exceeded`, `frame_before` offset −50 ms at (10, 10, 0), `frame_after` offset 900 ms at (900, 900, 0); (c) `missing_both`, `interpolated` null.
- `meta/games.csv` lists `g1` only, `session_valid` `True`, map `haven`, patch `12.04`.

- [ ] **Step 1: Write failing tests**

```python
def test_iter_events_in_order(tmp_path):
    root = write_dataset(tmp_path)
    evs = list(iter_events(root / "val/events_900001_grid.jsonl.zst"))
    assert evs[0].event["type"] == "grid-started-feed"
    assert [e.ts for e in evs] == sorted(e.ts for e in evs)
    assert any(e.event["type"] == "series-!started-game" for e in evs)

def test_fixture_positions_on_every_live_event(tmp_path):
    root = write_dataset(tmp_path)
    live = [e for e in iter_events(root / "val/events_900001_grid.jsonl.zst") if e.event["type"] == "player-damaged-player"]
    for e in live:
        players = [p for t in e.event["seriesState"]["games"][0]["teams"] for p in t["players"]]
        assert len(players) == 10 and all("position" in p for p in players)
```

- [ ] **Step 2: Run** `uv run pytest tests/test_feed.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** `synth.py` (builds envelope dicts and writes them with `compression.zstd.open(path, "wt")`) and `feed.py` (`compression.zstd.open(path, "rt", encoding="utf-8")`, `json.loads` per line).
- [ ] **Step 4: Run** tests. Expected: PASS.
- [ ] **Step 5: Commit** `tests/fixtures/ src/tells/ingest/ tests/test_feed.py` — `feat: synthetic fixture and feed reader`.

---

### Task 3: Series parser

**Files:**
- Create: `src/tells/ingest/series.py`
- Test: `tests/test_series.py`

**Interfaces:**
- Consumes: `iter_events` (Task 2).
- Produces: `parse_series(feed_path: Path, valid_game_ids: set[str]) -> SeriesTables`. `SeriesTables` is a dataclass of `dict[str, list]` columns per table (column lists, so Task 4 can turn them into NumPy arrays):
  - `games`: `series_id, game_id, map, min_x, min_y, max_x, max_y` (bounds from `game.map.bounds`)
  - `loadouts`: `game_id, round_no, player_id, has_operator` (from inventory at barrier drop)
  - `rounds`: `game_id, round_no, barrier_ts, end_ts, winner_team_id, first_contact_t` (NaN when none)
  - `round_teams`: `game_id, round_no, team_id, side, loadout_value, score_before`
  - `players`: `game_id, player_id, team_id, name, agent`
  - `samples`: `game_id, round_no, player_id, t, x, y`
  - `life`: `game_id, round_no, player_id, t, alive` (one row per death `False` / revive `True`)
  - `contacts`: `game_id, round_no, t, actor_id, target_id, kind` (`damage` | `kill`), only when actor and target team differ
  - `plants`: `game_id, round_no, player_id, t, x, y`
  - `ability_events`: `grid_event_id, game_id, round_no, player_id, t`

Rules: the current game is the `actor.id` of the latest `game-started-round` / `series-started-game`; read players only from that game inside `seriesState.games`. Drop every row for game ids not in `valid_game_ids` and for games rolled back by `series-!started-game`. Live window per round = barrier drop to `game-ended-round`. Sides, loadout, score and agents come from the full state at `round-ended-freezetime`. Samples: for each player keep only the first and last sample of every run of identical positions (so linear interpolation between kept samples is exact for stationary periods); include the barrier-drop full-state positions at t=0. Plant position = the planter's position in that event's `seriesState`.

- [ ] **Step 1: Write failing tests** (all against `write_dataset`, `valid_game_ids={"g1"}`)

```python
def test_rolled_back_game_dropped(tables): assert tables.games["game_id"] == ["g1"]
def test_three_rounds(tables): assert tables.rounds["round_no"] == [1, 2, 3]
def test_first_contact(tables): assert tables.rounds["first_contact_t"][0] == pytest.approx(6.0) and tables.rounds["first_contact_t"][2] == pytest.approx(2.0)
def test_side_read_per_round(tables):
    sides = {(r, t): s for r, t, s in zip(tables.round_teams["round_no"], tables.round_teams["team_id"], tables.round_teams["side"])}
    assert sides[(1, "100")] == "defender" and sides[(2, "100")] == "attacker" and sides[(3, "100")] == "defender"
def test_winner(tables): assert tables.rounds["winner_team_id"] == ["200", "100", "100"]
def test_death_and_revive(tables):
    rows = [(p, t, a) for p, t, a in zip(tables.life["player_id"], tables.life["t"], tables.life["alive"])]
    assert ("101", pytest.approx(7.0), False) in rows and ("101", pytest.approx(20.0), True) in rows
def test_plant(tables): assert (tables.plants["t"][0], tables.plants["x"][0], tables.plants["y"][0]) == (pytest.approx(30.0), 1000, 4000)
def test_run_endpoints_kept(tables):
    s = sorted((t, x) for g, r, p, t, x in zip(*(tables.samples[c] for c in ("game_id", "round_no", "player_id", "t", "x"))) if r == 1 and p == "101")
    assert s[0] == (0.0, -4000) and (pytest.approx(10.0), -4000) in s and any(x == -3000 for _, x in s)
def test_agents(tables): assert dict(zip(tables.players["player_id"], tables.players["agent"]))["101"] == "cypher"
def test_operator_at_barrier(tables):
    ops = {(r, p) for r, p, h in zip(tables.loadouts["round_no"], tables.loadouts["player_id"], tables.loadouts["has_operator"]) if h}
    assert ops == {(1, "105")}
def test_bounds(tables): assert (tables.games["min_x"][0], tables.games["max_y"][0]) == (-6000, 6000)
```

- [ ] **Step 2: Run** `uv run pytest tests/test_series.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** `parse_series` as one pass over `iter_events`.
- [ ] **Step 4: Run** tests. Expected: PASS.
- [ ] **Step 5: Commit** `src/tells/ingest/series.py tests/test_series.py` — `feat: parse GRID series into round tables`.

---

### Task 4: Supplement reader, DuckDB store and `tells ingest`

**Files:**
- Create: `src/tells/ingest/supplement.py`, `src/tells/ingest/store.py`, `src/tells/cli.py`
- Test: `tests/test_supplement.py`, `tests/test_store.py`

**Interfaces:**
- Consumes: `parse_series` (Task 3), `data_dir`, `cache_db` (Task 1).
- Produces:
  - `read_casts(supp_path: Path) -> dict[str, list]` columns `grid_event_id, game_id, player_id, ability, x, y, z, vx, vy, vz, quality`. Position rule: `ok` → `interpolated`; `gap_exceeded` → the frame with the smaller `|offset_ms|`; `missing_after` / `missing_before` → `interpolated`; `missing_both` → dropped. `vx,vy,vz` = that position's `view`.
  - `ingest(data: Path, db: Path, *, series_ids: list[str] | None = None, team: str | None = None, workers: int = os.cpu_count()) -> dict[str, int]` (row counts per table). Creates tables (same names and columns as Task 3, plus `casts` = supplement columns joined to `ability_events` for `round_no, t`; plus `series(series_id, event, scheduled_start)` from `val/series.csv`; plus `teams(team_id, name)` from `meta/teams.csv` where `title = 'val'`). Valid games = `meta/games.csv` rows with `title == 'val'` and `session_valid == 'True'`. Workers: `concurrent.futures.ProcessPoolExecutor`, one series per task; each returns NumPy column dicts; the parent inserts with `con.execute("INSERT INTO t SELECT * FROM arr")` over a registered dict of arrays. Rebuilds the DB from scratch on each run (write to `<db>.tmp`, then rename).
  - CLI: `tells ingest [--series ID ...] [--team NAME] [--workers N]` prints row counts and elapsed seconds; on `DataDirError` prints the message and exits 2.

- [ ] **Step 1: Write failing tests**

```python
def test_cast_position_rules(tmp_path):
    c = read_casts(write_dataset(tmp_path) / "val-ability-supplements/900001.jsonl.zst")
    assert len(c["quality"]) == 2
    assert (c["x"][0], c["y"][0]) == (1000, 2000) and (c["x"][1], c["y"][1]) == (10, 10)

def test_ingest_counts(tmp_path):
    root = write_dataset(tmp_path / "data"); db = tmp_path / "t.duckdb"
    counts = ingest(root, db, workers=1)
    assert counts["games"] == 1 and counts["rounds"] == 3 and counts["plants"] == 1 and counts["casts"] == 1
    con = duckdb.connect(str(db), read_only=True)
    assert con.execute("select round_no, t from casts").fetchall() == [(1, pytest.approx(3.0))]

def test_ingest_missing_data_dir_exit_code(tmp_path, monkeypatch):
    monkeypatch.setenv("STL_DATA_DIR", str(tmp_path))
    assert subprocess.run(["uv", "run", "tells", "ingest"], capture_output=True).returncode == 2
```

- [ ] **Step 2: Run** `uv run pytest tests/test_supplement.py tests/test_store.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** `supplement.py`, `store.py`, `cli.py` (`argparse`; `serve` subcommand added in Task 8).
- [ ] **Step 4: Run** tests. Expected: PASS.
- [ ] **Step 5: Real-data check.** `uv run tells ingest` on the full data. Expected: finishes in under 10 minutes; prints counts; `games` ≈ 2,078 minus invalid sessions. Then `uv run tells ingest --team "FlyQuest Red"` completes. Record both timings in the task report (counts only, no rows).
- [ ] **Step 6:** Run the `security-reviewer` agent on the diff; fix findings.
- [ ] **Step 7: Commit** `src/tells/ingest/ src/tells/cli.py tests/test_supplement.py tests/test_store.py` — `feat: supplement reader, DuckDB store, tells ingest`.

---

### Task 5: Map frame (silhouette, sites, spawns)

**Files:**
- Create: `src/tells/analysis/__init__.py`, `src/tells/analysis/mapframe.py`, `src/tells/data/callouts.json`
- Test: `tests/test_mapframe.py`

**Interfaces:**
- Produces:
  - `occupancy(xy: np.ndarray, bounds: tuple[float, float, float, float], cell: float = OCC_CELL) -> np.ndarray` (uint32 grid, shape `(rows, cols)`, row 0 = min y).
  - `site_centroids(plants_xy: np.ndarray, k: int, seed: int = 0) -> np.ndarray` (k×2, `scipy.cluster.vq.kmeans2`, `minit="++"`).
  - `label_sites(centroids: np.ndarray, attacker_spawn: np.ndarray, defender_spawn: np.ndarray, flip: bool = False) -> list[str]`: order sites left-to-right as seen from the attacker spawn facing the defender spawn, label `A, B, C`; `flip` reverses.
  - `MapFrame` dataclass `(map: str, bounds: dict, cell: float, rows: int, cols: int, walkable: list[int], sites: list[dict], spawns: dict)`; `bounds` uses GRID's shape `{"min": {"x", "y"}, "max": {"x", "y"}}` (from the `games` bounds columns); `walkable` is row-major 0/1 of length `rows*cols`; `sites` = `[{"label", "x", "y"}]`; `spawns` = `{"attacker": {"x", "y"}, "defender": {"x", "y"}}`. `build_mapframe(con, map_name: str) -> MapFrame` (walkable = cells with count ≥ `OCC_MIN_COUNT`; spawns = mean t=0 positions per side; k from `callouts.json` `sites` (default 2); flip from `callouts.json` `flip`). Raises `KeyError` for a map with no games.
  - `callouts.json`: `{"haven": {"sites": 3, "flip": false}, "lotus": {"sites": 3, "flip": false}}`.

- [ ] **Step 1: Write failing tests**

```python
def test_label_sites_left_to_right():
    c = np.array([[5000, 5000], [-5000, 5000], [0, 5000]])
    assert label_sites(c, np.array([0, 0]), np.array([0, 10000])) == ["C", "A", "B"]

def test_label_sites_flip():
    c = np.array([[-5000, 5000], [5000, 5000]])
    assert label_sites(c, np.array([0, 0]), np.array([0, 10000]), flip=True) == ["B", "A"]

def test_site_centroids_three_clusters():
    rng = np.random.default_rng(0)
    pts = np.vstack([rng.normal(m, 100, (30, 2)) for m in ([-5000, 0], [0, 5000], [5000, 0])])
    got = sorted(map(tuple, np.round(site_centroids(pts, 3), -2)))
    assert got == [(-5000.0, 0.0), (0.0, 5000.0), (5000.0, 0.0)]

def test_occupancy_counts():
    g = occupancy(np.array([[0, 0], [10, 10], [500, 0]]), (-1000, -1000, 1000, 1000), cell=200)
    assert g.sum() == 3 and g.max() == 2
```

- [ ] **Step 2: Run** `uv run pytest tests/test_mapframe.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** Left-to-right: forward = unit(defender − attacker spawn); right = (forward.y, −forward.x); sort centroids by their projection on right, ascending = left to right.
- [ ] **Step 4: Run** tests. Expected: PASS.
- [ ] **Step 5: Real-data check.** Build the Haven frame from the ingested DB and print counts only: plants per site cluster, distance between site centroids, walkable cell count. Expected: three clusters, each with plants, centroids more than 2,000 units apart. Do the same for Summit with k=2 and k=3; if k=3 gives three well-separated clusters, add `"summit": {"sites": 3, "flip": false}`. Visual check of letters happens in Task 11.
- [ ] **Step 6: Commit** `src/tells/analysis/ src/tells/data/callouts.json tests/test_mapframe.py` — `feat: data-derived map frame`.

---

### Task 6: Round snapshots

**Files:**
- Create: `src/tells/analysis/snapshots.py`
- Test: `tests/test_snapshots.py`

**Interfaces:**
- Consumes: DB tables (Task 4).
- Produces:
  - `position_at(samples: np.ndarray, t: float) -> tuple[float, float]`: `samples` is n×3 `(t, x, y)` sorted by t; linear interpolation between neighbours; clamps to the first/last sample outside the range.
  - `alive_at(life: list[tuple[float, bool]], t: float) -> bool`: alive at round start; each `(t_i, alive_i)` at or before `t` updates the state.
  - `opening_time(first_contact_t: float) -> float`: `min(OPENING_MAX_T, first_contact_t - 1.0)` when contact exists, else `OPENING_MAX_T`.
  - `early_contact(first_contact_t: float) -> bool`: `first_contact_t < OPENING_MIN_T + 1.0`.
  - `RoundSnapshots` dataclass `(game_id, round_no, team_id, opening_t, later_t, early_contact: bool, contact_between: bool, opening: list[PlayerPos], later: list[PlayerPos])`; `PlayerPos = (player_id, x, y)`, dead players omitted.
  - `snapshots_for(con, team_id: str, map_name: str, side: str = "defender") -> list[RoundSnapshots]`: every round where `team_id` played `side` on `map_name`. `contact_between` = any contact with `opening_t < t <= LATER_T`.

- [ ] **Step 1: Write failing tests**

```python
def test_position_holds_then_moves():
    s = np.array([[0, -4000, 3000], [10, -4000, 3000], [11, -3000, 3000]])
    assert position_at(s, 5) == (-4000, 3000) and position_at(s, 10.5) == (-3500, 3000) and position_at(s, 20) == (-3000, 3000)

def test_alive_after_revive(): assert alive_at([(7.0, False), (20.0, True)], 25.0) and not alive_at([(7.0, False), (20.0, True)], 10.0)
def test_opening_time(): assert opening_time(6.0) == 5.0 and opening_time(math.nan) == 8.0 and opening_time(30.0) == 8.0
def test_early_contact(): assert early_contact(2.0) and not early_contact(6.0)

def test_snapshots_from_fixture(fixture_db):
    snaps = {s.round_no: s for s in snapshots_for(fixture_db, "100", "haven")}
    assert set(snaps) == {1, 3}
    assert snaps[1].opening_t == 5.0 and snaps[1].contact_between and len(snaps[1].later) == 5   # 101 revived at 20 → alive at 25
    assert snaps[3].early_contact
```

(Create `tests/conftest.py` in this task with two session-scoped fixtures: `fixture_db_path` = `ingest(write_dataset(tmp/"data"), tmp/"t.duckdb", workers=1)`'s DB path, and `fixture_db` = a read-only `duckdb` connection to it.)

- [ ] **Step 2: Run** `uv run pytest tests/test_snapshots.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** tests. Expected: PASS.
- [ ] **Step 5: Commit** `src/tells/analysis/snapshots.py tests/test_snapshots.py tests/conftest.py` — `feat: opening and later round snapshots`.

---

### Task 7: Setups and evidence

**Files:**
- Create: `src/tells/analysis/setups.py`, `src/tells/analysis/evidence.py`
- Test: `tests/test_setups.py`, `tests/test_evidence.py`

**Interfaces:**
- Consumes: `RoundSnapshots`, `snapshots_for` (Task 6), `MapFrame.sites` (Task 5).
- Produces:
  - `formation(opening: list[PlayerPos], sites: list[dict]) -> str`: each player goes to the nearest site within `SITE_RADIUS`, else `Mid`; label lists sites alphabetically then `Mid`, zero counts omitted, joined by `" · "`, e.g. `"2 A · 1 B · 1 C · 1 Mid"`.
  - `matched_distance(a: np.ndarray, b: np.ndarray) -> float`: mean Euclidean distance of the optimal one-to-one matching (`scipy.optimize.linear_sum_assignment`); unequal sizes: match the smaller set, add `SITE_RADIUS` per unmatched player, divide by the larger size.
  - `Setup` dataclass `(setup_id: str, formation: str, members: list[RoundSnapshots], medoid: RoundSnapshots)`.
  - `cluster_setups(rounds: list[RoundSnapshots], sites: list[dict]) -> tuple[list[Setup], list[RoundSnapshots]]`: exclude `early_contact` rounds; group by formation; within each group, average-linkage hierarchical clustering (`scipy.cluster.hierarchy.linkage` on the condensed `matched_distance` matrix, `fcluster(..., CLUSTER_THRESHOLD, "distance")`); clusters with ≥ `MIN_SETUP_ROUNDS` become setups (medoid = member with least total distance), sorted by size desc; the rest are returned as "other". `setup_id` = `f"{formation}#{rank}"`.
  - `series_interval(series_ids: list[str], member: list[bool], n_boot: int = BOOTSTRAP_N, seed: int = BOOTSTRAP_SEED) -> tuple[float, float]`: resample whole series with replacement, share = members / rounds per resample, return the 2.5th and 97.5th percentiles.
  - `evidence_text(k: int, n: int, n_series: int, opponents: list[str]) -> str`: one series → `f"seen {k} times vs {opponents[0]}, one match"`; otherwise `f"{k}/{n} rounds · {n_series} series · {len(set(opponents))} opponents"`.

- [ ] **Step 1: Write failing tests**

```python
SITES = [{"label": "A", "x": -5000, "y": 0}, {"label": "B", "x": 0, "y": 5000}, {"label": "C", "x": 5000, "y": 0}]

def test_formation_label():
    pts = [("1", -5000, 0), ("2", -4800, 100), ("3", 0, 5000), ("4", 5000, 0), ("5", 0, 0)]
    assert formation(pts, SITES) == "2 A · 1 B · 1 C · 1 Mid"

def test_matched_distance_permutation_invariant():
    a = np.array([[0, 0], [100, 0], [0, 100]])
    assert matched_distance(a, a[::-1]) == 0.0

def test_cluster_two_setups_and_other():
    # build 4 jittered copies of layout L1 (2 A, 1 B, 1 C, 1 Mid), 3 of layout L2 (1 A, 2 B, 1 C, 1 Mid),
    # 1 L1 round with early_contact=True, 1 lone layout L3; jitter σ=100, seed 0
    setups, other = cluster_setups(rounds, SITES)
    assert [len(s.members) for s in setups] == [4, 3]
    assert setups[0].formation == "2 A · 1 B · 1 C · 1 Mid"
    assert len(other) == 1                       # L3; the early-contact round is excluded entirely
    assert all(not r.early_contact for s in setups for r in s.members)

def test_interval_deterministic_and_brackets_share():
    sids = ["s1"] * 10 + ["s2"] * 10 + ["s3"] * 10
    member = [True] * 6 + [False] * 4 + [True] * 2 + [False] * 8 + [True] * 5 + [False] * 5
    lo, hi = series_interval(sids, member)
    assert (lo, hi) == series_interval(sids, member) and lo <= 13 / 30 <= hi

def test_one_series_wording():
    assert evidence_text(4, 9, 1, ["Bravo"]) == "seen 4 times vs Bravo, one match"
    assert evidence_text(11, 38, 5, ["X", "Y", "X"]) == "11/38 rounds · 5 series · 2 opponents"
```

- [ ] **Step 2: Run** `uv run pytest tests/test_setups.py tests/test_evidence.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** tests. Expected: PASS.
- [ ] **Step 5: Real-data check.** Run `cluster_setups` on FlyQuest Red / Haven defense. Report counts only: defensive rounds, early-contact exclusions, setups (sizes and formations), other. If every cluster is below `MIN_SETUP_ROUNDS` or one cluster swallows > 80% of rounds, tune `CLUSTER_THRESHOLD` (try 500–1200) and record the chosen value and why in `params.py`.
- [ ] **Step 6: Commit** `src/tells/analysis/setups.py src/tells/analysis/evidence.py src/tells/analysis/params.py tests/test_setups.py tests/test_evidence.py` — `feat: setup clustering with series-level evidence`.

---

### Task 8: Local API and `tells serve`

**Files:**
- Create: `src/tells/api/__init__.py`, `src/tells/api/app.py`, `http/api.http`
- Modify: `src/tells/cli.py` (add `serve`)
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: Tasks 5–7, `cache_db`.
- Produces: `create_app(db_path: Path, static_dir: Path | None = None) -> fastapi.FastAPI`. Endpoints (JSON; shapes are the contract for Tasks 9–10):
  - `GET /api/teams` → `[{"team_id", "name", "games"}]`, desc by games.
  - `GET /api/maps?team_id=` → `[{"map", "games", "defense_rounds"}]`.
  - `GET /api/mapframe/{map}` → `MapFrame` as JSON. 404 for unknown map.
  - `GET /api/setups?team_id=&map=` → `{"team", "map", "defense_rounds", "excluded_early_contact", "other_rounds", "reason": str | null, "setups": [{"setup_id", "formation", "rounds", "series", "opponents", "share", "interval": [lo, hi], "evidence": str, "wins", "medoid": {"game_id", "round_no"}, "opening": [{"player_id", "name", "agent", "has_operator", "x", "y"}], "later": [...same keys], "op_share", "contact_between_share", "members": [{"game_id", "round_no", "series_id", "date", "opponent", "won": bool, "loadout_value", "early_contact": false}]}]}`. `defense_rounds` counts all defensive rounds; `reason` = `"Not enough defensive rounds"` when the rounds left after early-contact exclusion are fewer than `MIN_SETUP_ROUNDS`, `"No recurring setup yet"` when no cluster qualifies, else null.
  - `GET /api/rounds/{game_id}/{round_no}` → `{"game_id", "round_no", "map", "barrier_ts", "end_t", "winner_team_id", "opening_t", "later_t", "players": [{"player_id", "name", "team_id", "side", "agent", "samples": [[t, x, y], ...], "life": [[t, alive], ...]}], "events": [{"t", "kind": "kill"|"damage"|"plant"|"cast", "actor_id", "target_id", "x", "y", "ability"}]}`. 404 when absent.
  - `static_dir` mounted at `/` when given.
  - CLI `tells serve [--port 8765] [--no-browser]`: uvicorn on `127.0.0.1`, opens the browser unless `--no-browser`; exits 2 with a clear message when the DB file is missing ("Run `tells ingest` first").
  - `http/api.http`: one request per endpoint for PyCharm's HTTP Client.

- [ ] **Step 1: Write failing tests** (`client` fixture = `TestClient(create_app(fixture_db_path))`)

```python
def test_teams(client): assert {t["name"] for t in client.get("/api/teams").json()} == {"Alpha", "Bravo"}
def test_setups_too_few_rounds(client):
    body = client.get("/api/setups", params={"team_id": "100", "map": "haven"}).json()
    assert body["setups"] == [] and body["reason"] == "Not enough defensive rounds" and body["excluded_early_contact"] == 1
def test_round_detail(client):
    r = client.get("/api/rounds/g1/1").json()
    assert len(r["players"]) == 10 and any(e["kind"] == "plant" and e["t"] == 30.0 for e in r["events"])
    assert r["opening_t"] == 5.0
def test_unknown_round_404(client): assert client.get("/api/rounds/nope/1").status_code == 404
def test_unknown_map_404(client): assert client.get("/api/mapframe/notamap").status_code == 404
def test_sql_injection_string_is_plain_404(client): assert client.get("/api/rounds/' or 1=1 --/1").status_code == 404
```

- [ ] **Step 2: Run** `uv run pytest tests/test_api.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** with bound parameters only; cache `build_mapframe` and `cluster_setups` results per `(team_id, map)` in-process.
- [ ] **Step 4: Run** tests. Expected: PASS. Then `uv run tells serve --no-browser` and run every request in `http/api.http` from PyCharm; each returns 200 with real data.
- [ ] **Step 5:** Run the `security-reviewer` agent on the diff; fix findings.
- [ ] **Step 6: Commit** `src/tells/api/ src/tells/cli.py http/api.http tests/test_api.py` — `feat: local API and tells serve`.

---

### Task 9: Web app shell, map and setup cards

Before this task the orchestrator runs `ritesh-design` once (reference research, component source, art direction for a dense, calm, dark-first coach tool; spec section 7.3) and passes its output into this task's brief. Agent type: `web-ui-builder`; skills: `frontend-design`, `modern-web-guidance`.

**Files:**
- Create: `web/package.json`, `web/package-lock.json`, `web/tsconfig.json`, `web/vite.config.ts`, `web/biome.json`, `web/index.html`, `web/src/main.tsx`, `web/src/App.tsx`, `web/src/api.ts`, `web/src/map/MapCanvas.tsx`, `web/src/map/transform.ts`, `web/src/setups/SetupList.tsx`, `web/src/setups/SetupCard.tsx`, `web/src/evidence/EvidenceList.tsx`, `web/src/styles.css`
- Test: `web/src/map/transform.test.ts`, `web/src/api.test.ts`

**Interfaces:**
- Consumes: the API JSON shapes in Task 8.
- Produces: `api.ts` types `Team`, `MapInfo`, `MapFrame`, `SetupsResponse`, `Setup`, `RoundRef`, `RoundDetail` matching Task 8 exactly, and fetchers `getTeams()`, `getMaps(teamId)`, `getMapFrame(map)`, `getSetups(teamId, map)`, `getRound(gameId, roundNo)`; `transform.ts`: `worldToCanvas(frame: MapFrame, width: number, height: number): (x: number, y: number) => [number, number]` (fits bounds into the canvas preserving aspect ratio, y up); URL state: `?team=<id>&map=<name>&setup=<id>&round=<game>:<n>`.
- `package.json` scripts: `dev` (vite, proxies `/api` to `127.0.0.1:8765`), `build` (outputs `web/dist`), `check` = `biome check . && tsc --noEmit && vitest run`. Pins: `react`/`react-dom` 19.3.1, `vite` 8.3.8, `@vitejs/plugin-react` 6.3.0, `typescript` 7.0.2, `vitest` 5.1.2, `@types/react` 19.3.3, `@types/react-dom` 19.3.0, `@biomejs/biome` 2.6.9; `npm ci` against the lockfile. TypeScript 7 is the native compiler with no JS API: nothing may import `typescript` (no typescript-eslint); `tsconfig.json` sets `"moduleResolution": "bundler"`, `"types": ["vite/client"]`, no `baseUrl`.

Screen (M1): left column = team and map selectors and the ranked setup cards (formation, `evidence` text, share with interval, wins, Op/agents line, contact-between share); centre = map canvas drawing the walkable silhouette, site letters, and the selected setup's medoid as two small multiples ("Opening · t=Ns" and "Later · 25 s") with one dot per player coloured by agent, plus faint ghost dots for all members; right/bottom = evidence list of member rounds (date, opponent, round, result, economy) with a "Replay" action. `reason` text replaces the card list when present. Footer notice per Global Constraints.

- [ ] **Step 1: Write failing tests**

```ts
test("worldToCanvas keeps aspect and flips y", () => {
  const f = { bounds: { min: { x: -6000, y: -6000 }, max: { x: 6000, y: 6000 } } } as MapFrame;
  const tf = worldToCanvas(f, 400, 200);
  expect(tf(-6000, 6000)).toEqual([100, 0]);
  expect(tf(6000, -6000)).toEqual([300, 200]);
});
test("getSetups builds the query", async () => { /* mock fetch; expect URL "/api/setups?team_id=100&map=haven" */ });
```

- [ ] **Step 2: Run** `npm --prefix web run check`. Expected: FAIL.
- [ ] **Step 3: Implement** the shell, canvas drawing (devicePixelRatio aware) and cards.
- [ ] **Step 4: Run** `npm --prefix web run check`. Expected: PASS. Then `npm --prefix web run build` and `uv run tells serve` serves the app; FlyQuest Red / Haven shows setup cards. Check keyboard focus order and visible focus on all controls.
- [ ] **Step 5: Commit** `web/` (excluding `node_modules`, `dist`) — `feat: web shell with map and setup cards`.

---

### Task 10: 2D round replay

Agent type: `web-ui-builder`.

**Files:**
- Create: `web/src/replay/interpolate.ts`, `web/src/replay/Replay.tsx`
- Modify: `web/src/evidence/EvidenceList.tsx`, `web/src/App.tsx`
- Test: `web/src/replay/interpolate.test.ts`, `web/src/App.test.tsx`

**Interfaces:**
- Consumes: `RoundDetail`, `getRound`, `worldToCanvas`.
- Produces: `positionAt(samples: [number, number, number][], t: number): [number, number]` (same rule as Python `position_at`); `aliveAt(life: [number, boolean][], t: number): boolean`; `<Replay detail={RoundDetail} frame={MapFrame} />` with play/pause, speed 1×/2×/4×, scrubber, jump buttons "Opening" and "25 s", kills as ✕ at the victim, casts as small markers with an aim tick, the plant as a diamond, dead players hidden, and the label "Positions are event-sampled (about 1.6 s apart); movement between samples is interpolated."

- [ ] **Step 1: Write failing tests**

```ts
test("positionAt holds then moves", () => {
  const s: [number, number, number][] = [[0, -4000, 3000], [10, -4000, 3000], [11, -3000, 3000]];
  expect(positionAt(s, 5)).toEqual([-4000, 3000]);
  expect(positionAt(s, 10.5)).toEqual([-3500, 3000]);
  expect(positionAt(s, 20)).toEqual([-3000, 3000]);
});
test("aliveAt follows revive", () => {
  expect(aliveAt([[7, false], [20, true]], 10)).toBe(false);
  expect(aliveAt([[7, false], [20, true]], 25)).toBe(true);
});
test("reason text replaces cards", async () => { /* mock getSetups → { setups: [], reason: "No recurring setup yet" }; expect text visible */ });
```

- [ ] **Step 2: Run** `npm --prefix web run check`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `npm --prefix web run check`. Expected: PASS. Open a FlyQuest Red / Haven member round in the browser and play it through.
- [ ] **Step 5: Commit** `web/src/replay/ web/src/evidence/EvidenceList.tsx web/src/App.tsx web/src/App.test.tsx` — `feat: 2D round replay from evidence list`.

---

### Task 11: Run configurations, quickstart and slice check

**Files:**
- Create: `.idea/runConfigurations/Ingest.xml`, `.idea/runConfigurations/Serve.xml`, `.idea/runConfigurations/Web_dev.xml`, `.idea/runConfigurations/pytest.xml`, `.idea/runConfigurations/Web_check.xml`, `docs/dev-log/tests/two-minute-test-1.md`
- Modify: `README.md`

- [ ] **Step 1:** Create the five run configurations in PyCharm (Run → Edit Configurations, "Store as project file"), then confirm each runs green from the IDE.
- [ ] **Step 2:** README quickstart, tested from a fresh clone in a temp dir:

```bash
git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git   # next to this repo; licensed data, never commit it
cd tells && uv sync && npm --prefix web ci && npm --prefix web run build
uv run tells ingest      # a few minutes, writes .cache/tells.duckdb
uv run tells serve       # opens http://127.0.0.1:8765
```

Include the data-license note, the pinned data commit `af23558`, and the Riot notice.
- [ ] **Step 3: Slice check.** On FlyQuest Red / Haven: confirm A/B/C site letters match the real map (user confirms; if mirrored, set `"flip": true` for haven in `callouts.json`), at least one setup card renders with evidence and interval, and three member rounds replay end to end.
- [ ] **Step 4:** Write `docs/dev-log/tests/two-minute-test-1.md`: setup (FlyQuest Red / Haven, fresh page), the two-minute timer, the question "What would you tell your players before this match, and which rounds convinced you?", and empty sections for the answer, rounds cited, what was confusing, and what was missing.
- [ ] **Step 5:** Full check: `uv run ruff check . && uv run pytest -q && npm --prefix web run check` all pass; `scripts/check-no-data.sh` passes on `git ls-files`.
- [ ] **Step 6: Commit** `.idea/runConfigurations/ README.md docs/dev-log/tests/two-minute-test-1.md src/tells/data/callouts.json` — `chore: run configurations, quickstart, slice check`.

---

### Task 12: Two-minute test #1 (user)

- [ ] **Step 1:** The user runs the test exactly as written in `docs/dev-log/tests/two-minute-test-1.md` and fills in the answers.
- [ ] **Step 2:** Orchestrator summarizes what the answers mean for Milestone 2 and writes the Milestone 2 plan from them.
