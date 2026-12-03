import { type RefObject, useEffect, useRef } from "react";
import type { MapFrame } from "../api";
import { worldToCanvas } from "./transform";

const SITE_RADIUS = 2000; // world units, the analysis constant used to assign positions to sites
const MARGIN = 14; // css px kept clear around the map

/** What a paint callback draws with: a context already scaled to css px, the canvas size and its css tokens. */
export type Pen = {
  ctx: CanvasRenderingContext2D;
  width: number;
  height: number;
  token: (name: string) => string;
  /** Canvas font in one of the page's faces (`--font-body` by default). */
  font: (size: number, weight?: number, face?: "body" | "display" | "mono") => string;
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
  const token = tokenReader(getComputedStyle(canvas));
  ctx.fillStyle = token("--bg");
  ctx.fillRect(0, 0, width, height);
  const font: Pen["font"] = (size, weight = 400, face = "body") =>
    `${weight} ${size}px ${token(`--font-${face}`)}`;
  paint({ ctx, width, height, token, font });
  ctx.restore();
}

/** Ref for a canvas that `paint` redraws after every render, on resize, on a devicePixelRatio change and once web fonts load. */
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
    // canvas text drawn before a web font arrives stays in the fallback face until the next paint
    const fonts = document.fonts as FontFaceSet | undefined;
    fonts?.addEventListener("loadingdone", redraw);
    return () => {
      ro.disconnect();
      dprQuery?.removeEventListener("change", onDpr);
      fonts?.removeEventListener("loadingdone", redraw);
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
      const [x, y] = tf(min.x + c * frame.cell, min.y + r * frame.cell);
      path.rect(x, y, side, side);
    }
  }
  floors.set(frame, { size, path });
  return path;
}

const edges = new WeakMap<MapFrame, { size: string; path: Path2D }>();

/** The silhouette's outline: each walkable cell side that borders a non-walkable cell or the grid edge. Cached like floorPath. */
export function edgePath(frame: MapFrame, tf: Transform, width: number, height: number): Path2D {
  const size = `${width}x${height}`;
  const hit = edges.get(frame);
  if (hit?.size === size) return hit.path;
  const path = new Path2D();
  const { min } = frame.bounds;
  const open = (r: number, c: number) =>
    r < 0 || c < 0 || r >= frame.rows || c >= frame.cols || !frame.walkable[r * frame.cols + c];
  const at = (r: number, c: number) => tf(min.x + c * frame.cell, min.y + r * frame.cell);
  const side = (a: [number, number], b: [number, number]) => {
    path.moveTo(...a);
    path.lineTo(...b);
  };
  for (let r = 0; r < frame.rows; r++) {
    for (let c = 0; c < frame.cols; c++) {
      if (open(r, c)) continue;
      if (open(r - 1, c)) side(at(r, c), at(r, c + 1));
      if (open(r + 1, c)) side(at(r + 1, c), at(r + 1, c + 1));
      if (open(r, c - 1)) side(at(r, c), at(r + 1, c));
      if (open(r, c + 1)) side(at(r, c + 1), at(r + 1, c + 1));
    }
  }
  edges.set(frame, { size, path });
  return path;
}

/** Reticle "+" ticks a few px inside the four corners of the canvas. */
function drawTicks({ ctx, width, height, token }: Pen) {
  const inset = 11;
  const arm = 5;
  ctx.strokeStyle = token("--text-faint");
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (const x of [inset, width - inset])
    for (const y of [inset, height - inset]) {
      // half-pixel centres keep the 1px arms crisp
      const cx = Math.round(x) + 0.5;
      const cy = Math.round(y) + 0.5;
      ctx.moveTo(cx - arm, cy);
      ctx.lineTo(cx + arm + 1, cy);
      ctx.moveTo(cx, cy - arm);
      ctx.lineTo(cx, cy + arm + 1);
    }
  ctx.stroke();
}

/** A centred box in css px. */
export type Box = { x: number; y: number; w: number; h: number };

const overlaps = (a: Box, b: Box) =>
  Math.abs(a.x - b.x) * 2 < a.w + b.w && Math.abs(a.y - b.y) * 2 < a.h + b.h;

