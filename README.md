# Tells

Tells is a local pre-match VALORANT scouting tool built on GRID match data. It ingests series data into DuckDB, analyses an opponent's habits, and serves the result to a local web UI. Nothing leaves your machine.

The match data is licensed and is never committed to this repository; point `STL_DATA_DIR` at your own copy.

## Quickstart

Needs `git`, [`uv`](https://docs.astral.sh/uv/) and Node with `npm`. Run from the folder that holds this repository; the data repo is cloned next to it.

```bash
git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git
git -C stl-hackathon-2026-grid-starter checkout af23558
cd tells
git config core.hooksPath .githooks
uv sync && npm --prefix web ci && npm --prefix web run build
uv run tells ingest      # about 3 minutes, writes .cache/tells.duckdb
uv run tells serve       # opens http://127.0.0.1:8765
```

- Data location: `ingest` reads `STL_DATA_DIR`, default `../stl-hackathon-2026-grid-starter`. The data is pinned to commit `af23558`.
- Port busy: `uv run tells serve --port 8799`. Add `--no-browser` to skip opening a tab.
- The server binds `127.0.0.1` only.
- `git config core.hooksPath .githooks` turns on the pre-commit guard that blocks data files from being committed.
- Development: `npm --prefix web run dev` (Vite), `uv run pytest -q`, `npm --prefix web run check`.
- Front-end dev server: run `uv run tells serve --no-browser` alongside `npm --prefix web run dev`, set `TELLS_API_PORT` to the serve port if you used `--port` (e.g. `TELLS_API_PORT=8799 npm --prefix web run dev`), and open the URL Vite prints.

## Data license

The match data is proprietary: Cloud9 Esports, GRID and Riot Games hold the rights. It is licensed only for building a hackathon project during the hackathon, with no redistribution and no commercial use. Read its `LICENSE.md` before use. Never commit the data or anything derived from it (`.cache/` is git-ignored); this repository ships code only.

Not endorsed by Riot Games. Match data provided by GRID.
