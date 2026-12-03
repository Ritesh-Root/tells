import { useEffect, useMemo, useState } from "react";
import { flushSync } from "react-dom";
import {
  type Formation,
  getMapFrame,
  getMaps,
  getRound,
  getSetups,
  getTeams,
  type RoundRef,
  type Variant,
} from "./api";
import glyph from "./assets/glyph.svg";
import band from "./assets/header-band.svg";
import slash from "./assets/slash.svg";
import { EvidenceList, FilterBar, roundKey } from "./evidence/EvidenceList";
import { dotColor, MapCanvas, setupColors } from "./map/MapCanvas";
import { Replay, replayColors } from "./replay/Replay";
import { agentName, type RoundFilter } from "./setups/FormationCard";
import { Empty, FormationList } from "./setups/FormationList";
import { Reactions } from "./setups/Reactions";

const NO_FORMATIONS: never[] = [];

type Selection = {
  team: string | null;
  map: string | null;
  formation: string | null;
  variant: string | null;
  round: string | null;
};
const KEYS = ["team", "map", "formation", "variant", "round"] as const;

/** The rounds the table and replay draw from: the variant's when one is selected, else the formation's. */
export const selectedRounds = (f: Formation, v: Variant | null): RoundRef[] => (v ?? f).members;

/** M1 links carried `setup=<formation>#<n>`: that is formation `<formation>` and variant `<formation>#<n>`. */
function readUrl(): Selection {
  const p = new URLSearchParams(window.location.search);
  const legacy = p.get("setup");
  const at = legacy?.lastIndexOf("#") ?? -1;
  const formation = p.get("formation") ?? (at > 0 ? legacy?.slice(0, at) : legacy) ?? null;
  const variant = p.get("variant") ?? (!p.has("formation") && at > 0 ? legacy : null);
  return { team: p.get("team"), map: p.get("map"), formation, variant, round: p.get("round") };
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
  const list = setups.data?.formations ?? NO_FORMATIONS;
  // no formation in the URL means the top one; a name that matches nothing selects nothing
  const formation = sel.formation === null ? list[0] : list.find((f) => f.formation === sel.formation);
  const variant = formation?.variants.find((v) => v.setup_id === sel.variant) ?? null;
  // the drawing source: the selected variant if any, else the formation
  const src = variant ?? formation;
  const member = formation && selectedRounds(formation, variant).find((m) => roundKey(m) === sel.round);
  const round = member ? sel.round : null;
  const [roundFilter, onFilter] = useState<RoundFilter | null>(null);
  const medoid = useLoad(src ? `round:${roundKey(src.medoid)}` : null, (s) =>
    getRound(src?.medoid.game_id ?? "", src?.medoid.round_no ?? 0, s),
  );
  const replay = useLoad(member ? `replay:${round}` : null, (s) =>
    getRound(member?.game_id ?? "", member?.round_no ?? 0, s),
  );

  const teamName = teams.data?.find((t) => t.team_id === team)?.name ?? setups.data?.team;
  useEffect(() => {
    // until the list loads, keep what the URL said; after, only what matched
    writeUrl({
      team,
      map,
      formation: formation?.formation ?? (setups.data ? null : sel.formation),
      variant: variant?.setup_id ?? (setups.data ? null : sel.variant),
      round,
    });
    document.title = teamName && map ? `${teamName} on ${title(map)} | Tells` : "Tells";
  }, [team, map, formation, variant, setups.data, sel.formation, sel.variant, round, teamName]);

  // colours belong to the drawn source's lineup, so its five players are always distinct
  const colors = useMemo(() => (src ? setupColors(src) : new Map<string, string>()), [src]);
  const ghosts = useMemo(
    () => ({
      opening: src?.members.flatMap((m) => m.opening) ?? [],
      later: src?.members.flatMap((m) => m.later) ?? [],
    }),
    [src],
  );

  // under a replay the legend is that round's scouted-team players (a substitute plays another agent); else the drawn lineup
  const legend =
    member && replay.data && team
      ? (() => {
          const rc = replayColors(colors, replay.data, team);
          return replay.data.players
            .filter((p) => p.team_id === team && p.samples.length > 0)
            .map((p) => ({
              id: p.player_id,
              name: p.name,
              agent: p.agent,
              operator: false,
              color: dotColor(rc, p.player_id),
            }));
        })()
      : (src?.opening.map((p) => ({
          id: p.player_id,
          name: p.name,
          agent: p.agent,
          operator: p.has_operator,
          color: dotColor(colors, p.player_id),
        })) ?? []);

  const openingT = medoid.data?.opening_t;
  const openingTitle = openingT != null && openingT >= 0 ? `Opening · t=${openingT.toFixed(1)}s` : "Opening";
  const laterTitle = `Later · ${medoid.data?.later_t ?? 25} s`;
  // the API sends no later stands for a medoid round that was over before the later snapshot
  const medoidEndedEarly = medoid.data != null && medoid.data.end_t < medoid.data.later_t;
  const what =
    formation && src
      ? `formation ${formation.formation}${variant ? `, variant ${variant.setup_id.slice(variant.setup_id.lastIndexOf("#") + 1)}` : ""}, ${plural(src.rounds, "round")}`
      : null;
  const mapLabel = map ? `map of ${title(map)}` : "map";

  const d = setups.data;
  // drawn as a breadcrumb: CSS draws the "//" before each crumb after the first; screen readers hear " · "
  const scope = d && [
    d.team,
    title(d.map),
    "on defense",
    `${d.defense_rounds} defensive rounds (${d.excluded_early_contact} early-contact excluded) · ${d.series} series`,
  ];

  const here = { team, map, formation: formation?.formation ?? null, variant: variant?.setup_id ?? null };
  // a new pick (team, map, formation, variant) drops the rounds filter; opening a replay keeps it
  const choose = (next: Selection) => {
    setSel(next);
    onFilter(null);
  };
  // a reaction's rounds are pooled over formations: it drops the selected variant, so the filter's
  // "more in other formations" only ever counts other formations (as a how-it-lost part on a card does)
  const onReactionFilter = (f: RoundFilter | null) => {
    if (f && variant) setSel({ ...here, variant: null, round });
    onFilter(f);
  };
  const onReplay = (r: RoundRef) => setSel({ ...here, round: roundKey(r) });
  const closeReplay = () => {
    flushSync(() => setSel({ ...here, round: null }));
    // focus goes back to the row's Replay button instead of being lost with the closed controls
    if (round) document.querySelector<HTMLElement>(`[data-round="${CSS.escape(round)}"]`)?.focus();
  };
  const replayTitle =
    member &&
    [
      `Round ${member.round_no} vs ${member.opponent}`,
      member.date,
      member.won === null ? "—" : member.won ? "Won" : "Lost",
      formation?.formation,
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
                  choose({
                    team: e.target.value || null,
                    map: null,
                    formation: null,
                    variant: null,
                    round: null,
                  })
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
                onChange={(e) =>
                  choose({ team, map: e.target.value, formation: null, variant: null, round: null })
                }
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
            <FormationList
              data={d}
              formation={formation?.formation ?? null}
              variant={variant?.setup_id ?? null}
              onSelect={(f, v) => choose({ team, map, formation: f, variant: v, round: null })}
              filterId={roundFilter?.id ?? null}
              onFilter={onFilter}
            />
          )}
        </section>

        {/* one scrolling column from 760px, so the maps stay in view while the cards list scrolls; from 1680px the two sections sit in grid columns under the filter bar */}
        <div className="workspace">
          {list.length > 0 && (
            <FilterBar group={src ?? null} filter={roundFilter} onClear={() => onFilter(null)} />
          )}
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
                  stands={src?.opening ?? []}
                  ghosts={ghosts.opening}
                  colors={colors}
                  title={openingTitle}
                  sweep={src === formation ? formation?.formation : variant?.setup_id}
                  label={
                    what ? `Opening positions for ${what}, on the ${mapLabel}` : `Outline of the ${mapLabel}`
                  }
                />
                <MapCanvas
                  frame={frame.data}
                  stands={src?.later ?? []}
                  ghosts={ghosts.later}
                  colors={colors}
                  title={laterTitle}
                  sweep={src === formation ? formation?.formation : variant?.setup_id}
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
            {src && (
              <>
                <ul className="legend" aria-label="Players">
                  {legend.map((p) => (
                    <li key={p.id}>
                      <span className="swatch" style={{ background: `var(${p.color})` }} />
                      <span className="legend-name">{p.name}</span>
                      <span className="meta">
                        {agentName(p.agent)}
                        {p.operator && ", Operator"}
                      </span>
                    </li>
                  ))}
                </ul>
                {!member && (
                  <p className="meta">
                    Solid dots: the round most typical of this {variant ? "variant" : "formation"}. Faint
                    dots: the same players in all {plural(src.rounds, "round")}.
                    {medoid.data &&
                      !medoidEndedEarly &&
                      src.later.length < src.opening.length &&
                      ` ${plural(src.opening.length - src.later.length, "player")} had died by 25 s in the typical round.`}
                  </p>
                )}
              </>
            )}
            {formation && (
              <>
                <Tab>Reactions</Tab>
                <Reactions
                  reactions={formation.reactions}
                  filterId={roundFilter?.id ?? null}
                  onFilter={onReactionFilter}
                />
              </>
            )}
          </section>

          <section className="evidence">
            <Tab id="evidence-h">{variant ? "Rounds in this variant" : "Rounds in this formation"}</Tab>
            {src ? (
              <EvidenceList
                group={src}
                filter={roundFilter}
                selectedRound={round}
                labelledBy="evidence-h"
                onReplay={onReplay}
              />
            ) : team && map && !d && !setups.error ? (
              <p className="meta">Loading setups…</p>
            ) : (
              <Empty
                title={
                  d && list.length === 0
                    ? "No recurring formation, so no rounds to list."
                    : "Pick a formation to list the rounds behind it."
                }
              />
            )}
          </section>
        </div>
      </main>

      <footer className="footer">Not endorsed by Riot Games. Match data provided by GRID.</footer>
    </>
  );
}
