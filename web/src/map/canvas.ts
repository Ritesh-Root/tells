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

function render(canvas: HTMLCanvasElement, paint: (pen: Pen) => void) {
  // client size excludes the border, so the bitmap matches the drawable box
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  if (width === 0 || height === 0) return;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * dpr);
  canvas.height = Math.round(height * dpr);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const css = getComputedStyle(canvas);
  const token = (name: string) => css.getPropertyValue(name).trim();
  ctx.fillStyle = token("--bg");
  ctx.fillRect(0, 0, width, height);
  paint({ ctx, width, height, token, font: (size, weight = 400) => `${weight} ${size}px ${css.fontFamily}` });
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

/** Map floor, sites and spawn labels; returns the world-to-canvas transform, or null when the canvas is too small. */
export function drawFloor({ ctx, width, height, token, font }: Pen, frame: MapFrame) {
  if (Math.min(width, height) <= 2 * MARGIN) return null;
  const tf = worldToCanvas(frame, width, height, MARGIN);
  const scale = tf(1, 0)[0] - tf(0, 0)[0];

  // walkable cells as one path, so neighbouring cells merge without seams
  const floor = new Path2D();
  const { min } = frame.bounds;
  const side = frame.cell * scale;
  for (let r = 0; r < frame.rows; r++) {
    for (let c = 0; c < frame.cols; c++) {
      if (!frame.walkable[r * frame.cols + c]) continue;
      const [x, y] = tf(min.x + c * frame.cell, min.y + (r + 1) * frame.cell);
      floor.rect(x, y, side, side);
    }
  }
  ctx.fillStyle = token("--map-floor");
  ctx.fill(floor);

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
