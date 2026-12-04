# Building Tells with AI agents in JetBrains Air

Tells went from an empty folder to a working scouting tool in about 36 hours. One developer worked with Claude Code agents running inside **JetBrains Air in PyCharm**. The developer set direction, made decisions and reviewed results. Agents wrote the code, the tests and most of the documents, inside a process built to catch their mistakes.

| | |
|---|---|
| Elapsed time | 2 Dec 2026, 09:58 → 3 Dec 2026, 21:42 |
| Commits | 56: 19 features, 21 fixes, 16 tests, docs and chores |
| Tests | 213 pytest + 96 Vitest, on synthetic data only |
| Orchestrating Air session | 31 prompts from the developer, about 4 hours of agent time (from the session's status line) |
| Data processed locally | 857 pro series, about 40,000 rounds, 13.2M player positions |

## The setup

- **PyCharm 2026.3** with the **Air** plugin. Claude Code ran in Air's terminal mode, with the developer's Claude subscription.
- One orchestrating agent session per milestone. It followed a written plan and dispatched helper agents. Independent tasks ran in separate git worktrees.
- The match data is licensed and must never leave the machine. Agents could read it locally because the AI tool's training opt-out was switched on, as the data license requires. Everything they committed was code.

## The loop

```mermaid
flowchart LR
  S["Spec<br/>what and why"] --> P["Plan<br/>test-first tasks,<br/>exact interfaces"]
  P --> I["Implementer agent<br/>failing test → code → checks"]
  I --> R["Reviewer agent<br/>fresh eyes on the diff"]
  R -->|next task| I
  R --> T["Tester agents<br/>2-minute product test"]
  T --> M["Measurement<br/>script on real data,<br/>aggregates only"]
  M --> S
```

1. **Spec.** A design document covering intent, goals, anti-goals, constraints and the approaches considered. The first spec was also read cold by a fresh "builder" agent, which listed the questions it could not answer; the spec was fixed before any code was written.
2. **Plan.** The spec was split into small tasks. Each task names the files it owns, the exact function signatures neighbouring tasks rely on, and the test that proves it works. Plans are in [`dev-log/plans/`](dev-log/plans/).
3. **Implement and review.** For every task, an implementer agent wrote the failing test first, then the code, then ran ruff, pytest and the web checks. A separate reviewer agent then read the diff before the next task could start.
4. **Test the product, not just the code.** At the end of each milestone, fresh tester agents used the running app in a browser with no prior context:
   - an in-game leader preparing for tomorrow's match
   - a coach who distrusts stats tools
   - a high-ranked player new to scouting tools

   Each was limited to 15 actions, then answered one question: *what would you tell your players before this match, and which rounds convinced you?*
5. **Measure.** `scripts/measure_setups.py` ran the analysis over every eligible team and map on the real data, printing aggregates only. The numbers fed the next spec.

## What the human did, and what the agents did

| The developer | The agents |
|---|---|
| Picked the category and approved each design | Researched the brief, the rules, the data format and existing tools |
| Pushed back on the first spec, and that critique reshaped the design | Wrote specs, plans, code, tests, docs and run configurations |
| Chose which milestone came next | Ran tests, linters, security review and measurements |
| Set the constraints: local data only, no chatbot, honest numbers | Flagged their own doubts and recorded what they could not verify |

## Five moments where the process paid off

### 1. Tester agents rejected the first version

The Milestone 1 build clustered exact positions. All three testers gave the same verdict: **"They have no default."** The most common setup covered only 6 of 112 eligible rounds, so a coach had nothing to prepare for.

Milestone 2 was redesigned from that verdict:
- Rounds are grouped first by **formation**, meaning players per site area.
- Within each formation, **variants** split out only when they survive resampling of whole matches.

In Milestone 1, FlyQuest Red's most common setup on Haven covered 6 of 112 rounds, and most rounds fell into no setup at all. After the redesign, across 191 team-and-map combinations, the median share of rounds inside a listed formation is **85.6%** (commit `e5f9042`).

### 2. A security review found a DNS-rebinding hole

The app's server only listens on the coach's own machine. But a review agent showed that a malicious web page could still trick the browser into reading the server's licensed-data answers, by pointing a domain name at the local address ("DNS rebinding"). The server now rejects any request whose Host is not a loopback name, and a test pins that rule (commit `074f1b2`).

### 3. The data guard had a blind spot

A pre-commit hook blocks licensed data from ever being committed. A reviewer noticed that the temporary files written next to the DuckDB database during ingest (`.duckdb.tmp` and `.duckdb.wal`) were neither git-ignored nor blocked by that hook. The guard now matches those extensions anywhere in a file name, and ingest builds behind a lock (commit `d09e241`).

### 4. The spec was challenged before a line of code existed

A review of the first design raised five problems:
- A "tell" needs a witness (how could Cloud9 have known?) and a deadline (which decision was still open?).
- A single snapshot at 15 seconds can mistake a rotation for a setup.
- A counter's win rate means little without the player count before entry.
- A habit seen in one match is not a pattern.
- Build one opponent and one map end to end before anything else.

All five were written into the spec before implementation started. They became the opening snapshot before first contact, the reactions with their no-contact base, the evidence rules, and the Milestone 1 vertical slice.

### 5. Agents checked other agents' claims

- The agent writing [`METHODOLOGY.md`](METHODOLOGY.md) compared every claim with the code. It found that a test comment and a spec both gave a Fisher-test p-value of about 0.28; SciPy gives 0.39. Both were corrected.
- Tester runs that used agents are labelled as proxy tests in the dev log, never presented as a real player's opinion.

## How PyCharm and Air fit together

- **Air** hosted every implementation session. Plans, task progress and agent output were followed there, next to the code.
- **Run configurations** (`.idea/runConfigurations/`) cover the whole loop: Ingest, Serve, pytest, Web check and Web dev. They started as shell scripts and were later rewritten as PyCharm's native Python, pytest and npm types, so a judge on Windows or Linux can run them too.
- **HTTP Client** (`http/api.http`) holds a request for every API endpoint, used to check the server from the editor.
- **Pyright** is pointed at the project's virtual environment, so PyCharm type-checks against the same packages the tests use.

## What did not happen inside JetBrains tools, and what went wrong

- The first research, the first spec and the Milestone 1 plan were written in a plain Claude Code terminal session, before PyCharm was installed.
- A few small later changes were also made from that terminal session: the default port, the rewrite of the run configurations to native types, and this documentation pass.
- The demo video was produced outside PyCharm.
- **Junie** was not used.
- Agents made mistakes, and the process caught them. Examples:
  - the first setup design was unusable for coaches
  - run configurations only worked on macOS
  - the server's default port clashed with another local project
  - the p-value comment above was wrong

  Each mistake was caught by a test, a reviewer, a tester agent or the developer, and each fix is in the commit history.

## Where to look

- The process, in order: [`dev-log/`](dev-log/) (specs, plans, tester runs and measurements).
- What each JetBrains tool did: [`TOOLING.md`](TOOLING.md).
- How the numbers are computed: [`METHODOLOGY.md`](METHODOLOGY.md).
- The commit history: every task is its own commit, and every fix has a test.
