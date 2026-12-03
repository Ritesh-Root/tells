// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, test, vi } from "vitest";
import type { RoundDetail } from "../api";
import { Replay } from "./Replay";

// biome-ignore lint/suspicious/noExplicitAny: React's flag for act() outside a test renderer
(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;

afterEach(() => {
  document.body.innerHTML = "";
  vi.unstubAllGlobals();
});

test("the marker legend sits directly under the map from the first frame, before any jump", async () => {
  // jsdom has no layout: the canvas hook only needs these to mount
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
  vi.stubGlobal("matchMedia", () => ({ matches: true, addEventListener() {}, removeEventListener() {} }));
  const detail = {
    game_id: "g",
    round_no: 2,
    map: "haven",
    barrier_ts: 0,
    end_t: 60,
    winner_team_id: null,
    opening_t: 5,
    later_t: 25,
    players: [],
    events: [],
  } as RoundDetail;
  const host = document.body.appendChild(document.createElement("div"));
  await act(async () =>
    createRoot(host).render(
      <Replay
        detail={detail}
        frame={undefined}
        lineup={new Map()}
        teamId="t1"
        title="Round 2"
        onClose={() => {}}
      />,
    ),
  );
  const legend = host.querySelector(".replay-frame")?.nextElementSibling;
  expect(legend?.classList.contains("replay-legend")).toBe(true);
  expect(legend?.textContent).toContain("✕ kill");
  expect(legend?.textContent).toContain("◆ plant");
  expect(legend?.textContent).toContain("snapshot");
});
