// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, test, vi } from "vitest";
import { member } from "../setups/testData";
import { EvidenceList, FilterBar } from "./EvidenceList";

// biome-ignore lint/suspicious/noExplicitAny: React's flag for act() outside a test renderer
(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;

afterEach(() => {
  document.body.innerHTML = "";
});

const rounds = [
  { ...member(true, 1), economy: "full" as const },
  { ...member(false, 2), economy: "eco" as const },
  { ...member(false, 3), economy: null },
];
const group = { members: rounds, medoid: { game_id: "g", round_no: 99 } };

async function render(props: Partial<Parameters<typeof EvidenceList>[0]> = {}) {
  const host = document.body.appendChild(document.createElement("div"));
  const p = {
    group,
    filter: null,
    selectedRound: null,
    labelledBy: "h",
    onReplay: () => {},
    ...props,
  };
  await act(async () => createRoot(host).render(<EvidenceList {...p} />));
  return host;
}

const column = (host: HTMLElement, name: string) => {
  const at = [...host.querySelectorAll("th")].findIndex((th) => th.textContent === name);
  return [...host.querySelectorAll("tbody tr")].map((tr) => tr.children[at]?.textContent);
};

test("shows the economy word or a dash", async () => {
  const host = await render();
  expect(column(host, "Economy")).toEqual(["Full", "Eco", "—"]);
});

const filter = (label: string, keys: string[]) => ({ id: `x|${label}`, label, keys });

async function renderBar(f: ReturnType<typeof filter> | null, onClear = () => {}) {
  const host = document.body.appendChild(document.createElement("div"));
  await act(async () =>
    createRoot(host).render(
      <>
        <FilterBar group={group} filter={f} onClear={onClear} />
        <EvidenceList group={group} filter={f} selectedRound={null} labelledBy="h" onReplay={() => {}} />
      </>,
    ),
  );
  return host;
}

test("without a filter the bar stays and says what to pick", async () => {
  const host = await renderBar(null);
  const bar = host.querySelector(".filter-bar");
  expect(bar?.textContent).toBe('Pick a "planted" or reaction line to filter the rounds.');
  expect(bar?.querySelector('[role="status"]')).not.toBeNull();
  expect(bar?.querySelector("button")).toBeNull();
});

test("a filter that matches no round says so in the table", async () => {
  const host = await renderBar(filter("elsewhere", ["x:7"]));
  expect(host.querySelectorAll("tbody tr")).toHaveLength(1);
  expect(host.querySelector("tbody")?.textContent).toBe("No rounds of this formation match.");
});

test("a filter lists only its rounds", async () => {
  const host = await render({ filter: filter("no plant ×2", ["g:2", "g:3"]) });
  expect(column(host, "Round")).toEqual(["2", "3"]);
});

test("without a filter every round shows and the table carries no filter line", async () => {
  const host = await render();
  expect(column(host, "Round")).toEqual(["1", "2", "3"]);
  expect(host.textContent).not.toContain("Showing");
});

test("the filter bar says Showing k of n rounds and has Clear filter", async () => {
  const onClear = vi.fn();
  const host = await renderBar(filter("no plant ×2", ["g:2", "g:3"]), onClear);
  const bar = host.querySelector(".filter-bar");
  expect(bar?.textContent).toContain("Showing 2 of 3 rounds · no plant ×2");
  const clear = [...(bar?.querySelectorAll("button") ?? [])].find((b) => b.textContent === "Clear filter");
  await act(async () => clear?.click());
  expect(onClear).toHaveBeenCalledOnce();
});

test("the filter bar says how many filtered rounds are in other formations", async () => {
  const host = await renderBar(filter("melya to Mid", ["g:2", "x:7", "x:9"]));
  expect(host.querySelector(".filter-bar")?.textContent).toContain(
    "Showing 1 of 3 rounds · melya to Mid · 2 more in other formations",
  );
  document.body.innerHTML = "";
  const inside = await renderBar(filter("no plant", ["g:2"]));
  expect(inside.querySelector(".filter-bar")?.textContent).not.toContain("other formations");
});

test("Clear filter moves focus to the rounds table, so it is not lost with the button", async () => {
  const host = await renderBar(filter("no plant", ["g:2"]));
  const clear = [...host.querySelectorAll("button")].find((b) => b.textContent === "Clear filter");
  await act(async () => clear?.focus());
  await act(async () => clear?.click());
  expect(document.activeElement).not.toBe(document.body);
  expect(document.activeElement).toBe(host.querySelector(".table-wrap"));
});
