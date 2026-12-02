import { expect, test } from "vitest";
import { aliveAt, positionAt } from "./interpolate";

test("positionAt holds then moves", () => {
  const s: [number, number, number][] = [
    [0, -4000, 3000],
    [10, -4000, 3000],
    [11, -3000, 3000],
  ];
  expect(positionAt(s, 5)).toEqual([-4000, 3000]);
  expect(positionAt(s, 10.5)).toEqual([-3500, 3000]);
  expect(positionAt(s, 20)).toEqual([-3000, 3000]);
});

test("positionAt clamps to the first sample before the range", () => {
  const s: [number, number, number][] = [
    [2, 100, 200],
    [4, 300, 400],
  ];
  expect(positionAt(s, -3)).toEqual([100, 200]);
});

test("aliveAt follows revive", () => {
  const life: [number, boolean][] = [
    [7, false],
    [20, true],
  ];
  expect(aliveAt(life, 10)).toBe(false);
  expect(aliveAt(life, 25)).toBe(true);
});

test("aliveAt is alive at round start", () => {
  expect(aliveAt([[7, false]], 3)).toBe(true);
  expect(aliveAt([], 50)).toBe(true);
});
