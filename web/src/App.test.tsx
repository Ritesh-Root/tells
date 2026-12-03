// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "./App";

const NO_SETUPS = {
  team: "Team One",
  map: "haven",
  defense_rounds: 9,
  series: 2,
  excluded_early_contact: 1,
  other_rounds: 8,
  reason: "No recurring setup yet",
  setups: [],
};
// per-test responses; a never-settling promise means "still loading"
const api = vi.hoisted(() => ({
  setups: undefined as unknown,
  round: undefined as unknown,
  setupsPending: false,
}));

vi.mock("./api", () => ({
  getTeams: async () => [{ team_id: "t1", name: "Team One", games: 4 }],
  getMaps: async () => [{ map: "haven", games: 4, defense_rounds: 9 }],
  getMapFrame: () => new Promise(() => {}),
  getRound: () => (api.round === undefined ? new Promise(() => {}) : Promise.resolve(api.round)),
  getSetups: () => (api.setupsPending ? new Promise(() => {}) : Promise.resolve(api.setups ?? NO_SETUPS)),
}));

// jsdom has no layout: the canvases never get a size, so nothing is drawn
vi.stubGlobal(
  "ResizeObserver",
  class {
    observe() {}
    disconnect() {}
  },
);
vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener() {}, removeEventListener() {} }));
// biome-ignore lint/suspicious/noExplicitAny: React's flag for act() outside a test renderer
(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;

afterEach(() => {
  document.body.innerHTML = "";
  api.setups = undefined;
  api.round = undefined;
  api.setupsPending = false;
});

test("reason text replaces cards", async () => {
  window.history.replaceState(null, "", "/?team=t1&map=haven");
  const host = document.body.appendChild(document.createElement("div"));
  const root = createRoot(host);
  await act(async () => root.render(<App />));
  expect(host.textContent).toContain("No recurring setup yet");
  expect(host.querySelector(".card")).toBeNull();
  await act(async () => root.unmount());
});

test("the evidence column shows no illustration while setups load", async () => {
  api.setupsPending = true;
  window.history.replaceState(null, "", "/?team=t1&map=haven");
  const host = document.body.appendChild(document.createElement("div"));
  const root = createRoot(host);
  await act(async () => root.render(<App />));
  const evidence = host.querySelector(".evidence");
  expect(evidence?.textContent).toContain("Loading setups");
  expect(evidence?.querySelector(".empty-art")).toBeNull();
  await act(async () => root.unmount());
});

const stand = (player_id: string, agent: string) => ({
  player_id,
  name: player_id,
  agent,
  has_operator: false,
  x: 0,
  y: 0,
});

test("a medoid round that ended before 25 s says so in the Later panel", async () => {
  const lineup = ["a", "b", "c", "d", "e"].map((id) => stand(id, "omen"));
  api.setups = {
    ...NO_SETUPS,
    reason: null,
    setups: [
      {
        setup_id: "2-1-2#0",
        formation: "2-1-2",
        rounds: 3,
        series: 2,
        opponents: ["Bravo"],
        share: 0.3,
        interval: [0.1, 0.5],
        evidence: "3/9 rounds · 2 series · 1 opponent",
        wins: 1,
        medoid: { game_id: "g1", round_no: 1 },
        opening: lineup,
        later: [],
        op_share: 0,
        contact_between_share: 0,
        members: [],
      },
    ],
  };
  api.round = { game_id: "g1", round_no: 1, end_t: 20, later_t: 25, opening_t: 5, players: [], events: [] };
  window.history.replaceState(null, "", "/?team=t1&map=haven");
  const host = document.body.appendChild(document.createElement("div"));
  const root = createRoot(host);
  await act(async () => root.render(<App />));
  expect(host.textContent).toContain("Medoid round ended before 25 s");
  expect(host.textContent).not.toContain("had died by 25 s");
  await act(async () => root.unmount());
});
