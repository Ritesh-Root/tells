// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "./App";
import { formation, response, stand, variant } from "./setups/testData";

const NO_SETUPS = response({
  defense_rounds: 9,
  series: 2,
  excluded_early_contact: 1,
  eligible_rounds: 8,
  reason: "No recurring setup yet",
  formations: [],
});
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

test("a medoid round that ended before 25 s says so in the Later panel", async () => {
  const lineup = ["a", "b", "c", "d", "e"].map((id) => stand(id, "omen"));
  api.setups = response({ formations: [formation({ opening: lineup, later: [], members: [] })] });
  api.round = { game_id: "g1", round_no: 1, end_t: 20, later_t: 25, opening_t: 5, players: [], events: [] };
  const { host, unmount } = await mount("/?team=t1&map=haven");
  expect(host.textContent).toContain("Medoid round ended before 25 s");
  expect(host.textContent).not.toContain("had died by 25 s");
  await unmount();
});

async function mount(url: string) {
  window.history.replaceState(null, "", url);
  const host = document.body.appendChild(document.createElement("div"));
  const root = createRoot(host);
  await act(async () => root.render(<App />));
  return { host, unmount: () => act(async () => root.unmount()) };
}

const F = "2 A · 1 B · 2 C";
const two = [
  formation({
    formation: F,
    variants: [variant({ setup_id: `${F}#1` }), variant({ setup_id: `${F}#2`, rounds: 4 })],
  }),
  formation({ formation: "1 A · 2 B · 2 C" }),
];
const pressed = (host: HTMLElement) =>
  [...host.querySelectorAll('[aria-pressed="true"]')].map((el) => el.textContent ?? "");

test("a formation in the URL selects it and keeps the URL keys in order", async () => {
  api.setups = response({ formations: two });
  const { host, unmount } = await mount(
    `/?round=g%3A2&variant=${encodeURIComponent(`${F}#2`)}&formation=${encodeURIComponent("1 A · 2 B · 2 C")}&map=haven&team=t1`,
  );
  expect(pressed(host)[0]).toContain("1 A · 2 B · 2 C");
  // the variant belongs to the other formation, so it drops out; the round is in both
  const p = new URLSearchParams(window.location.search);
  expect([...p.keys()]).toEqual(["team", "map", "formation", "round"]);
  expect(p.get("formation")).toBe("1 A · 2 B · 2 C");
  await unmount();
});

