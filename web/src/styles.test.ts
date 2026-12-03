import { expect, test } from "vitest";

// Vitest blanks imported CSS, so read the file itself. Typed by hand: the project has no node types.
type Fs = { readFileSync(path: URL, encoding: "utf8"): string };
const { process } = globalThis as unknown as { process: { getBuiltinModule(id: "node:fs"): Fs } };
const css = process
  .getBuiltinModule("node:fs")
  .readFileSync(new URL("./styles.css", import.meta.url), "utf8");

/** `:root` custom properties of the first `:root` block. */
function rootTokens(source: string): Map<string, string> {
  const block = source.match(/:root\s*\{([^}]*)\}/)?.[1] ?? "";
  const tokens = new Map<string, string>();
  for (const [, name, value] of block.matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)) tokens.set(name, value.trim());
  return tokens;
}

const tokens = rootTokens(css);
const hex = (name: string) => {
  const v = tokens.get(name);
  if (!v || !/^#[0-9a-f]{6}$/i.test(v)) throw new Error(`${name} is not a #rrggbb token: ${v}`);
  return v;
};

/** WCAG 2 relative luminance of a #rrggbb colour. */
function luminance(color: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = Number.parseInt(color.slice(i, i + 2), 16) / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

/** Body of every rule whose selector list matches `selector`. */
const rules = (selector: RegExp) =>
  [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)]
    .filter(([, sel]) => selector.test(sel))
    .map(([, , body]) => body);

test("contrast helper matches known WCAG values", () => {
  expect(contrast("#ffffff", "#000000")).toBeCloseTo(21, 5);
  expect(contrast("#777777", "#ffffff")).toBeCloseTo(4.48, 2);
});

test("text tokens pass AA on every surface", () => {
  for (const fg of ["--text", "--text-dim", "--text-faint"])
    for (const bg of ["--bg", "--surface", "--surface-2", "--map-floor"])
      expect(contrast(hex(fg), hex(bg)), `${fg} on ${bg}`).toBeGreaterThanOrEqual(4.5);
});

test("text on red uses --on-accent", () => {
  expect(contrast(hex("--on-accent"), hex("--accent"))).toBeGreaterThanOrEqual(4.5);
  expect(contrast(hex("--on-accent"), hex("--accent-press"))).toBeGreaterThanOrEqual(4.5);
});

test("player palette is the validated set in order", () => {
  const palette = ["--p1", "--p2", "--p3", "--p4", "--p5"].map((p) => hex(p).toUpperCase());
  expect(palette).toEqual(["#28ACDF", "#B16512", "#7DB138", "#7D5EE0", "#D15D9A"]);
});

test("clipped focusables show focus inside the shape", () => {
  for (const cls of ["chamfer", "chamfer-sm"]) {
    const bodies = rules(new RegExp(`\\.${cls}:focus-visible(?![\\w-])`));
    expect(
      bodies.some((b) => /box-shadow\s*:[^;]*inset[^;]*var\(--accent\)/.test(b)),
      `.${cls}:focus-visible`,
    ).toBe(true);
  }
});

test("texture layer never takes clicks and hides in print", () => {
  expect(rules(/(^|[\s,])\.texture\s*$/m).some((b) => /pointer-events\s*:\s*none/.test(b))).toBe(true);
  const print = css.match(/@media\s+print\s*\{([\s\S]*?)\}\s*\}/)?.[1] ?? "";
  expect(print).toMatch(/\.texture[^{]*\{[^}]*display\s*:\s*none/);
});
