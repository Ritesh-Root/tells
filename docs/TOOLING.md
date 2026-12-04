# How Tells was built

Tells was built in two days (2–3 December 2026, 56 commits) by one developer working with AI coding agents inside JetBrains tools. This page lists which tool did what, and is explicit about the parts that happened outside them.

## PyCharm 2026.3: the IDE

PyCharm was the single IDE for both halves of the project: the Python 3.14 back end and the TypeScript/React front end.

| What | Where in the repo |
|---|---|
| Project interpreter from the uv-managed `.venv`; Pyright pointed at the same environment | `pyproject.toml` (`[tool.pyright]`) |
| Shared run configurations for the whole loop: **Ingest**, **Serve** (Python module runs), **pytest** (test runner), **Web check** and **Web dev** (npm scripts). They use PyCharm's native configuration types, so they work on macOS, Windows and Linux | `.idea/runConfigurations/` |
| HTTP Client requests for every API endpoint, used to exercise the local API from the editor | `http/api.http` |

## JetBrains Air: agentic development inside PyCharm

The product was built in **Air agent sessions** inside PyCharm, using Claude Code in Air's terminal mode. A few small later changes were made from a terminal session instead; they are listed below.

- The orchestrating session executed written plans task by task (`docs/dev-log/plans/`). Each plan names the files a task owns, the exact interfaces between tasks, and the test that proves the task works.
- For each task the agent wrote the failing test first, then the code, then ran the checks. A separate reviewer agent read every task's diff before the next task started.
- Independent tasks ran in parallel helper agents on separate git worktrees, then merged back.

The milestones built this way, in order: the Milestone 1 vertical slice (ingest, map frame, snapshots, setups, API, UI, replay), the tactical-briefing UI redesign, and Milestone 2 (formation-first setups, variants, reactions, how a setup lost, filters).

## Outside JetBrains tools

Being precise about this matters more than making the story tidy.

- **Research and the first plan.** The research, the first design spec (`docs/dev-log/specs/2026-12-02-tells-design.md`) and the Milestone 1 plan were written in a plain Claude Code terminal session, before PyCharm was set up.
- **Later maintenance.** A few small changes were made from that terminal session too: the default port, the rewrite of the run configurations to native PyCharm types, and the documentation pass (README, this file, METHODOLOGY.md, AI_SHOWCASE.md).
- **The demo video** was produced separately with Claude Code in a terminal session. Its files are not part of this repository.
- **Junie** has not been used so far.

## Guard rails that kept the agents honest

- **Tests.** pytest for ingest, analysis and API invariants, and Vitest for the front end. Real match data never appears in tests: fixtures are generated synthetically at test time (`tests/fixtures/synth.py`).
- **Data guard.** A pre-commit hook blocks any data-like file (`.zst`, `.jsonl`, `.parquet`, `.duckdb`, GRID index CSVs) from being committed (`scripts/check-no-data.sh`, `.githooks/pre-commit`).
- **Security review.** A security review agent checked the diffs that touched file paths, worker processes and the HTTP surface. Its findings led to the Host allowlist on the local server and stricter cache-path handling.
- **Two-minute tests.** Three fresh tester agents with no prior context used the build: an in-game leader, a coach who distrusts stats tools, and a high-ranked player new to scouting tools. Each was limited to 15 browser actions, then answered one question: what would you tell your players before this match, and which rounds convinced you? Their answers steered the next milestone (`docs/dev-log/tests/`).
