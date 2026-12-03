// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, test, vi } from "vitest";
import type { MapFrame } from "../api";
import { MapCanvas } from "./MapCanvas";

// biome-ignore lint/suspicious/noExplicitAny: React's flag for act() outside a test renderer
(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;

afterEach(() => {
  document.body.innerHTML = "";
  vi.unstubAllGlobals();
});

const frame = (site_letters_verified: boolean) => ({ site_letters_verified }) as MapFrame;

async function tags(f: MapFrame | undefined) {
  // jsdom has no layout: the canvas hook only needs these to mount, and draws nothing at size 0
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener() {}, removeEventListener() {} }));
  const host = document.body.appendChild(document.createElement("div"));
  await act(async () =>
    createRoot(host).render(
      <MapCanvas frame={f} stands={[]} ghosts={[]} colors={new Map()} label="map" title="Opening" />,
    ),
  );
  return host.querySelector("figcaption")?.textContent;
}

test("a map whose site letters are unchecked says so in each panel", async () => {
  expect(await tags(frame(false))).toBe("OpeningSite letters unverified");
  expect(await tags(frame(true))).toBe("Opening");
  expect(await tags(undefined)).toBe("Opening");
});
