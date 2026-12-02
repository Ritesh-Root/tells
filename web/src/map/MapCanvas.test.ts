import { expect, test } from "vitest";
import { playerColors, roundColors } from "./MapCanvas";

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
