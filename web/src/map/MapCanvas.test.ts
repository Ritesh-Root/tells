import { expect, test } from "vitest";
import type { Setup } from "../api";
import { dotColor, playerColors, roundColors, setupColors } from "./MapCanvas";

test("playerColors orders by agent, then player id, and ignores repeats", () => {
  const colors = playerColors([
    { player_id: "p9", agent: "viper" },
    { player_id: "p2", agent: "omen" },
    { player_id: "p1", agent: "viper" },
    { player_id: "p2", agent: "omen" },
  ]);
  expect([...colors]).toEqual([
    ["p2", "--p1"],
    ["p1", "--p2"],
    ["p9", "--p3"],
  ]);
});

test("roundColors keeps lineup colours and gives substitutes the unused ones, stably", () => {
  const lineup = new Map([
    ["p1", "--p2"],
    ["p2", "--p4"],
  ]);
  const players = [
    { player_id: "s9", agent: "sova" },
    { player_id: "p2", agent: "omen" },
    { player_id: "s3", agent: "jett" },
    { player_id: "p1", agent: "viper" },
    { player_id: "s1", agent: "jett" },
  ];
  const colors = roundColors(lineup, players);
  expect(colors.get("p1")).toBe("--p2");
  expect(colors.get("p2")).toBe("--p4");
  expect([colors.get("s1"), colors.get("s3"), colors.get("s9")]).toEqual(["--p1", "--p3", "--p5"]);
  expect(new Set(colors.values()).size).toBe(5);
  expect([...roundColors(lineup, [...players].reverse())].sort()).toEqual([...colors].sort());
});

const stand = (player_id: string, agent: string) => ({
  player_id,
  agent,
  name: player_id,
  has_operator: false,
  x: 0,
  y: 0,
});
const setupOf = (lineup: string[], ghosts: string[]) =>
  ({
    opening: lineup.map((id, i) => stand(id, `agent${i}`)),
    later: [],
    members: [{ opening: ghosts.map((player_id) => ({ player_id, x: 0, y: 0 })), later: [] }],
  }) as unknown as Setup;

test("playerColors never reuses a colour: past five players stay unassigned", () => {
  const colors = playerColors(["a", "b", "c", "d", "e", "f"].map((id) => stand(id, "omen")));
  expect([...colors.values()]).toEqual(["--p1", "--p2", "--p3", "--p4", "--p5"]);
  expect(colors.has("f")).toBe(false);
});

test("setupColors gives the selected setup's lineup five distinct colours when setups span more than five ids", () => {
  const a = setupOf(["a1", "a2", "a3", "a4", "a5"], []);
  const b = setupOf(["b1", "b2", "a3", "a4", "a5"], []);
  for (const s of [a, b]) {
    const colors = setupColors(s);
    expect(colors.size).toBe(5);
    expect(new Set(colors.values()).size).toBe(5);
  }
});

test("a ghost of a player outside the selected setup's lineup draws neutral", () => {
  const a = setupOf(["a1", "a2", "a3", "a4", "a5"], ["a1", "sub"]);
  expect(dotColor(setupColors(a), "sub")).toBe("--text-faint");
  expect(dotColor(setupColors(a), "a1")).toBe(setupColors(a).get("a1"));
});
