// Types and fetchers for the local Tells API. Numbers the DB stored as NaN arrive as null.

export type XY = { x: number; y: number };

export type Team = { team_id: string; name: string; games: number };

export type MapInfo = { map: string; games: number; defense_rounds: number };

export type MapFrame = {
  map: string;
  bounds: { min: XY; max: XY };
  cell: number;
  rows: number;
  cols: number;
  /** Row-major 0/1, row 0 = min y; cell (r, c) starts at (min.x + c·cell, min.y + r·cell). */
  walkable: number[];
  sites: { label: string; x: number; y: number }[];
  spawns: { attacker: XY; defender: XY };
  /** false until someone has checked the site letters against the real map. */
  site_letters_verified: boolean;
};

/** One player's position in a member round's snapshot. */
export type Dot = { player_id: string; x: number; y: number };

/** One player's position in the setup's medoid round. */
export type Stand = Dot & { name: string; agent: string; has_operator: boolean };

/** A member round of a formation or variant, chronological within it. */
export type RoundRef = {
  game_id: string;
  round_no: number;
  series_id: string;
  date: string | null;
  opponent: string;
  /** null when the round has no recorded winner. */
  won: boolean | null;
  loadout_value: number | null;
  economy: "pistol" | "eco" | "half" | "full" | null;
  early_contact: boolean;
  opening: Dot[];
  later: Dot[];
};

/** A round as the API names it in lists: [game_id, round_no]. */
export type RoundPair = [string, number];

/** How a group's lost rounds ended: plants by site (alive is "<attackers>v<defenders>" per round) and rounds with no plant. */
export type HowLost = {
  lost: number;
  plants: { site: string | null; count: number; median_t: number; alive: string[]; rounds: RoundPair[] }[];
  no_plant: { count: number; rounds: RoundPair[] };
};

/** What a formation and a variant share. */
export type Group = {
  rounds: number;
  series: number;
  opponents: string[];
  share: number;
  interval: [number, number];
  evidence: string;
  wins: number;
  decided: number;
  medoid: { game_id: string; round_no: number };
  opening: Stand[];
  later: Stand[];
  op_share: number;
  members: RoundRef[];
  how_lost: HowLost;
};

/** A stable fine setup inside a formation. `setup_id` is "<formation>#<rank>", ranked after the stability filter. */
export type Variant = Group & { setup_id: string; stability: number | null };

/** Where a player moves after a first contact, pooled over the team and map. */
export type Reaction = {
  player_id: string;
  name: string;
  /** The agent the player had in most of the finding's moved rounds. */
  agent: string;
  /** True when the player also had another agent in some moved round. */
  agent_mostly: boolean;
  from: string;
  to: string;
  side: string;
  moved: number;
  rounds: number;
  series: number;
  base_moved: number;
  base_rounds: number;
  round_keys: RoundPair[];
};

export type Formation = Group & {
  formation: string;
  thin: boolean;
  one_series: boolean;
  contact_between_share: number;
  /** Sorted agents of the medoid lineup. */
  agents: string[];
  reactions: Reaction[];
  variants: Variant[];
};

export type Baseline = {
  won: number;
  decided: number;
  /** null when no defense round has a recorded winner. */
  rate: number | null;
  interval: [number, number] | null;
  series: number;
};

export type SetupsResponse = {
  team: string;
  map: string;
  defense_rounds: number;
  /** Distinct series across those defensive rounds. */
  series: number;
  excluded_early_contact: number;
  eligible_rounds: number;
  reason: string | null;
  baseline: Baseline;
  op_rate: number | null;
  /** The most common five-agent lineup. */
  comp: string[];
  formations: Formation[];
  other_formations: { formation: string; rounds: number }[];
};

export type RoundPlayer = {
  player_id: string;
  name: string;
  team_id: string;
  side: "attacker" | "defender" | null;
  agent: string;
  /** [t, x, y], t ascending. */
  samples: [number, number, number][];
  life: [number, boolean][];
};

export type RoundEvent = {
  t: number;
  kind: "kill" | "damage" | "plant" | "cast";
  actor_id: string;
  target_id: string | null;
  x: number | null;
  y: number | null;
  ability: string | null;
  vx: number | null;
  vy: number | null;
};

export type RoundDetail = {
  game_id: string;
  round_no: number;
  map: string;
  barrier_ts: number;
  end_t: number;
  winner_team_id: string | null;
  /** Negative for early-contact rounds. */
  opening_t: number;
  later_t: number;
  players: RoundPlayer[];
  events: RoundEvent[];
};

async function get<T>(url: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(url, { signal, headers: { Accept: "application/json" } });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : res.statusText;
    throw new Error(`${detail} (${res.status})`);
  }
  return res.json() as Promise<T>;
}

const q = (params: Record<string, string>) => new URLSearchParams(params).toString();

export const getTeams = (signal?: AbortSignal) => get<Team[]>("/api/teams", signal);

export const getMaps = (teamId: string, signal?: AbortSignal) =>
  get<MapInfo[]>(`/api/maps?${q({ team_id: teamId })}`, signal);

export const getMapFrame = (map: string, signal?: AbortSignal) =>
  get<MapFrame>(`/api/mapframe/${encodeURIComponent(map)}`, signal);

export const getSetups = (teamId: string, map: string, signal?: AbortSignal) =>
  get<SetupsResponse>(`/api/setups?${q({ team_id: teamId, map })}`, signal);

export const getRound = (gameId: string, roundNo: number, signal?: AbortSignal) =>
  get<RoundDetail>(`/api/rounds/${encodeURIComponent(gameId)}/${roundNo}`, signal);
