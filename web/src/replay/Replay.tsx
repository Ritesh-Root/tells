import { type CSSProperties, useEffect, useId, useRef, useState } from "react";
import type { MapFrame, RoundDetail, RoundEvent } from "../api";
import { drawDot, drawFloor, drawLabels, siteBlocks, useCanvas } from "../map/canvas";
import { roundColors } from "../map/MapCanvas";
import { aliveAt, positionAt } from "./interpolate";

const SPEEDS = [1, 2, 4];
const CAST_SHOWN = 3; // seconds a cast marker stays on the map
const AIM = 14; // css px length of a cast's aim tick

type Props = {
  detail: RoundDetail;
  frame: MapFrame | undefined;
  /** Palette token per lineup player of the scouted team, shared with the small multiples. */
  lineup: Map<string, string>;
  teamId: string;
  title: string;
  onClose: () => void;
};

// pre-barrier events (negative t) are already there when the replay starts at 0
const at = (e: RoundEvent) => Math.max(0, e.t);
const secs = (t: number) => `${t.toFixed(1)} s`;
const reducedMotion = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

/** Colours for the scouted team in one round: the lineup's, then free palette colours for the other active players. */
export function replayColors(
  lineup: Map<string, string>,
  detail: Pick<RoundDetail, "players">,
  teamId: string,
) {
  // only players with positions this round, so an absent lineup player does not hold a colour back
  return roundColors(
    lineup,
    detail.players.filter((p) => p.team_id === teamId && p.samples.length > 0),
  );
}

