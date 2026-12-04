<p align="center">
  <img src="docs/assets/banner.jpg" alt="Tells: scout the setup before it's set" width="100%">
</p>

<p align="center">
  <b>Pre-match VALORANT scouting from official GRID match data.</b><br>
  Built for Cloud9 coaches · Cloud9 × JetBrains <i>Sky's The Limit</i> 2026 · Category 1
</p>

<p align="center">
  <img alt="Python 3.14" src="https://img.shields.io/badge/python-3.14-ff4655?style=flat-square">
  <img alt="React 19" src="https://img.shields.io/badge/react-19-ff4655?style=flat-square">
  <img alt="DuckDB" src="https://img.shields.io/badge/duckdb-2.0-ff4655?style=flat-square">
  <img alt="Runs locally" src="https://img.shields.io/badge/runs-100%25%20local-15212c?style=flat-square">
  <img alt="Built with JetBrains Air" src="https://img.shields.io/badge/built%20with-PyCharm%20%2B%20JetBrains%20Air-15212c?style=flat-square">
  <img alt="MIT license" src="https://img.shields.io/badge/license-MIT-15212c?style=flat-square">
</p>

---

Before every match, coaches scrub hours of VODs to answer one question: **what does this team do on defense?** Tells answers it from data, at the level coaches actually think in. It shows whole-team setups, how they react under pressure, and the real rounds behind every number, replayed in 2D.

## What it does

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>Whole-team setups</h3>
      Pick an opponent and a map. Tells groups their defensive rounds by where all five players stand before first contact, then 25 seconds later. Each setup shows how often it happens, its record and its Operator share.
      <br><br><img src="docs/assets/setups.jpg" alt="Defensive setups for FlyQuest Red on Haven, with opening and later position maps">
    </td>
    <td width="50%" valign="top">
      <h3>Receipts for every number</h3>
      Every claim carries its rounds, series and opponents, plus an honest range computed over whole matches. A habit seen in a single match is described in words, not dressed up as a percentage.
      <br><br><img src="docs/assets/receipts.jpg" alt="The rounds behind a setup, each with date, opponent, result, economy and a replay button">
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>The VOD, without the VOD</h3>
      Any round replays in 2D from the match data. It shows movement, utility casts with their aim, kills, the plant, a speed control and a scrubber.
      <br><br><img src="docs/assets/replay.webp" alt="A round replaying on the data-drawn Haven map">
    </td>
    <td width="50%" valign="top">
      <h3>Reactions</h3>
      How a setup bends under pressure: who rotates when there is early contact on a site, and how often that player moves anyway. Each finding is checked against a no-contact base. Findings are screened at p &lt; 0.10 without correcting for how many combinations are tested, so treat them as leads: every one links to its rounds.
      <br><br><img src="docs/assets/reactions.jpg" alt="Reaction findings: on early A contact the Omen leaves B for A three of four times, without contact zero of eight">
    </td>
  </tr>
</table>

Maps are drawn from player positions, so the app uses no game artwork. Text is generated from the statistics themselves. There is no chatbot.

## How it works

```mermaid
flowchart LR
  A["GRID series feeds<br/>+ ability supplement<br/>(local copy)"] --> B["Ingest<br/>stream .jsonl.zst<br/>merge game state"]
  B --> C[("DuckDB<br/>.cache/ · git-ignored")]
  C --> D["Analysis<br/>map frame · snapshots<br/>setups · reactions · evidence"]
  D --> E["Local API<br/>FastAPI on 127.0.0.1"]
  E --> F["Web app<br/>React + Canvas"]
```

The ingest reads 857 professional series, about 40,000 rounds and 13 million player positions, in roughly three minutes on a laptop. [**METHODOLOGY.md**](docs/METHODOLOGY.md) explains each step: snapshots, contact, setup grouping, reaction tests and the evidence rules.

## Quickstart

Needs `git`, [`uv`](https://docs.astral.sh/uv/) and Node.js with `npm`. Run these from the folder that holds this repository; the data repository is cloned next to it.

```bash
git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git
git -C stl-hackathon-2026-grid-starter checkout af23558   # the data version Tells was built against
cd tells
git config core.hooksPath .githooks                        # pre-commit guard: blocks data files
uv sync && npm --prefix web ci && npm --prefix web run build
uv run tells ingest                                        # about 3 minutes, writes .cache/tells.duckdb
uv run tells serve                                         # opens http://127.0.0.1:8799
```

| Need | How |
|---|---|
| Data somewhere else | `STL_DATA_DIR=/path/to/stl-hackathon-2026-grid-starter uv run tells ingest` |
| Port 8799 is busy | `uv run tells serve --port 8800` (add `--no-browser` to skip opening a tab) |
| Front-end hot reload | `uv run tells serve --no-browser`, then `npm --prefix web run dev` (set `TELLS_API_PORT` if you changed the port) |

## Development

```bash
uv run pytest -q              # Python: ingest, analysis and API
uv run ruff check .           # Python lint
npm --prefix web run check    # Biome, TypeScript and Vitest
```

Tests never use real match data: fixtures are generated synthetically at test time.

```text
src/tells/
  ingest/      stream GRID feeds and the ability supplement into DuckDB
  analysis/    map frame, snapshots, setups, reactions, outcomes, evidence
  api/         local FastAPI app (127.0.0.1 only, Host allowlist)
  cli.py       `tells ingest` and `tells serve`
web/src/       React + TypeScript UI: setups, maps, evidence, replay
tests/         pytest suite with synthetic fixtures
docs/          methodology, tooling, development log, README assets
```

## Built with JetBrains

Tells was built in PyCharm, with coding agents working inside JetBrains Air. Shared run configurations live in `.idea/runConfigurations/`, and HTTP Client requests for every endpoint are in `http/api.http`. [**TOOLING.md**](docs/TOOLING.md) explains which tool did what, including the parts that happened outside them. [**AI_SHOWCASE.md**](docs/AI_SHOWCASE.md) tells the build story: the agent loop, and five moments where it caught real problems. The design specs and the test-first plans the agents executed are in the [**development log**](docs/dev-log/).

## Data and licensing

- **The code** in this repository is MIT licensed (see [`LICENSE`](LICENSE)). Third-party front-end notices are in [`web/THIRD_PARTY_LICENSES`](web/THIRD_PARTY_LICENSES).
- **The match data** is proprietary to Cloud9 Esports, GRID and Riot Games. It is licensed only for building and judging hackathon projects during the hackathon, with no redistribution and no commercial use. Tells reads it from your local copy and never uploads or commits it. `.cache/` is git-ignored and a pre-commit hook blocks data files. The screenshots in this README are committed under the data repository's own guidance that screenshots and aggregate results may be committed.

<sub>Not endorsed by Riot Games. VALORANT is a trademark of Riot Games, Inc. Match data provided by GRID.</sub>
