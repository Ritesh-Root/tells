// Hand-written fixtures shared by the setups tests. No licensed data.
import type { Formation, HowLost, RoundRef, SetupsResponse, Stand, Variant } from "../api";

export const member = (won: boolean | null, round_no = 1): RoundRef => ({
  game_id: "g",
  round_no,
  series_id: "s1",
  date: "2026-09-02",
  opponent: "Bravo",
  won,
  loadout_value: null,
  economy: "full",
  early_contact: false,
  opening: [],
  later: [],
});

export const stand = (player_id: string, agent: string): Stand => ({
  player_id,
  name: player_id,
  agent,
  has_operator: false,
  x: 0,
  y: 0,
});

export const COMP = ["astra", "breach", "omen", "sova", "yoru"];

export const noLosses: HowLost = { lost: 0, plants: [], no_plant: { count: 0, rounds: [] } };

export const formation = (over: Partial<Formation> = {}): Formation => ({
  formation: "2 A · 1 B · 2 C",
  rounds: 3,
  series: 2,
  opponents: ["Bravo", "Charlie"],
  share: 0.3,
  interval: [0.1, 0.5],
  evidence: "3/10 rounds · 2 series · 2 opponents",
  wins: 1,
  decided: 3,
  medoid: { game_id: "g", round_no: 1 },
  opening: [],
  later: [],
  op_share: 0,
  members: [member(true, 1), member(false, 2), member(false, 3)],
  how_lost: noLosses,
  thin: true,
  one_series: false,
  contact_between_share: 0,
  agents: COMP,
  reactions: [],
  variants: [],
  ...over,
});

export const variant = (over: Partial<Variant> = {}): Variant => ({
  setup_id: "2 A · 1 B · 2 C#1",
  rounds: 3,
  series: 2,
  opponents: ["Bravo", "Charlie"],
  share: 0.3,
  interval: [0.1, 0.5],
  evidence: "3/10 rounds · 2 series · 2 opponents",
  wins: 2,
  decided: 3,
  medoid: { game_id: "g", round_no: 1 },
  opening: [],
  later: [],
  op_share: 0,
  stability: 0.8,
  members: [member(true, 1), member(true, 2), member(false, 3)],
  how_lost: noLosses,
  ...over,
});

export const response = (over: Partial<SetupsResponse> = {}): SetupsResponse => ({
  team: "Team One",
  map: "haven",
  defense_rounds: 40,
  series: 5,
  excluded_early_contact: 4,
  eligible_rounds: 36,
  reason: null,
  baseline: { won: 20, decided: 40, rate: 0.5, interval: [0.4, 0.65], series: 5 },
  op_rate: 0.85,
  comp: COMP,
  formations: [formation()],
  other_formations: [],
  ...over,
});
