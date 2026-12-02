import { type RefObject, useEffect, useRef } from "react";
import type { MapFrame } from "../api";
import { worldToCanvas } from "./transform";

const SITE_RADIUS = 2000; // world units, the analysis constant used to assign positions to sites
const MARGIN = 12; // css px kept clear around the map

/** What a paint callback draws with: a context already scaled to css px, the canvas size and its css tokens. */
export type Pen = {
  ctx: CanvasRenderingContext2D;
  width: number;
  height: number;
  token: (name: string) => string;
  font: (size: number, weight?: number) => string;
};

/** Sizes the bitmap for the css box at this devicePixelRatio; a no-op when nothing changed (a resize clears it). */
export function fitBitmap(
  canvas: { width: number; height: number },
  width: number,
  height: number,
  dpr: number,
) {
  const w = Math.round(width * dpr);
  const h = Math.round(height * dpr);
  if (canvas.width !== w) canvas.width = w;
  if (canvas.height !== h) canvas.height = h;
}

/** Css custom property reader that asks the computed style once per name. */
export function tokenReader(css: Pick<CSSStyleDeclaration, "getPropertyValue">): (name: string) => string {
  const seen = new Map<string, string>();
  return (name) => {
    let value = seen.get(name);
    if (value === undefined) {
      value = css.getPropertyValue(name).trim();
      seen.set(name, value);
    }
    return value;
  };
}

function render(canvas: HTMLCanvasElement, paint: (pen: Pen) => void) {
  // client size excludes the border, so the bitmap matches the drawable box
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  if (width === 0 || height === 0) return;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const dpr = window.devicePixelRatio || 1;
  fitBitmap(canvas, width, height, dpr);
  ctx.save(); // paint leaves no state (alpha, dashes, fonts) behind for the next frame
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const css = getComputedStyle(canvas);
  const token = tokenReader(css);
  ctx.fillStyle = token("--bg");
  ctx.fillRect(0, 0, width, height);
  paint({ ctx, width, height, token, font: (size, weight = 400) => `${weight} ${size}px ${css.fontFamily}` });
  ctx.restore();
}

/** Ref for a canvas that `paint` redraws after every render, on resize and on a devicePixelRatio change. */
export function useCanvas(paint: (pen: Pen) => void): RefObject<HTMLCanvasElement | null> {
  const ref = useRef<HTMLCanvasElement>(null);
  const latest = useRef(paint);

  useEffect(() => {
    latest.current = paint;
    if (ref.current) render(ref.current, paint);
  });

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const redraw = () => render(canvas, latest.current);
    // a devicePixelRatio change (zoom, moving to another screen) needs a sharper or smaller bitmap
    let dprQuery: MediaQueryList | null = null;
    const onDpr = () => {
      watchDpr();
      redraw();
    };
    const watchDpr = () => {
      dprQuery?.removeEventListener("change", onDpr);
      dprQuery = window.matchMedia(`(resolution: ${window.devicePixelRatio}dppx)`);
      dprQuery.addEventListener("change", onDpr);
    };
    watchDpr();
    const ro = new ResizeObserver(redraw);
    ro.observe(canvas);
    return () => {
      ro.disconnect();
      dprQuery?.removeEventListener("change", onDpr);
    };
  }, []);

  return ref;
}

type Transform = (x: number, y: number) => [number, number];

const floors = new WeakMap<MapFrame, { size: string; path: Path2D }>();

/** Walkable cells as one path, so neighbouring cells merge without seams; built once per frame and css size. */
export function floorPath(frame: MapFrame, tf: Transform, width: number, height: number): Path2D {
  const size = `${width}x${height}`;
  const hit = floors.get(frame);
  if (hit?.size === size) return hit.path;
  const path = new Path2D();
  const { min } = frame.bounds;
  const side = frame.cell * (tf(1, 0)[0] - tf(0, 0)[0]);
  for (let r = 0; r < frame.rows; r++) {
    for (let c = 0; c < frame.cols; c++) {
      if (!frame.walkable[r * frame.cols + c]) continue;
      const [x, y] = tf(min.x + c * frame.cell, min.y + (r + 1) * frame.cell);
      path.rect(x, y, side, side);
    }
  }
  floors.set(frame, { size, path });
  return path;
}

/** Map floor, sites and spawn labels; returns the world-to-canvas transform, or null when the canvas is too small. */
export function drawFloor({ ctx, width, height, token, font }: Pen, frame: MapFrame) {
  if (Math.min(width, height) <= 2 * MARGIN) return null;
  const tf = worldToCanvas(frame, width, height, MARGIN);
  const scale = tf(1, 0)[0] - tf(0, 0)[0];

  ctx.fillStyle = token("--map-floor");
  ctx.fill(floorPath(frame, tf, width, height));

  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.strokeStyle = token("--line");
  ctx.lineWidth = 1;
  ctx.setLineDash([4, 4]);
  for (const site of frame.sites) {
    const [x, y] = tf(site.x, site.y);
    ctx.beginPath();
    ctx.arc(x, y, SITE_RADIUS * scale, 0, Math.PI * 2);
    ctx.stroke();
  }
  ctx.setLineDash([]);
  ctx.fillStyle = token("--text-dim");
  ctx.font = font(20, 700);
  for (const site of frame.sites) ctx.fillText(site.label, ...tf(site.x, site.y));
  ctx.fillStyle = token("--text-faint");
  ctx.font = font(12, 600);
  ctx.fillText("ATK", ...tf(frame.spawns.attacker.x, frame.spawns.attacker.y));
  ctx.fillText("DEF", ...tf(frame.spawns.defender.x, frame.spawns.defender.y));
  return tf;
}

/** Agent initials drawn beside a player's dot, with a halo that keeps them readable over the floor. */
export function drawLabel({ ctx, token, font }: Pen, text: string, x: number, y: number) {
  ctx.textAlign = "left";
  ctx.textBaseline = "middle";
  ctx.font = font(12, 600);
  ctx.lineJoin = "round";
  ctx.lineWidth = 3;
  ctx.strokeStyle = token("--bg");
  ctx.strokeText(text, x + 9, y);
  ctx.fillStyle = token("--text");
  ctx.fillText(text, x + 9, y);
}
