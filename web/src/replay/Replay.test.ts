import { expect, test } from "vitest";
import type { RoundDetail, RoundPlayer } from "../api";
import { replayColors } from "./Replay";

const player = (player_id: string, agent: string, active: boolean): RoundPlayer => ({
  player_id,
  agent,
  name: player_id,
  team_id: "t1",
  side: "defender",
  samples: active ? [[0, 0, 0]] : [],
  life: [],
});

test("a lineup player with no samples in the round does not hold a colour back from a substitute", () => {
  const lineup = new Map(["p1", "p2", "p3", "p4", "p5"].map((id, i) => [id, `--p${i + 1}`]));
  const players = [
    player("p1", "omen", true),
    player("p2", "sova", true),
    player("p3", "jett", true),
    player("p4", "sage", true),
    player("p5", "viper", false),
    player("sub", "killjoy", true),
  ];
  const colors = replayColors(lineup, { players } as RoundDetail, "t1");
  expect(colors.get("sub")).toBe("--p5");
  expect(new Set(colors.values()).size).toBe(colors.size);
});
