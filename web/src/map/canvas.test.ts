import { expect, test, vi } from "vitest";
import type { MapFrame } from "../api";
import { fitBitmap, floorPath, tokenReader } from "./canvas";

test("fitBitmap resizes the bitmap only when the css size or devicePixelRatio changed", () => {
  let writes = 0;
  const canvas = {
    w: 0,
    h: 0,
    get width() {
      return this.w;
    },
    set width(v: number) {
      writes++;
      this.w = v;
    },
    get height() {
      return this.h;
    },
    set height(v: number) {
      writes++;
      this.h = v;
    },
  };
  fitBitmap(canvas, 300, 200, 2);
  expect([canvas.width, canvas.height, writes]).toEqual([600, 400, 2]);
  fitBitmap(canvas, 300, 200, 2);
  expect(writes).toBe(2);
  fitBitmap(canvas, 300, 200, 1);
  expect([canvas.width, canvas.height, writes]).toEqual([300, 200, 4]);
});

test("tokenReader reads each css token once per render", () => {
  const getPropertyValue = vi.fn((name: string) => ` ${name}-value `);
  const token = tokenReader({ getPropertyValue });
  expect([token("--bg"), token("--bg"), token("--p1")]).toEqual(["--bg-value", "--bg-value", "--p1-value"]);
  expect(getPropertyValue).toHaveBeenCalledTimes(2);
});

test("floorPath is built once per frame and canvas size", () => {
  const rects = vi.fn();
  vi.stubGlobal(
    "Path2D",
    class {
      rect = rects;
    },
  );
  const frame = {
    bounds: { min: { x: 0, y: 0 }, max: { x: 200, y: 200 } },
    cell: 100,
    rows: 2,
    cols: 2,
    walkable: [1, 0, 0, 1],
  } as MapFrame;
  const tf = (x: number, y: number): [number, number] => [x, y];
  const a = floorPath(frame, tf, 200, 200);
  expect(floorPath(frame, tf, 200, 200)).toBe(a);
  expect(rects.mock.calls).toEqual([
    [0, 0, 100, 100],
    [100, 100, 100, 100],
  ]);
  expect(floorPath(frame, tf, 300, 200)).not.toBe(a);
  expect(floorPath({ ...frame }, tf, 200, 200)).not.toBe(a);
  vi.unstubAllGlobals();
});
