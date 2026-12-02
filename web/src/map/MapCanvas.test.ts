import { expect, test } from "vitest";
import { playerColors } from "./MapCanvas";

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
