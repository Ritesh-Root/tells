import { expect, test } from "vitest";
import type { MapFrame } from "../api";
import { worldToCanvas } from "./transform";

const frame = { bounds: { min: { x: -6000, y: -6000 }, max: { x: 6000, y: 6000 } } } as MapFrame;

test("worldToCanvas keeps aspect and draws world +y down the canvas", () => {
  const tf = worldToCanvas(frame, 400, 200);
  expect(tf(-6000, -6000)).toEqual([100, 0]);
  expect(tf(6000, 6000)).toEqual([300, 200]);
});

test("worldToCanvas keeps the game's handedness (no mirror)", () => {
  // screen y is down: a positive cross product means +x turns clockwise onto +y, as in the game's top view
  const tf = worldToCanvas(frame, 400, 200);
  const [ox, oy] = tf(0, 0);
  const [ax, ay] = tf(1, 0);
  const [bx, by] = tf(0, 1);
  expect((ax - ox) * (by - oy) - (ay - oy) * (bx - ox)).toBeGreaterThan(0);
});
