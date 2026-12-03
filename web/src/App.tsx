import { useEffect, useMemo, useState } from "react";
import { flushSync } from "react-dom";
import { getMapFrame, getMaps, getRound, getSetups, getTeams, type RoundRef } from "./api";
import glyph from "./assets/glyph.svg";
import band from "./assets/header-band.svg";
import slash from "./assets/slash.svg";
import { EvidenceList, roundKey } from "./evidence/EvidenceList";
import { dotColor, MapCanvas, setupColors } from "./map/MapCanvas";
import { Replay } from "./replay/Replay";
import { agentName } from "./setups/SetupCard";
import { Empty, SetupList } from "./setups/SetupList";

const NO_SETUPS: never[] = [];

type Selection = { team: string | null; map: string | null; setup: string | null; round: string | null };
const KEYS = ["team", "map", "setup", "round"] as const;

function readUrl(): Selection {
  const p = new URLSearchParams(window.location.search);
  return { team: p.get("team"), map: p.get("map"), setup: p.get("setup"), round: p.get("round") };
}

function writeUrl(s: Selection) {
  const p = new URLSearchParams();
  for (const k of KEYS) if (s[k]) p.set(k, s[k]);
  const search = p.size ? `?${p}` : "";
  if (search !== window.location.search)
    window.history.replaceState(null, "", `${window.location.pathname}${search}`);
}

type Load<T> = { data?: T; error?: string };

/** Fetches whenever `key` changes (null = nothing to load); `key` must capture every input of `load`. */
function useLoad<T>(key: string | null, load: (signal: AbortSignal) => Promise<T>): Load<T> {
  const [state, setState] = useState<Load<T> & { key?: string }>({});
  // biome-ignore lint/correctness/useExhaustiveDependencies: `key` stands for every input of `load`
  useEffect(() => {
    if (key === null) return;
    const ac = new AbortController();
    load(ac.signal).then(
      (data) => setState({ key, data }),
      (e: unknown) => {
        if (!ac.signal.aborted) setState({ key, error: e instanceof Error ? e.message : String(e) });
      },
    );
    return () => ac.abort();
  }, [key]);
  return state.key === key ? state : {};
}

const title = (map: string) => map.charAt(0).toUpperCase() + map.slice(1);
const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

/** A section heading drawn as a red slanted tab with the slash ornament after it. */
function Tab({ id, children }: { id?: string; children: string }) {
  return (
    <h2 className="tab" id={id}>
      <span>{children}</span>
      <img className="slash" src={slash} alt="" width="24" height="16" />
    </h2>
  );
}