/** 2D replay of one round: players over time, kills, the plant and recent ability casts, with playback controls. */
export function Replay({ detail, frame, lineup, teamId, title, onClose }: Props) {
  const end = Math.max(0.1, detail.end_t);
  const clampT = (t: number) => Math.min(end, Math.max(0, t));
  const openingAt = clampT(detail.opening_t);
  const laterAt = clampT(detail.later_t);
  const [t, setT] = useState(0);
  const [speed, setSpeed] = useState(1);
  const [playing, setPlaying] = useState(() => !reducedMotion());
  const heading = useRef<HTMLHeadingElement>(null);
  const scrubId = useId();

  // keyboard users land on the replay, right before its controls
  useEffect(() => {
    heading.current?.focus();
  }, []);

  useEffect(() => {
    if (!playing) return;
    let last = performance.now();
    let raf = requestAnimationFrame(function step(now) {
      // clamped so a backgrounded tab resumes where it paused instead of jumping ahead
      const dt = Math.min(0.25, Math.max(0, (now - last) / 1000));
      last = now;
      setT((prev) => Math.min(end, prev + dt * speed));
      raf = requestAnimationFrame(step);
    });
    return () => cancelAnimationFrame(raf);
  }, [playing, speed, end]);

  useEffect(() => {
    if (t >= end) setPlaying(false);
  }, [t, end]);

  const ours = new Set(detail.players.filter((p) => p.team_id === teamId).map((p) => p.player_id));
  // substitutes get the palette colours the lineup leaves free, so every player in the round is distinct
  const colors = replayColors(lineup, detail, teamId);
  const visible = detail.players.filter((p) => p.samples.length > 0 && aliveAt(p.life, t));
  const aliveOurs = visible.filter((p) => p.team_id === teamId).length;

  const ref = useCanvas((pen) => {
    const tf = frame && drawFloor(pen, frame);
    if (!frame || !tf) return;
    const { ctx, token } = pen;
    const tint = (pid: string | null) =>
      token(pid && ours.has(pid) ? (colors.get(pid) ?? "--text") : "--text-faint");

    ctx.lineCap = "round";
    for (const e of detail.events) {
      if (at(e) > t) break; // events arrive sorted by t
      if (e.x == null || e.y == null) continue;
      const [x, y] = tf(e.x, e.y);
      if (e.kind === "cast" && t - at(e) <= CAST_SHOWN) {
        ctx.strokeStyle = tint(e.actor_id);
        ctx.lineWidth = 1.5;
        ctx.strokeRect(x - 3, y - 3, 6, 6);
        const len = e.vx != null && e.vy != null ? Math.hypot(e.vx, e.vy) : 0;
        if (e.vx != null && e.vy != null && len > 0) {
          const reach = AIM / (tf(1, 0)[0] - tf(0, 0)[0]); // AIM px in world units
          ctx.beginPath();
          ctx.moveTo(x, y);
          ctx.lineTo(...tf(e.x + (e.vx / len) * reach, e.y + (e.vy / len) * reach));
          ctx.stroke();
        }
      } else if (e.kind === "kill") {
        ctx.strokeStyle = tint(e.target_id);
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(x - 5, y - 5);
        ctx.lineTo(x + 5, y + 5);
        ctx.moveTo(x + 5, y - 5);
        ctx.lineTo(x - 5, y + 5);
        ctx.stroke();
      } else if (e.kind === "plant") {
        ctx.beginPath();
        ctx.moveTo(x, y - 7);
        ctx.lineTo(x + 7, y);
        ctx.lineTo(x, y + 7);
        ctx.lineTo(x - 7, y);
        ctx.closePath();
        ctx.fillStyle = token("--atk");
        ctx.fill();
        ctx.lineWidth = 1.5;
        ctx.strokeStyle = token("--bg");
        ctx.stroke();
      }
    }

    const labels: { text: string; x: number; y: number }[] = [];
    for (const p of visible) {
      const [x, y] = tf(...positionAt(p.samples, t));
      if (p.team_id === teamId) {
        drawDot(pen, x, y, tint(p.player_id));
        labels.push({ text: p.agent.slice(0, 2).toUpperCase(), x, y });
      } else {
        ctx.beginPath();
        ctx.lineWidth = 1.5;
        ctx.arc(x, y, 5, 0, Math.PI * 2);
        ctx.strokeStyle = token("--text-faint");
        ctx.stroke();
      }
    }
    drawLabels(pen, labels, siteBlocks(frame, tf));
  });

  const kills = detail.events.filter((e) => e.kind === "kill");
  const hits = detail.events.filter((e) => e.kind === "damage");
  const plant = detail.events.find((e) => e.kind === "plant");
  const marks = [...hits, ...kills, ...(plant ? [plant] : [])];
  const left = (time: number) => `${(time / end) * 100}%`;
  const timeline =
    `Timeline: ${kills.length} kills, ${hits.length} hits` +
    (plant ? `, plant at ${secs(at(plant))}` : ", no plant") +
    `; Opening at ${secs(openingAt)}, later snapshot at ${secs(laterAt)}`;

  const toggle = () => {
    if (!playing && t >= end) setT(0);
    setPlaying(!playing);
  };

  return (
    <div className="replay-view">
      <div className="replay-head">
        <h3 className="replay-title" ref={heading} tabIndex={-1}>
          {title}
        </h3>
        <button type="button" className="ctl chamfer-sm" onClick={onClose}>
          Back to setup
        </button>
      </div>
      <div className="map-frame replay-frame chamfer">
        <canvas
          ref={ref}
          className="map-canvas"
          role="img"
          aria-label={`Round ${detail.round_no} at ${Math.floor(t)} s: ${aliveOurs} of the scouted team and ${visible.length - aliveOurs} opponents alive`}
        />
      </div>
      <p className="meta replay-legend">
        Filled dots: the scouted team; hollow dots: opponents. ✕ kill, ◆ plant, small square with a tick: an
        ability cast and where it aimed. On the timeline, short ticks are hits and the two tall ticks are the
        Opening and {detail.later_t} s snapshots.
      </p>
      <div className="replay-bar chamfer">
        <button type="button" className="ctl play chamfer-sm" onClick={toggle}>
          <svg className="play-icon" viewBox="0 0 12 12" width="12" height="12" aria-hidden="true">
            {playing ? <path d="M2 1h3v10H2zM7 1h3v10H7z" /> : <path d="M2 1l9 5-9 5z" />}
          </svg>
          {playing ? "Pause" : "Play"}
        </button>
        <fieldset className="segmented chamfer-sm">
          <legend className="visually-hidden">Speed</legend>
          {SPEEDS.map((s) => (
            <button
              key={s}
              type="button"
              aria-pressed={speed === s}
              aria-label={`${s}× speed`}
              onClick={() => setSpeed(s)}
            >
              {s}×
            </button>
          ))}
        </fieldset>
        <button
          type="button"
          className="ctl chamfer-sm"
          aria-label={`Jump to Opening, ${secs(openingAt)}`}
          onClick={() => setT(openingAt)}
        >
          Opening
        </button>
        <button
          type="button"
          className="ctl chamfer-sm"
          aria-label={`Jump to ${detail.later_t} s`}
          onClick={() => setT(laterAt)}
        >
          {detail.later_t} s
        </button>
        <span className="clock">
          {secs(t)} / {secs(end)}
        </span>
      </div>
      <label htmlFor={scrubId} className="visually-hidden">
        Round time
      </label>
      <input
        id={scrubId}
        type="range"
        className="scrubber"
        min={0}
        max={end}
        step={0.1}
        value={t}
        aria-valuetext={`${secs(t)} of ${secs(end)}`}
        style={{ "--progress": left(t) } as CSSProperties}
        onChange={(e) => setT(Number(e.target.value))}
      />
      <div className="timeline" role="img" aria-label={timeline}>
        {marks.map((e, i) => (
          <span
            // biome-ignore lint/suspicious/noArrayIndexKey: marks are fixed for the round and never reorder
            key={i}
            className={`mark mark-${e.kind}`}
            style={{ left: left(at(e)) }}
          >
            {e.kind === "kill" ? "✕" : e.kind === "plant" ? "◆" : ""}
          </span>
        ))}
        <span className="mark mark-snap" style={{ left: left(openingAt) }} />
        <span className="mark mark-snap" style={{ left: left(laterAt) }} />
      </div>
      <p className="meta">
        Positions are event-sampled (about 1.6 s apart); movement between samples is interpolated.
      </p>
    </div>
  );
}
