import type { ReactNode } from "react";
import type { Dot, Group, MapFrame, Stand } from "../api";
import { drawDot, drawFloor, drawLabels, siteBlocks, useCanvas } from "./canvas";

const PALETTE = ["--p1", "--p2", "--p3", "--p4", "--p5"];

/** Stable colour token per player: sorted by agent, then player id; past five players get none (never a repeat). */
export function playerColors(stands: Pick<Stand, "player_id" | "agent">[]): Map<string, string> {
  const agents = new Map<string, string>();
  for (const s of stands) if (!agents.has(s.player_id)) agents.set(s.player_id, s.agent);
  const ids = [...agents]
    .sort(([a, aa], [b, ba]) => aa.localeCompare(ba) || a.localeCompare(b))
    .map(([id]) => id);
  return new Map(ids.slice(0, PALETTE.length).map((id, i) => [id, PALETTE[i]]));
}

/** Colours of one setup: its medoid lineup only, so the five are distinct; a player may differ between setups. */
export function setupColors(setup: Pick<Group, "opening" | "later">): Map<string, string> {
  return playerColors([...setup.opening, ...setup.later]);
}

/** A player's colour token; anyone outside the lineup (e.g. a substitute's ghost) draws neutral. */
export const dotColor = (colors: Map<string, string>, playerId: string) =>
  colors.get(playerId) ?? "--text-faint";

/** One round's colours: lineup players keep theirs; the rest take unused palette colours in agent, then id order. */
export function roundColors(
  lineup: Map<string, string>,
  players: Pick<Stand, "player_id" | "agent">[],
): Map<string, string> {
  const colors = new Map<string, string>();
  for (const p of players) {
    const c = lineup.get(p.player_id);
    if (c) colors.set(p.player_id, c);
  }
  const free = PALETTE.filter((c) => ![...colors.values()].includes(c));
  const rest = players
    .filter((p) => !colors.has(p.player_id))
    .sort((a, b) => a.agent.localeCompare(b.agent) || a.player_id.localeCompare(b.player_id));
  // shortcut: past five players the extras stay unassigned and draw in the neutral fallback
  rest.forEach((p, i) => {
    if (i < free.length) colors.set(p.player_id, free[i]);
  });
  return colors;
}

type Props = {
  frame: MapFrame | undefined;
  stands: Stand[];
  ghosts: Dot[];
  colors: Map<string, string>;
  label: string;
  /** View tag over the panel, e.g. "Opening · t=6.4s". */
  title: string;
  /** Replays the sweep line whenever it changes (the selected setup's id). */
  sweep?: string;
  children?: ReactNode;
};

/** One map panel: silhouette, sites, spawns, faint member dots and the medoid's players. */
export function MapCanvas({ frame, stands, ghosts, colors, label, title, sweep, children }: Props) {
  const ref = useCanvas((pen) => {
    const tf = frame && drawFloor(pen, frame);
    if (!frame || !tf) return;
    const { ctx, token } = pen;
    const color = (pid: string) => token(dotColor(colors, pid));
    ctx.globalAlpha = 0.22;
    for (const g of ghosts) {
      const [x, y] = tf(g.x, g.y);
      ctx.fillStyle = color(g.player_id);
      ctx.beginPath();
      ctx.arc(x, y, 2.5, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;

    const labels = stands.map((s) => {
      const [x, y] = tf(s.x, s.y);
      drawDot(pen, x, y, color(s.player_id));
      return { text: s.agent.slice(0, 2).toUpperCase() + (s.has_operator ? " Op" : ""), x, y };
    });
    drawLabels(pen, labels, siteBlocks(frame, tf));
  });

  return (
    <figure className="map-panel">
      <figcaption className="view-tag">
        <span>{title}</span>
        {frame && !frame.site_letters_verified && <span className="unverified">Site letters unverified</span>}
      </figcaption>
      <div className="map-frame chamfer">
        <canvas ref={ref} className="map-canvas" role="img" aria-label={label} />
        {/* remounted per setup, so its one-shot CSS animation runs again */}
        <span key={sweep} className="sweep" aria-hidden="true" />
      </div>
      {children}
    </figure>
  );
}
