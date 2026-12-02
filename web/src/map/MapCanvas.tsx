import type { Dot, MapFrame, Stand } from "../api";
import { drawFloor, drawLabel, useCanvas } from "./canvas";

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

/** One map panel: silhouette, sites, spawns, faint member dots and the medoid's players. */
export function MapCanvas({ frame, stands, ghosts, colors, label }: Props) {
  const ref = useCanvas((pen) => {
    const tf = frame && drawFloor(pen, frame);
    if (!tf) return;
    const { ctx, token } = pen;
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

    for (const s of stands) {
      const [x, y] = tf(s.x, s.y);
      ctx.beginPath();
      ctx.arc(x, y, 6, 0, Math.PI * 2);
      ctx.fillStyle = color(s.player_id);
      ctx.fill();
      ctx.lineWidth = 1.5;
      ctx.strokeStyle = token("--bg");
      ctx.stroke();
      drawLabel(pen, s.agent.slice(0, 2).toUpperCase() + (s.has_operator ? " Op" : ""), x, y);
    }
  });

  return <canvas ref={ref} className="map-canvas" role="img" aria-label={label} />;
}
