// @vitest-environment jsdom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, test, vi } from "vitest";
import type { MapFrame } from "../api";
import {
  clearTagY,
  edgePath,
  fitBitmap,
  floorPath,
  type Pen,
  placeTags,
  tokenReader,
  useCanvas,
} from "./canvas";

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

// biome-ignore lint/suspicious/noExplicitAny: React's flag for act() outside a test renderer
(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;

function View({ paint }: { paint: (pen: Pen) => void }) {
  return createElement("canvas", { ref: useCanvas(paint) });
}

/** Mounts one canvas through `useCanvas` in jsdom, with a fake 2D context and a sized box. */
async function mountCanvas(paint: (pen: Pen) => void, tokens: Record<string, string> = {}) {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener() {}, removeEventListener() {} }));
  vi.stubGlobal("getComputedStyle", () => ({ getPropertyValue: (name: string) => tokens[name] ?? "" }));
  const proto = HTMLCanvasElement.prototype as unknown as Record<string, unknown>;
  for (const side of ["clientWidth", "clientHeight"])
    Object.defineProperty(proto, side, { configurable: true, get: () => 100 });
  const ctx = { save() {}, restore() {}, setTransform() {}, fillRect() {} };
  const realGetContext = Object.getOwnPropertyDescriptor(proto, "getContext");
  Object.defineProperty(proto, "getContext", { configurable: true, value: () => ctx });
  const host = document.body.appendChild(document.createElement("div"));
  const root = createRoot(host);
  await act(async () => root.render(createElement(View, { paint })));
  return async () => {
    await act(async () => root.unmount());
    for (const key of ["clientWidth", "clientHeight"]) delete proto[key];
    if (realGetContext) Object.defineProperty(proto, "getContext", realGetContext);
    else delete proto.getContext;
    vi.unstubAllGlobals();
    host.remove();
  };
}

test("pen font picks the face token", async () => {
  let pen: Pen | undefined;
  const unmount = await mountCanvas(
    (p) => {
      pen = p;
    },
    { "--font-display": ' "Barlow Condensed"', "--font-body": ' "Barlow", sans-serif' },
  );
  expect(pen?.font(28, 800, "display")).toBe('800 28px "Barlow Condensed"');
  expect(pen?.font(12)).toBe('400 12px "Barlow", sans-serif');
  await unmount();
});

test("canvas redraws when web fonts finish loading", async () => {
  const fonts = new EventTarget();
  Object.defineProperty(document, "fonts", { configurable: true, value: fonts });
  const paint = vi.fn();
  const unmount = await mountCanvas(paint);
  const before = paint.mock.calls.length;
  expect(before).toBeGreaterThan(0);
  fonts.dispatchEvent(new Event("loadingdone"));
  expect(paint.mock.calls.length).toBe(before + 1);
  await unmount();
  fonts.dispatchEvent(new Event("loadingdone"));
  expect(paint.mock.calls.length).toBe(before + 1);
  // drop the stub so jsdom's own (absent) property shows again
  delete (document as unknown as Record<string, unknown>).fonts;
});

test("a spawn tag that would cover a site letter moves just clear of it, away from the site", () => {
  const tag = { x: 100, y: 100, w: 30, h: 17 };
  const letter = (x: number, y: number) => ({ x, y, w: 16, h: 24 });
  // nothing in the way: unchanged
  expect(clearTagY(tag, [letter(200, 100)])).toBe(100);
  // site just above the tag: pushed down until the boxes are 2px apart (12 + 8.5 + 2 below the letter)
  expect(clearTagY(tag, [letter(105, 92)])).toBe(92 + 22.5);
  // site just below: pushed up
  expect(clearTagY(tag, [letter(95, 108)])).toBe(108 - 22.5);
  // away side blocked by another letter: the other side
  expect(clearTagY(tag, [letter(105, 92), letter(100, 130)])).toBe(92 - 22.5);
});