/** Centre y for a spawn tag: unchanged when clear, else just past the letter it covers, away from it if that side is free. */
export function clearTagY(tag: Box, letters: Box[], gap = 2): number {
  const hit = letters.find((l) => overlaps(tag, l));
  if (!hit) return tag.y;
  const reach = (tag.h + hit.h) / 2 + gap;
  const away = tag.y >= hit.y ? 1 : -1;
  for (const dir of [away, -away]) {
    const y = hit.y + dir * reach;
    if (!letters.some((l) => overlaps({ ...tag, y }, l))) return y;
  }
  return tag.y;
}

/** A spawn label in a small chamfered tag, outlined and lettered in the side colour, kept off the site letters. */
function drawTag(
  { ctx, token, font }: Pen,
  text: string,
  [x, y]: [number, number],
  color: string,
  letters: Box[],
) {
  ctx.font = font(11, 500, "mono");
  ctx.letterSpacing = "1.3px";
  const w = Math.round(ctx.measureText(text).width) + 10;
  const h = 17;
  const cut = 4;
  const l = Math.round(x - w / 2) + 0.5;
  const t = Math.round(clearTagY({ x, y, w, h }, letters) - h / 2) + 0.5;
  ctx.beginPath();
  ctx.moveTo(l, t);
  ctx.lineTo(l + w - cut, t);
  ctx.lineTo(l + w, t + cut);
  ctx.lineTo(l + w, t + h);
  ctx.lineTo(l + cut, t + h);
  ctx.lineTo(l, t + h - cut);
  ctx.closePath();
  ctx.fillStyle = token("--bg");
  ctx.fill();
  ctx.strokeStyle = token(color);
  ctx.lineWidth = 1;
  ctx.stroke();
  ctx.fillStyle = token(color);
  // letter spacing trails the last glyph, so shift by half of it to stay centred
  ctx.fillText(text, l + w / 2 + 0.65, t + h / 2 + 0.5);
  ctx.letterSpacing = "0px";
}

/** Corner ticks, map floor, sites and spawn tags; returns the world-to-canvas transform, or null when the canvas is too small. */
export function drawFloor(pen: Pen, frame: MapFrame) {
  const { ctx, width, height, token, font } = pen;
  if (Math.min(width, height) <= 2 * MARGIN) return null;
  const tf = worldToCanvas(frame, width, height, MARGIN);
  const scale = tf(1, 0)[0] - tf(0, 0)[0];

  drawTicks(pen);

  ctx.fillStyle = token("--map-floor");
  ctx.fill(floorPath(frame, tf, width, height));
  // the outline gives the floor its shape; one stroke() call, so overlapping square caps never double the alpha
  ctx.strokeStyle = token("--text");
  ctx.globalAlpha = 0.35;
  ctx.lineWidth = 1.5;
  ctx.lineCap = "square";
  ctx.stroke(edgePath(frame, tf, width, height));
  ctx.globalAlpha = 1;
  ctx.lineCap = "butt";

  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.strokeStyle = token("--map-edge");
  ctx.lineWidth = 1;
  ctx.setLineDash([3, 4]);
  for (const site of frame.sites) {
    const [x, y] = tf(site.x, site.y);
    ctx.beginPath();
    ctx.arc(x, y, SITE_RADIUS * scale, 0, Math.PI * 2);
    ctx.stroke();
  }
  ctx.setLineDash([]);
  ctx.fillStyle = token("--text");
  // faint, so the player dots and agent tags drawn later read on top
  ctx.globalAlpha = 0.5;
  ctx.font = font(28, 800, "display");
  const letters: Box[] = [];
  for (const site of frame.sites) {
    const [x, y] = tf(site.x, site.y);
    ctx.fillText(site.label, x, y);
    letters.push({ x, y, w: ctx.measureText(site.label).width, h: 22 }); // 22: cap height of the 28px face
  }
  ctx.globalAlpha = 1;
  drawTag(pen, "ATK", tf(frame.spawns.attacker.x, frame.spawns.attacker.y), "--atk", letters);
  drawTag(pen, "DEF", tf(frame.spawns.defender.x, frame.spawns.defender.y), "--def", letters);
  return tf;
}

