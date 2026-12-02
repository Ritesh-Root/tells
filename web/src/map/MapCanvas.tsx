import { useEffect, useRef } from "react";
import type { Dot, MapFrame, Stand } from "../api";
import { worldToCanvas } from "./transform";

const SITE_RADIUS = 2000; // world units, the analysis constant used to assign positions to sites
const MARGIN = 12; // css px kept clear around the map
const PALETTE = ["--p1", "--p2", "--p3", "--p4", "--p5"];

/** Stable colour token per player: sorted by agent, then player id. */
export function playerColors(stands: Pick<Stand, "player_id" | "agent">[]): Map<string, string> {
  const agents = new Map<string, string>();
  for (const s of stands) if (!agents.has(s.player_id)) agents.set(s.player_id, s.agent);
  const ids = [...agents]
    .sort(([a, aa], [b, ba]) => aa.localeCompare(ba) || a.localeCompare(b))
    .map(([id]) => id);
  // shortcut: a sixth player (roster change) reuses a colour; add tokens if substitutes become common.
  return new Map(ids.map((id, i) => [id, PALETTE[i % PALETTE.length]]));
}

type Props = {
  frame: MapFrame | undefined;
  stands: Stand[];
  ghosts: Dot[];
  colors: Map<string, string>;
  label: string;
};

function draw(canvas: HTMLCanvasElement, { frame, stands, ghosts, colors }: Omit<Props, "label">) {
  const css = getComputedStyle(canvas);
  const token = (name: string) => css.getPropertyValue(name).trim();
  const { width, height } = canvas.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * dpr);
  canvas.height = Math.round(height * dpr);
  const ctx = canvas.getContext("2d");
  if (!ctx || width === 0) return;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.fillStyle = token("--bg");
  ctx.fillRect(0, 0, width, height);
  if (!frame) return;

  const tf = worldToCanvas(frame, width, height, MARGIN);
  const scale = tf(1, 0)[0] - tf(0, 0)[0];
  const font = (size: number, weight = 400) => `${weight} ${size}px ${css.fontFamily}`;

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

  const color = (pid: string) => token(colors.get(pid) ?? "--text-faint");
  ctx.globalAlpha = 0.22;
  for (const g of ghosts) {
    const [x, y] = tf(g.x, g.y);
    ctx.fillStyle = color(g.player_id);
    ctx.beginPath();
    ctx.arc(x, y, 3, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.globalAlpha = 1;

  ctx.textAlign = "left";
  ctx.font = font(12, 600);
  ctx.lineJoin = "round";
  for (const s of stands) {
    const [x, y] = tf(s.x, s.y);
    ctx.beginPath();
    ctx.arc(x, y, 6, 0, Math.PI * 2);
    ctx.fillStyle = color(s.player_id);
    ctx.fill();
    ctx.lineWidth = 1.5;
    ctx.strokeStyle = token("--bg");
    ctx.stroke();
    const text = s.agent.slice(0, 2).toUpperCase() + (s.has_operator ? " Op" : "");
    ctx.lineWidth = 3; // halo keeps the label readable over the floor and other dots
    ctx.strokeText(text, x + 9, y);
    ctx.fillStyle = token("--text");
    ctx.fillText(text, x + 9, y);
  }
}

/** One map panel: silhouette, sites, spawns, faint member dots and the medoid's players. */
export function MapCanvas({ frame, stands, ghosts, colors, label }: Props) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const redraw = () => draw(canvas, { frame, stands, ghosts, colors });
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
    const ro = new ResizeObserver(redraw); // fires once on observe, so this also does the first draw
    ro.observe(canvas);
    return () => {
      ro.disconnect();
      dprQuery?.removeEventListener("change", onDpr);
    };
  }, [frame, stands, ghosts, colors]);

  return <canvas ref={ref} className="map-canvas" role="img" aria-label={label} />;
}
