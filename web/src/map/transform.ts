import type { MapFrame } from "../api";

/**
 * Maps world units to canvas pixels: bounds fitted and centred with preserved aspect, `margin` px kept clear.
 * World +y points down the canvas: the game frame is left-handed (top view: +x up, +y right), so y up would mirror the map.
 */
export function worldToCanvas(
  frame: Pick<MapFrame, "bounds">,
  width: number,
  height: number,
  margin = 0,
): (x: number, y: number) => [number, number] {
  const { min, max } = frame.bounds;
  const w = max.x - min.x;
  const h = max.y - min.y;
  const s = Math.min((width - 2 * margin) / w, (height - 2 * margin) / h);
  const ox = (width - s * w) / 2;
  const oy = (height - s * h) / 2;
  return (x, y) => [ox + (x - min.x) * s, oy + (y - min.y) * s];
}