test("legacy ?setup=label#2 selects that formation and variant", async () => {
  api.setups = response({ formations: two });
  const { host, unmount } = await mount(`/?team=t1&map=haven&setup=${encodeURIComponent(`${F}#2`)}`);
  expect(pressed(host)).toHaveLength(2);
  expect(pressed(host)[0]).toContain(F);
  expect(pressed(host)[1]).toContain("Variant 2");
  const p = new URLSearchParams(window.location.search);
  expect(p.get("formation")).toBe(F);
  expect(p.get("variant")).toBe(`${F}#2`);
  expect(p.has("setup")).toBe(false);
  await unmount();
});

test("legacy setup whose variant is gone opens just the formation", async () => {
  api.setups = response({ formations: two });
  const { host, unmount } = await mount(`/?team=t1&map=haven&setup=${encodeURIComponent(`${F}#9`)}`);
  expect(pressed(host)).toHaveLength(1);
  expect(pressed(host)[0]).toContain(F);
  expect(new URLSearchParams(window.location.search).has("variant")).toBe(false);
  await unmount();
});

test("unknown formation in the URL selects nothing and renders the list", async () => {
  api.setups = response({ formations: two });
  const { host, unmount } = await mount("/?team=t1&map=haven&formation=9+Z&variant=x%231&round=g%3A1");
  expect(host.querySelectorAll(".card")).toHaveLength(2);
  expect(pressed(host)).toHaveLength(0);
  expect(host.querySelector(".evidence")?.textContent).toContain("Pick a formation");
  const p = new URLSearchParams(window.location.search);
  expect(p.has("formation") || p.has("variant") || p.has("round")).toBe(false);
  await unmount();
});

test("an unknown legacy setup selects nothing and does not throw", async () => {
  api.setups = response({ formations: two });
  const { host, unmount } = await mount("/?team=t1&map=haven&setup=nope%233");
  expect(host.querySelectorAll(".card")).toHaveLength(2);
  expect(pressed(host)).toHaveLength(0);
  await unmount();
});

test("with no formation in the URL the top one is selected", async () => {
  api.setups = response({ formations: two });
  const { host, unmount } = await mount("/?team=t1&map=haven");
  expect(pressed(host)[0]).toContain(F);
  await unmount();
});

test("the headline sits above the list", async () => {
  api.setups = response({ formations: two });
  const { host, unmount } = await mount("/?team=t1&map=haven");
  expect(host.querySelector(".headline")?.textContent).toContain(
    "On Haven, Team One won 50% of 40 defense rounds",
  );
  await unmount();
});

test("no recurring formation shows the empty state and Other formations", async () => {
  api.setups = response({
    ...NO_SETUPS,
    other_formations: [
      { formation: "2 A · 1 B · 2 C", rounds: 2 },
      { formation: "1 A · 2 B · 2 C", rounds: 1 },
    ],
  });
  const { host, unmount } = await mount("/?team=t1&map=haven");
  expect(host.textContent).toContain("No recurring setup yet");
  expect(host.textContent).toContain("9 defensive rounds on this map, 1 left out for early contact.");
  expect(host.querySelector(".card")).toBeNull();
  const details = host.querySelector("details");
  expect(details?.querySelector("summary")?.textContent).toBe("Other formations (3 rounds)");
  expect([...(details?.querySelectorAll("li") ?? [])].map((li) => li.textContent)).toEqual([
    "2 A · 1 B · 2 C · 2",
    "1 A · 2 B · 2 C · 1",
  ]);
  expect(host.querySelector(".headline")?.textContent).toContain("Most common opening: none recurring yet.");
  await unmount();
});

test("the API's reason is the empty-state title, and no Other formations without any", async () => {
  api.setups = response({ ...NO_SETUPS, reason: "Not enough defensive rounds" });
  const { host, unmount } = await mount("/?team=t1&map=haven");
  expect(host.querySelector(".empty-title")?.textContent).toBe("Not enough defensive rounds");
  expect(host.querySelector("details")).toBeNull();
  await unmount();
});

test("Other formations also follow the cards", async () => {
  api.setups = response({ formations: two, other_formations: [{ formation: "5 Mid", rounds: 2 }] });
  const { host, unmount } = await mount("/?team=t1&map=haven");
  const summaries = [...host.querySelectorAll("details summary")].map((el) => el.textContent);
  expect(summaries).toEqual(["How these numbers are counted", "Other formations (2 rounds)"]);
  // the technical caption is behind the disclosure, not in the list's own text
  expect(host.querySelector("p.meta")?.textContent).not.toContain("resampling");
  await unmount();
});

test("a how-it-lost button filters the rounds table to its rounds", async () => {
  const f = formation({
    formation: F,
    rounds: 3,
    how_lost: {
      lost: 2,
      plants: [{ site: "A", count: 1, median_t: 40, alive: ["5v5"], rounds: [["g", 2]] }],
      no_plant: { count: 1, rounds: [["g", 3]] },
    },
  });
  api.setups = response({ formations: [f] });
  const { host, unmount } = await mount("/?team=t1&map=haven");
  expect(host.querySelectorAll(".evidence tbody tr")).toHaveLength(3);
  await act(async () => host.querySelector<HTMLButtonElement>(".how-lost button")?.click());
  expect(host.querySelectorAll(".evidence tbody tr")).toHaveLength(1);
  await unmount();
});

const lostRounds = {
  lost: 2,
  plants: [{ site: "A", count: 1, median_t: 40, alive: ["5v5"], rounds: [["g", 2]] as [string, number][] }],
  no_plant: { count: 1, rounds: [["g", 3]] as [string, number][] },
};

test("a filter shows a bar at the top of the workspace column and marks the button that set it", async () => {
  api.setups = response({ formations: [formation({ formation: F, rounds: 3, how_lost: lostRounds })] });
  const { host, unmount } = await mount("/?team=t1&map=haven");
  const part = () => host.querySelector<HTMLButtonElement>(".how-lost button");
  // the bar is there before any filter, so setting one moves nothing
  expect(host.querySelector(".filter-bar")?.textContent).toBe(
    'Pick a "planted" or reaction line to filter the rounds.',
  );
  expect(part()?.getAttribute("aria-pressed")).toBe("false");
  await act(async () => part()?.click());
  const bar = host.querySelector(".filter-bar");
  expect(bar?.parentElement?.classList.contains("workspace")).toBe(true);
  expect(bar?.previousElementSibling).toBeNull();
  expect(bar?.textContent).toContain("Showing 1 of 3 rounds · planted A ×1 · median 40 s");
  expect(part()?.getAttribute("aria-pressed")).toBe("true");
  const clear = [...(bar?.querySelectorAll("button") ?? [])].find((b) => b.textContent === "Clear filter");
  await act(async () => clear?.click());
  expect(host.querySelector(".filter-bar")?.textContent).toContain("Pick a");
  expect(part()?.getAttribute("aria-pressed")).toBe("false");
  expect(document.activeElement).toBe(host.querySelector(".table-wrap"));
  await unmount();
});

test("the replay heading carries the round's formation", async () => {
  api.setups = response({ formations: [formation({ formation: F, rounds: 3 })] });
  api.round = { game_id: "g", round_no: 2, end_t: 60, later_t: 25, opening_t: 5, players: [], events: [] };
  const { host, unmount } = await mount("/?team=t1&map=haven&round=g%3A2");
  expect(host.querySelector(".replay-title")?.textContent).toBe(
    `Round 2 vs Bravo · 2026-09-02 · Lost · ${F}`,
  );
  await unmount();
});

test("pressing the pressed how-it-lost part again clears the filter and moves focus to the table", async () => {
  api.setups = response({ formations: [formation({ formation: F, rounds: 3, how_lost: lostRounds })] });
  const { host, unmount } = await mount("/?team=t1&map=haven");
  const part = () => host.querySelector<HTMLButtonElement>(".how-lost button");
  await act(async () => part()?.click());
  expect(host.querySelectorAll(".evidence tbody tr")).toHaveLength(1);
  await act(async () => part()?.click());
  expect(host.querySelectorAll(".evidence tbody tr")).toHaveLength(3);
  expect(part()?.getAttribute("aria-pressed")).toBe("false");
  expect(document.activeElement).toBe(host.querySelector(".table-wrap"));
  await unmount();
});

test("a reaction click drops the selected variant, so the filter only counts other formations", async () => {
  const reaction = {
    player_id: "a",
    name: "Alpha",
    agent: "omen",
    agent_mostly: false,
    from: "Mid",
    to: "A",
    side: "A",
    moved: 3,
    rounds: 3,
    series: 2,
    base_moved: 0,
    base_rounds: 4,
    round_keys: [
      ["g", 2],
      ["x", 9],
    ] as [string, number][],
  };
  const f = formation({
    formation: F,
    reactions: [reaction],
    variants: [variant({ setup_id: `${F}#1` })],
  });
  api.setups = response({ formations: [f] });
  const { host, unmount } = await mount(`/?team=t1&map=haven&variant=${encodeURIComponent(`${F}#1`)}`);
  expect(new URLSearchParams(window.location.search).get("variant")).toBe(`${F}#1`);
  await act(async () => host.querySelector<HTMLButtonElement>(".finding")?.click());
  expect(new URLSearchParams(window.location.search).has("variant")).toBe(false);
  expect(host.querySelector(".filter-bar")?.textContent).toContain(
    "Showing 1 of 3 rounds · Alpha to A after A-side contact · 1 more in other formations",
  );
  await unmount();
});

test("a filter matching no round of the formation leaves a table row saying so", async () => {
  const reaction = {
    player_id: "a",
    name: "Alpha",
    agent: "omen",
    agent_mostly: false,
    from: "Mid",
    to: "A",
    side: "A",
    moved: 3,
    rounds: 3,
    series: 2,
    base_moved: 0,
    base_rounds: 4,
    round_keys: [["x", 9]] as [string, number][],
  };
  api.setups = response({ formations: [formation({ formation: F, reactions: [reaction] })] });
  const { host, unmount } = await mount("/?team=t1&map=haven");
  await act(async () => host.querySelector<HTMLButtonElement>(".finding")?.click());
  expect(host.querySelector(".evidence tbody")?.textContent).toBe("No rounds of this formation match.");
  await unmount();
});

test("while a replay is open the legend lists that round's players with their own agents", async () => {
  const lineup = ["a", "b", "c", "d", "e"].map((id) => stand(id, "omen"));
  api.setups = response({ formations: [formation({ formation: F, opening: lineup })] });
  const onTeam = (player_id: string, agent: string) => ({
    player_id,
    name: player_id,
    team_id: "t1",
    side: "defender" as const,
    agent,
    samples: [[0, 0, 0]] as [number, number, number][],
    life: [] as [number, boolean][],
  });
  api.round = {
    game_id: "g",
    round_no: 2,
    end_t: 60,
    later_t: 25,
    opening_t: 5,
    players: [
      ...["a", "b", "c", "d"].map((id) => onTeam(id, "omen")),
      onTeam("sub", "jett"),
      { ...onTeam("rival", "sage"), team_id: "t2" },
    ],
    events: [],
  } as never;
  const { host, unmount } = await mount("/?team=t1&map=haven&round=g%3A2");
  const items = [...host.querySelectorAll(".legend li")].map((li) => li.textContent);
  expect(items).toHaveLength(5);
  expect(items.some((t) => t?.includes("sub") && t.includes("Jett"))).toBe(true);
  expect(items.some((t) => t?.startsWith("e"))).toBe(false); // lineup player e did not play this round
  expect(items.join()).not.toContain("rival");
  expect(items.join()).not.toContain("Operator");
  await unmount();
});