/** A medoid or replay player: a filled dot in the player's colour inside a 2px ring of the canvas background. */
export function drawDot({ ctx, token }: Pen, x: number, y: number, color: string) {
  ctx.beginPath();
  ctx.arc(x, y, 8, 0, Math.PI * 2);
  ctx.fillStyle = token("--bg");
  ctx.fill();
  ctx.beginPath();
  ctx.arc(x, y, 6, 0, Math.PI * 2);
  ctx.fillStyle = color;
  ctx.fill();
}

/** A site letter as a circle that agent tags keep clear of: 16 px covers the 28px letter's corners. */
export const siteBlocks = (frame: MapFrame, tf: Transform) =>
  frame.sites.map((site) => {
    const [x, y] = tf(site.x, site.y);
    return { x, y, r: 16 };
  });

const DOT_GAP = 11; // dot centre to the near edge of a beside tag (radius 8 plus a 3px gap)

/** Where a tag of `w`×`h` sits relative to its dot at (x, y): right (the default), left, above, below. */
const tagSpots = ({ x, y, w, h }: { x: number; y: number; w: number; h: number }) => [
  { x: x + DOT_GAP + w / 2, y },
  { x: x - DOT_GAP - w / 2, y },
  { x, y: y - DOT_GAP + 1 - h / 2 },
  { x, y: y + DOT_GAP - 1 + h / 2 },
];

const hitsCircle = (box: Box, c: { x: number; y: number; r: number }) =>
  Math.hypot(
    Math.max(box.x - box.w / 2, Math.min(c.x, box.x + box.w / 2)) - c.x,
    Math.max(box.y - box.h / 2, Math.min(c.y, box.y + box.h / 2)) - c.y,
  ) < c.r;

const insideBounds = (b: Box, { w, h }: { w: number; h: number }) =>
  b.x - b.w / 2 >= 0 && b.x + b.w / 2 <= w && b.y - b.h / 2 >= 0 && b.y + b.h / 2 <= h;

/** Pulls a tag's centre in so its whole box lies within the canvas (a box wider than the canvas centres). */
const clampInto = (b: Box, { w, h }: { w: number; h: number }): Box => ({
  ...b,
  x: Math.max(b.w / 2, Math.min(w - b.w / 2, b.x)),
  y: Math.max(b.h / 2, Math.min(h - b.h / 2, b.y)),
});

/**
 * Centre of each agent tag, in order: the first of right, left, above, below of its dot that
 * stays inside the canvas and touches no site-letter circle and no tag already placed. When none
 * is free the default (right) spot is clamped into the canvas: a tag is moved, never dropped.
 */
export function placeTags(
  dots: { x: number; y: number; w: number; h: number }[],
  blocked: { x: number; y: number; r: number }[],
  bounds: { w: number; h: number },
): { x: number; y: number }[] {
  const placed: Box[] = [];
  return dots.map((dot) => {
    const spots = tagSpots(dot).map((p) => ({ ...p, w: dot.w, h: dot.h }));
    const free = spots.find(
      (b) =>
        insideBounds(b, bounds) &&
        !blocked.some((c) => hitsCircle(b, c)) &&
        !placed.some((o) => overlaps(b, o)),
    );
    const at = free ?? clampInto(spots[0], bounds);
    placed.push(at);
    return { x: at.x, y: at.y };
  });
}

/** Agent initials beside their dots, with a halo that keeps them readable over the floor; each is placed clear of site letters and other tags. */
export function drawLabels(
  { ctx, token, font, width, height }: Pen,
  labels: { text: string; x: number; y: number }[],
  blocked: { x: number; y: number; r: number }[],
) {
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.font = font(11, 600, "mono");
  ctx.lineJoin = "round";
  ctx.lineWidth = 3;
  ctx.strokeStyle = token("--bg");
  ctx.fillStyle = token("--text");
  // +3 on the width: the halo stroke reaches 1.5px past the glyphs
  const boxes = labels.map((l) => ({ ...l, w: Math.ceil(ctx.measureText(l.text).width) + 3, h: 13 }));
  placeTags(boxes, blocked, { w: width, h: height }).forEach(({ x, y }, i) => {
    ctx.strokeText(boxes[i].text, x, y + 0.5);
    ctx.fillText(boxes[i].text, x, y + 0.5);
  });
}
