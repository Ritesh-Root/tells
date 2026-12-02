// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, test } from "vitest";
import type { RoundRef, Setup } from "../api";
import { SetupCard } from "./SetupCard";

// biome-ignore lint/suspicious/noExplicitAny: React's flag for act() outside a test renderer
(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;

afterEach(() => {
  document.body.innerHTML = "";
});

const member = (won: boolean | null): RoundRef => ({
  game_id: "g",
  round_no: 1,
  series_id: "s1",
  date: "2026-09-02",
  opponent: "Bravo",
  won,
  loadout_value: null,
  early_contact: false,
  opening: [],
  later: [],
});

const setup = (over: Partial<Setup>): Setup => ({
  setup_id: "2-1-2#0",
  formation: "2-1-2",
  rounds: 3,
  series: 2,
  opponents: ["Bravo", "Charlie"],
  share: 0.3,
  interval: [0.1, 0.5],
  evidence: "3/10 rounds · 2 series · 2 opponents",
  wins: 1,
  medoid: { game_id: "g", round_no: 1 },
  opening: [],
  later: [],
  op_share: 0,
  contact_between_share: 0,
  members: [member(true), member(false), member(false)],
  ...over,
});

async function render(s: Setup) {
  const host = document.body.appendChild(document.createElement("div"));
  const root = createRoot(host);
  await act(async () =>
    root.render(<SetupCard setup={s} selected={false} axisMax={0.5} onSelect={() => {}} />),
  );
  return host;
}

test("several series: share, interval whisker and evidence text", async () => {
  const host = await render(setup({}));
  expect(host.querySelector(".share")?.textContent).toBe("30%");
  expect(host.querySelector(".whisker")).not.toBeNull();
  expect(host.textContent).toContain("3/10 rounds · 2 series · 2 opponents");
  expect(host.textContent).toContain("Won 1 of 3");
});

test("one series: words instead of a percentage and whisker", async () => {
  const host = await render(
    setup({ series: 1, opponents: ["Bravo"], evidence: "seen 3 times vs Bravo, one match" }),
  );
  expect(host.querySelector(".share")).toBeNull();
  expect(host.querySelector(".whisker")).toBeNull();
  expect(host.textContent).not.toContain("%");
  expect(host.textContent?.match(/seen 3 times vs Bravo, one match/g)).toHaveLength(1);
});

test("unknown winners: counts only decided rounds", async () => {
  const host = await render(setup({ wins: 1, members: [member(true), member(false), member(null)] }));
  expect(host.textContent).toContain("Won 1 of 2 decided");
  expect(host.textContent).not.toContain("Won 1 of 3");
});
