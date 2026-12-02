// Mirrors position_at / alive_at in src/tells/analysis/snapshots.py, so the replay and the snapshots agree.

/** Position at `t` from [t, x, y] samples sorted by t: linear between the bracketing samples, clamped outside them. */
export function positionAt(samples: [number, number, number][], t: number): [number, number] {
  const first = samples[0];
  const last = samples[samples.length - 1];
  if (t <= first[0]) return [first[1], first[2]];
  if (t >= last[0]) return [last[1], last[2]];
  // binary search keeps samples[lo].t <= t < samples[hi].t
  let lo = 0;
  let hi = samples.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (samples[mid][0] <= t) lo = mid;
    else hi = mid;
  }
  const [t0, x0, y0] = samples[lo];
  const [t1, x1, y1] = samples[hi];
  const f = (t - t0) / (t1 - t0);
  return [x0 + (x1 - x0) * f, y0 + (y1 - y0) * f];
}

/** Alive at round start; every (t_i, alive_i) at or before `t` sets the state, so a revive turns a player back on. */
export function aliveAt(life: [number, boolean][], t: number): boolean {
  let alive = true;
  for (const [ti, a] of life) {
    if (ti > t) break;
    alive = a;
  }
  return alive;
}
