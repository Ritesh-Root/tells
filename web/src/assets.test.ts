import { expect, test } from "vitest";

// Typed by hand: the project has no node types.
type Fs = { readdirSync(path: URL): string[]; readFileSync(path: URL, encoding: "utf8"): string };
const { process } = globalThis as unknown as { process: { getBuiltinModule(id: "node:fs"): Fs } };
const fs = process.getBuiltinModule("node:fs");
const dir = new URL("./assets/", import.meta.url);

// SVGs are served from our origin, so an inline script, an event handler or a remote reference would run or load with it
test("svg assets carry no script, style, import, foreignObject, event handler or remote link", () => {
  const svgs = fs.readdirSync(dir).filter((name) => name.endsWith(".svg"));
  expect(svgs.length).toBeGreaterThan(0);
  for (const name of svgs)
    expect(fs.readFileSync(new URL(name, dir), "utf8"), name).not.toMatch(
      /<script|<style|@import|foreignObject|\son\w+=|href=["']?https?:|url\(\s*["']?https?:/i,
    );
});
