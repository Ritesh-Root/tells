// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, test, vi } from "vitest";
import type { Reaction } from "../api";
import { Reactions } from "./Reactions";

// biome-ignore lint/suspicious/noExplicitAny: React's flag for act() outside a test renderer
(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;

afterEach(() => {
  document.body.innerHTML = "";
});

const reaction = (over: Partial<Reaction> = {}): Reaction => ({
  player_id: "p1",
  name: "Alpha",
  agent: "jett",
  agent_mostly: false,
  from: "A Long",
  to: "A Site",
  side: "A",
  moved: 4,
  rounds: 5,
  series: 3,
  base_moved: 1,
  base_rounds: 9,
  round_keys: [
    ["g1", 2],
    ["g1", 7],
  ],
  ...over,
});

async function render(reactions: Reaction[], onFilter = vi.fn()) {
  const host = document.body.appendChild(document.createElement("div"));
  await act(async () =>
    createRoot(host).render(<Reactions reactions={reactions} filterId={null} onFilter={onFilter} />),
  );
  return { host, onFilter };
}

test("renders the reaction sentence with counts", async () => {
  const { host } = await render([reaction()]);
  expect(host.textContent).toContain(
    "Counted over every round of this team on this map; listed for players whose opening spot occurs in this formation.",
  );
  expect(host.querySelector("button")?.textContent).toBe(
    "On A-side contact before 25 s, Alpha (Jett, A Long) moves to A Site: 4 of 5 rounds, 3 series. Without contact: 1 of 9.",
  );
});

test("a mixed agent shows as mostly", async () => {
  const { host } = await render([reaction({ agent_mostly: true })]);
  expect(host.querySelector("button")?.textContent).toContain("Alpha (mostly Jett, A Long)");
});

test("each finding filters the rounds", async () => {
  const { host, onFilter } = await render([reaction()]);
  await act(async () => host.querySelector("button")?.click());
  expect(onFilter).toHaveBeenCalledWith({
    id: expect.stringMatching(/^reaction\|/),
    label: expect.stringContaining("Alpha"),
    keys: ["g1:2", "g1:7"],
  });
});

test("the finding that set the filter is aria-pressed", async () => {
  const { host, onFilter } = await render([reaction()]);
  expect(host.querySelector("button")?.getAttribute("aria-pressed")).toBe("false");
  await act(async () => host.querySelector("button")?.click());
  const { id } = onFilter.mock.calls[0][0];
  document.body.innerHTML = "";
  const on = document.body.appendChild(document.createElement("div"));
  await act(async () =>
    createRoot(on).render(<Reactions reactions={[reaction()]} onFilter={onFilter} filterId={id} />),
  );
  expect(on.querySelector("button")?.getAttribute("aria-pressed")).toBe("true");
});

test("pressing the finding that set the filter clears it", async () => {
  const { host, onFilter } = await render([reaction()]);
  await act(async () => host.querySelector("button")?.click());
  const { id } = onFilter.mock.calls[0][0];
  const again = vi.fn();
  document.body.innerHTML = "";
  const on = document.body.appendChild(document.createElement("div"));
  await act(async () =>
    createRoot(on).render(<Reactions reactions={[reaction()]} onFilter={again} filterId={id} />),
  );
  await act(async () => on.querySelector("button")?.click());
  expect(again).toHaveBeenCalledExactlyOnceWith(null);
});

test("shows the floors line when there are no findings", async () => {
  const { host } = await render([]);
  expect(host.textContent).toContain(
    "No reaction passes the floors (3 rounds from 2 series, a base of 3 rounds without contact, and a clear gap from it).",
  );
  expect(host.querySelector("button")).toBeNull();
});

test("shows the top 5 by rate, ties by moves, and the rest behind Show all", async () => {
  // rates 1.0, .9, .8, .7, .6, .5, .5 (4 vs 2 moves), .4
  const rates: [string, number, number][] = [
    ["r40", 4, 10],
    ["r50b", 2, 4],
    ["r90", 9, 10],
    ["r100", 3, 3],
    ["r60", 6, 10],
    ["r50a", 5, 10],
    ["r80", 8, 10],
    ["r70", 7, 10],
  ];
  const { host } = await render(
    rates.map(([name, moved, rounds]) => reaction({ player_id: name, name, moved, rounds })),
  );
  const shown = (root: Element) =>
    [...root.querySelectorAll("button")].map((b) => b.textContent?.split(" ")[3]);
  const details = host.querySelector("details");
  expect(details?.querySelector("summary")?.textContent).toBe("Show all 8");
  const top = [...host.querySelectorAll("button")].filter((b) => !details?.contains(b));
  expect(top.map((b) => b.textContent?.match(/, (\w+) \(/)?.[1])).toEqual([
    "r100",
    "r90",
    "r80",
    "r70",
    "r60",
  ]);
  expect(details && shown(details).length).toBe(3);
  // the tie at 50%: more moves first
  expect(
    [...(details?.querySelectorAll("button") ?? [])].map((b) => b.textContent?.match(/, (\w+) \(/)?.[1]),
  ).toEqual(["r50a", "r50b", "r40"]);
});

test("five or fewer findings need no disclosure", async () => {
  const { host } = await render([reaction(), reaction({ player_id: "p2", name: "Beta" })]);
  expect(host.querySelector("details")).toBeNull();
});
