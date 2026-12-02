import { expect, test } from "vitest";
import type { MapFrame } from "../api";
import { worldToCanvas } from "./transform";

test("worldToCanvas keeps aspect and flips y", () => {
  const f = { bounds: { min: { x: -6000, y: -6000 }, max: { x: 6000, y: 6000 } } } as MapFrame;
  const tf = worldToCanvas(f, 400, 200);
  expect(tf(-6000, 6000)).toEqual([100, 0]);
  expect(tf(6000, -6000)).toEqual([300, 200]);
});