test("edgePath traces only the silhouette's outer edges, not the seams between walkable cells", () => {
  const segments: number[][] = [];
  let at: number[] = [];
  vi.stubGlobal(
    "Path2D",
    class {
      moveTo(x: number, y: number) {
        at = [x, y];
      }
      lineTo(x: number, y: number) {
        segments.push([...at, x, y]);
      }
    },
  );
  // two walkable cells side by side on the top row, the bottom row empty
  const frame = {
    bounds: { min: { x: 0, y: 0 }, max: { x: 200, y: 200 } },
    cell: 100,
    rows: 2,
    cols: 2,
    walkable: [1, 1, 0, 0],
  } as MapFrame;
  const tf = (x: number, y: number): [number, number] => [x, y];
  const path = edgePath(frame, tf, 200, 200);
  expect(edgePath(frame, tf, 200, 200)).toBe(path);
  expect(segments.map((s) => s.join(",")).sort()).toEqual(
    [
      "0,0,100,0", // top of cell 0
      "100,0,200,0", // top of cell 1
      "0,100,100,100", // bottom of cell 0
      "100,100,200,100", // bottom of cell 1
      "0,0,0,100", // left of cell 0
      "200,0,200,100", // right of cell 1
    ].sort(),
  );
  vi.unstubAllGlobals();
});

const clear = (
  tag: { x: number; y: number },
  w: number,
  h: number,
  c: { x: number; y: number; r: number },
) => {
  // box-circle test: the nearest point of the box to the centre must lie farther than the radius
  const nx = Math.max(tag.x - w / 2, Math.min(c.x, tag.x + w / 2));
  const ny = Math.max(tag.y - h / 2, Math.min(c.y, tag.y + h / 2));
  return Math.hypot(nx - c.x, ny - c.y) >= c.r;
};

const BIG = { w: 1000, h: 1000 };

test("placeTags keeps a clear tag at the default offset, right of its dot", () => {
  expect(placeTags([{ x: 100, y: 100, w: 20, h: 13 }], [], BIG)).toEqual([{ x: 121, y: 100 }]);
});

test("placeTags moves a tag off a site letter and off another tag", () => {
  const letter = { x: 121, y: 100, r: 14 };
  const [moved] = placeTags([{ x: 100, y: 100, w: 20, h: 13 }], [letter], BIG);
  expect(moved).not.toEqual({ x: 121, y: 100 });
  expect(clear(moved, 20, 13, letter)).toBe(true);
  // the second dot's default tag would sit on the first dot's tag
  const [a, b] = placeTags(
    [
      { x: 100, y: 100, w: 20, h: 13 },
      { x: 100, y: 106, w: 20, h: 13 },
    ],
    [],
    BIG,
  );
  expect(a).toEqual({ x: 121, y: 100 });
  const apart = Math.abs(a.x - b.x) >= 20 || Math.abs(a.y - b.y) >= 13;
  expect(apart).toBe(true);
});

test("placeTags keeps every tag when no position is free", () => {
  const dot = { x: 100, y: 100, w: 20, h: 13 };
  // a wall of site circles around the dot covers all four positions
  const walls = [
    { x: 121, y: 100, r: 14 },
    { x: 79, y: 100, r: 14 },
    { x: 100, y: 83, r: 14 },
    { x: 100, y: 117, r: 14 },
  ];
  expect(placeTags([dot, { ...dot, x: 300 }], walls, BIG)).toEqual([
    { x: 121, y: 100 },
    { x: 321, y: 100 },
  ]);
});

const inside = (t: { x: number; y: number }, w: number, h: number, b: { w: number; h: number }) =>
  t.x - w / 2 >= 0 && t.x + w / 2 <= b.w && t.y - h / 2 >= 0 && t.y + h / 2 <= b.h;

test("placeTags moves a tag that would cross the right edge to the other side of its dot", () => {
  const bounds = { w: 300, h: 200 };
  const [tag] = placeTags([{ x: 290, y: 100, w: 20, h: 13 }], [], bounds);
  expect(tag).toEqual({ x: 269, y: 100 });
  expect(inside(tag, 20, 13, bounds)).toBe(true);
});

test("placeTags clamps the default into bounds when no offset fits, and never drops a tag", () => {
  const bounds = { w: 30, h: 13 };
  // every offset leaves the 30 x 13 canvas: the default is pulled back inside
  const tags = placeTags(
    [
      { x: 15, y: 6, w: 20, h: 13 },
      { x: 29, y: 12, w: 20, h: 13 },
    ],
    [],
    bounds,
  );
  expect(tags).toHaveLength(2);
  for (const t of tags) expect(inside(t, 20, 13, bounds)).toBe(true);
});