export function App() {
  const [sel, setSel] = useState(readUrl);

  const teams = useLoad("teams", getTeams);
  const team = sel.team;
  const maps = useLoad(team && `maps:${team}`, (s) => getMaps(team ?? "", s));
  // a stale or missing map falls back to the team's most played map once the list is known
  const map = maps.data
    ? maps.data.some((m) => m.map === sel.map)
      ? sel.map
      : (maps.data[0]?.map ?? null)
    : sel.map;
  const frame = useLoad(map && `frame:${map}`, (s) => getMapFrame(map ?? "", s));
  const setups = useLoad(team && map && `setups:${team}:${map}`, (s) => getSetups(team ?? "", map ?? "", s));
  const list = setups.data?.setups ?? NO_SETUPS;
  const setup = list.find((s) => s.setup_id === sel.setup) ?? list[0];
  const member = setup?.members.find((m) => roundKey(m) === sel.round);
  const round = member ? sel.round : null;
  const medoid = useLoad(setup ? `round:${roundKey(setup.medoid)}` : null, (s) =>
    getRound(setup?.medoid.game_id ?? "", setup?.medoid.round_no ?? 0, s),
  );
  const replay = useLoad(member ? `replay:${round}` : null, (s) =>
    getRound(member?.game_id ?? "", member?.round_no ?? 0, s),
  );

  const teamName = teams.data?.find((t) => t.team_id === team)?.name ?? setups.data?.team;
  useEffect(() => {
    writeUrl({ team, map, setup: setup?.setup_id ?? (setups.data ? null : sel.setup), round });
    document.title = teamName && map ? `${teamName} on ${title(map)} | Tells` : "Tells";
  }, [team, map, setup, setups.data, sel.setup, round, teamName]);

  // colours belong to the selected setup's lineup, so its five players are always distinct
  const colors = useMemo(() => (setup ? setupColors(setup) : new Map<string, string>()), [setup]);
  const ghosts = useMemo(
    () => ({
      opening: setup?.members.flatMap((m) => m.opening) ?? [],
      later: setup?.members.flatMap((m) => m.later) ?? [],
    }),
    [setup],
  );

  const openingT = medoid.data?.opening_t;
  const openingTitle = openingT != null && openingT >= 0 ? `Opening · t=${openingT.toFixed(1)}s` : "Opening";
  const laterTitle = `Later · ${medoid.data?.later_t ?? 25} s`;
  // the API sends no later stands for a medoid round that was over before the later snapshot
  const medoidEndedEarly = medoid.data != null && medoid.data.end_t < medoid.data.later_t;
  const what = setup ? `setup ${setup.formation}, ${plural(setup.rounds, "round")}` : null;
  const mapLabel = map ? `map of ${title(map)}` : "map";

  const d = setups.data;
  // drawn as a breadcrumb: CSS draws the "//" before each crumb after the first; screen readers hear " · "
  const scope = d && [
    d.team,
    title(d.map),
    "on defense",
    `${d.defense_rounds} defensive rounds (${d.excluded_early_contact} early-contact excluded) · ${d.series} series`,
  ];

  const onReplay = (r: RoundRef) => setSel({ team, map, setup: setup?.setup_id ?? null, round: roundKey(r) });
  const closeReplay = () => {
    flushSync(() => setSel({ team, map, setup: setup?.setup_id ?? null, round: null }));
    // focus goes back to the row's Replay button instead of being lost with the closed controls
    if (round) document.querySelector<HTMLElement>(`[data-round="${CSS.escape(round)}"]`)?.focus();
  };
  const replayTitle =
    member &&
    [
      `Round ${member.round_no} vs ${member.opponent}`,
      member.date,
      member.won === null ? "—" : member.won ? "Won" : "Lost",
    ]
      .filter(Boolean)
      .join(" · ");

  return (
    <>
      <div className="texture" aria-hidden="true" />
      <header className="topbar">
        <img className="band" src={band} alt="" width="1067" height="64" />
        <h1 className="wordmark">
          <img className="glyph chamfer-sm" src={glyph} alt="Tells" width="40" height="40" />
          <span aria-hidden="true">Tells</span>
        </h1>
        <p className="scope">
          {scope
            ? scope.map((part, i) => (
                // biome-ignore lint/suspicious/noArrayIndexKey: the four parts are positional and two may be equal
                <span key={i} className="crumb">
                  {i > 0 && <span className="visually-hidden"> · </span>}
                  {part}
                </span>
              ))
            : "Pick a team and map to see how they set up on defense."}
        </p>
      </header>

      <main className="layout">
        <section className="overview">
          <div className="pickers">
            <div className="field">
              <label htmlFor="team">Team</label>
              <select
                id="team"
                value={team ?? ""}
                onChange={(e) =>
                  setSel({ team: e.target.value || null, map: null, setup: null, round: null })
                }
              >
                <option value="">Choose a team</option>
                {teams.data?.map((t) => (
                  <option key={t.team_id} value={t.team_id}>
                    {t.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="map">Map</label>
              <select
                id="map"
                value={map ?? ""}
                disabled={!maps.data?.length}
                onChange={(e) => setSel({ team, map: e.target.value, setup: null, round: null })}
              >
                {!maps.data?.length && <option value="">{team ? "No maps" : "Choose a team first"}</option>}
                {maps.data?.map((m) => (
                  <option key={m.map} value={m.map}>
                    {title(m.map)} ({plural(m.games, "game")}, {m.defense_rounds} on defense)
                  </option>
                ))}
              </select>
            </div>
          </div>
          {teams.error && (
            <p className="error chamfer" role="alert">
              Could not load teams: {teams.error}. Check that <code>tells serve</code> is running.
            </p>
          )}
          {maps.error && (
            <p className="error chamfer" role="alert">
              Could not load maps: {maps.error}
            </p>
          )}

          <Tab>Defensive setups</Tab>
          {setups.error && (
            <p className="error chamfer" role="alert">
              Could not load setups: {setups.error}
            </p>
          )}
          {!setups.data &&
            !setups.error &&
            (!team ? (
              <Empty title="No team chosen yet." />
            ) : map ? (
              <p className="meta">Loading setups…</p>
            ) : maps.data ? (
              <Empty title="No maps for this team." />
            ) : (
              <p className="meta">Loading maps…</p>
            ))}
          {d && (
            <SetupList
              data={d}
              selectedId={setup?.setup_id ?? null}
              onSelect={(id) => setSel({ team, map, setup: id, round: null })}
            />
          )}
        </section>

        <section className="stage">
          <Tab>{member ? "Replay" : "Positions"}</Tab>
          {frame.error && (
            <p className="error chamfer" role="alert">
              Could not draw the map: {frame.error}
            </p>
          )}
          {member && replay.data && team ? (
            <Replay
              key={round}
              detail={replay.data}
              frame={frame.data}
              lineup={colors}
              teamId={team}
              title={replayTitle ?? ""}
              onClose={closeReplay}
            />
          ) : member ? (
            <div className="replay-wait chamfer">
              {replay.error ? (
                <p className="error chamfer" role="alert">
                  Could not load the round: {replay.error}
                </p>
              ) : (
                <p className="meta">Loading round…</p>
              )}
              <button type="button" className="ctl chamfer-sm" onClick={closeReplay}>
                Back to setup
              </button>
            </div>
          ) : (
            <div className="multiples">
              <MapCanvas
                frame={frame.data}
                stands={setup?.opening ?? []}
                ghosts={ghosts.opening}
                colors={colors}
                title={openingTitle}
                sweep={setup?.setup_id}
                label={
                  what ? `Opening positions for ${what}, on the ${mapLabel}` : `Outline of the ${mapLabel}`
                }
              />
              <MapCanvas
                frame={frame.data}
                stands={setup?.later ?? []}
                ghosts={ghosts.later}
                colors={colors}
                title={laterTitle}
                sweep={setup?.setup_id}
                label={
                  what
                    ? `Positions at 25 seconds for ${what}, on the ${mapLabel}${medoidEndedEarly ? "; the typical round ended before 25 seconds" : ""}`
                    : `Outline of the ${mapLabel}`
                }
              >
                {medoidEndedEarly && <p className="meta">Medoid round ended before 25 s</p>}
              </MapCanvas>
            </div>
          )}
          {setup && (
            <>
              <ul className="legend" aria-label="Players">
                {setup.opening.map((p) => (
                  <li key={p.player_id}>
                    <span
                      className="swatch"
                      style={{ background: `var(${dotColor(colors, p.player_id)})` }}
                    />
                    <span className="legend-name">{p.name}</span>
                    <span className="meta">
                      {agentName(p.agent)}
                      {p.has_operator && ", Operator"}
                    </span>
                  </li>
                ))}
              </ul>
              {!member && (
                <p className="meta">
                  Solid dots: the round most typical of this setup. Faint dots: the same players in all{" "}
                  {plural(setup.rounds, "round")}.
                  {medoid.data &&
                    !medoidEndedEarly &&
                    setup.later.length < setup.opening.length &&
                    ` ${plural(setup.opening.length - setup.later.length, "player")} had died by 25 s in the typical round.`}
                </p>
              )}
            </>
          )}
        </section>

        <section className="evidence">
          <Tab id="evidence-h">Rounds in this setup</Tab>
          {setup ? (
            <EvidenceList setup={setup} selectedRound={round} labelledBy="evidence-h" onReplay={onReplay} />
          ) : team && map && !d && !setups.error ? (
            <p className="meta">Loading setups…</p>
          ) : (
            <Empty
              title={
                d && list.length === 0
                  ? "No recurring setup, so no rounds to list."
                  : "Pick a setup to list the rounds behind it."
              }
            />
          )}
        </section>
      </main>

      <footer className="footer">Not endorsed by Riot Games. Match data provided by GRID.</footer>
    </>
  );
}
