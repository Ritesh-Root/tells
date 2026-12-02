// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "./App";

vi.mock("./api", () => ({
  getTeams: async () => [{ team_id: "t1", name: "Team One", games: 4 }],
  getMaps: async () => [{ map: "haven", games: 4, defense_rounds: 9 }],
  getMapFrame: () => new Promise(() => {}),
  getRound: () => new Promise(() => {}),
  getSetups: async () => ({
    team: "Team One",
    map: "haven",
    defense_rounds: 9,
    series: 2,
    excluded_early_contact: 1,
    other_rounds: 8,
    reason: "No recurring setup yet",
    setups: [],
  }),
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
