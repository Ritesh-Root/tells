# Tells UI Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Restyle the M1 web UI into the "tactical briefing board" direction: navy, bone and signal red, chamfered HUD panels, red section tabs, and Codex-generated assets. Behaviour does not change.

**Architecture:** All visual tokens live on `:root` in `web/src/styles.css`. Components keep their structure and get only the class or markup changes the new shapes need. Canvas drawing reads the same tokens, plus three font-face tokens, through the existing `Pen`. Assets are static files under `web/src/assets/`, imported by Vite.

**Tech Stack:** React 19.3.1, Vite 8.3.8, TypeScript 7.0.2, Vitest 5.1.2, Biome 2.6.9, Canvas 2D. New exact-pinned runtime deps: `@fontsource/barlow@5.3.0`, `@fontsource/barlow-condensed@5.3.0`, `@fontsource-variable/jetbrains-mono@5.3.0`. All three are audited: no install scripts, 0 advisories, OFL-1.1.

**Spec:** `docs/superpowers/specs/2026-12-03-tells-ui-redesign.md` (the M1 spec `docs/superpowers/specs/2026-12-02-tells-design.md` §7.3 still binds).

## Global Constraints

- Token values, type, shapes and copy come verbatim from the redesign spec's tables and lists. Change no value.
- Text on a red fill uses `--on-accent` (`#0F1923`), never bone.
- No Riot or Cloud9 artwork, logos or fonts. Team names stay text only.
- The footer reads exactly: "Not endorsed by Riot Games. Match data provided by GRID."
- Dependencies are pinned exactly, and `web/package-lock.json` is committed.
- `web/THIRD_PARTY_LICENSES` lists the Barlow (2017 The Barlow Project Authors) and JetBrains Mono (2020 The JetBrains Mono Project Authors) copyright lines and the OFL-1.1 text. No credit appears in the UI.
- Never commit screenshots. They contain licensed match data, so keep them under the session scratchpad only.
- Never stage with `git add -A` or `git add .`. No AI attribution or Co-Authored-By trailers. Commit locally, never push.
- Before every commit, these must pass with pristine output:
  - `uv run ruff check . && uv run pytest -q && npm --prefix web run check`
  - `scripts/check-no-data.sh --all`
- Before grepping, try `graphify query "<question>"`.

## Review Focus

1. **Focus clipping:** `clip-path` clips `outline`, so a keyboard user tabbing to a chamfered card, select, button or Replay control must still see a 2px `--accent` focus ring inside the shape. Owned by Task 1, which adds a CSS test plus the keyboard screenshot check.
2. **Late web fonts:** a canvas painted before the web fonts finish loading must redraw when they arrive, or site letters and tags stay in the fallback font. Owned by Task 2 (`document.fonts` `loadingdone` test).
3. **Narrow screens:** at 320px the header band, breadcrumb and red tabs must wrap or shrink, never scroll horizontally. Owned by Task 1's 320px screenshot.
4. **Background layer:** the fixed texture layer must never take clicks or appear in print. Owned by Task 1 (`pointer-events: none`; `@media print` hides it).
5. **Reduced motion:** the map sweep must not run, and the replay must not autoplay, under `prefers-reduced-motion: reduce`. Owned by Task 2.

---

### Task 1: Tokens, fonts, assets and the app shell

**Files:**
- Create:
  - `web/src/assets/{texture-grid.webp,empty-state.webp,header-band.svg,glyph.svg,slash.svg}` (copy from the controller's approved set at `.superpowers/sdd/2026-12-03-tells-ui-redesign/assets/`)
  - `web/THIRD_PARTY_LICENSES`
  - `web/src/styles.test.ts`
- Modify:
  - `web/package.json`, `web/package-lock.json`
  - `web/src/main.tsx` (font imports)
  - `web/index.html` (favicon → glyph)
  - `web/src/styles.css`
  - `web/src/App.tsx` (header markup, section tabs, empty/error state markup)
  - `web/src/setups/SetupCard.tsx`, `web/src/setups/SetupList.tsx`
  - `web/src/evidence/EvidenceList.tsx`
- Test: `web/src/styles.test.ts`; existing `App.test.tsx` and `SetupCard.test.tsx` must keep passing.

**Interfaces:**
- Produces:
  - CSS tokens:
    - every token in the spec's table;
    - `--font-body: "Barlow", system-ui, sans-serif`
    - `--font-display: "Barlow Condensed", "Barlow", system-ui, sans-serif`
    - `--font-mono: "JetBrains Mono Variable", ui-monospace, monospace`
  - Utility classes:
    - `.chamfer`: 10px cut, top-right and bottom-left.
    - `.chamfer-sm`: 6px cut.
    - `.tab`: red slanted section tab ending in the slash ornament.
  - Task 2 relies on the tokens and the font tokens.

- [ ] **Step 1: Write the failing test `web/src/styles.test.ts`.**
  It reads `styles.css` as text (`fs.readFileSync` with `new URL("./styles.css", import.meta.url)`) and parses the `:root` custom properties. A small regex is enough.
  - `test("text tokens pass AA on every surface")`: WCAG contrast ≥ 4.5 for each of `--text`, `--text-dim`, `--text-faint` on each of `--bg`, `--surface`, `--surface-2`, `--map-floor`.
  - `test("text on red uses --on-accent")`: contrast(`--on-accent`, `--accent`) ≥ 4.5 and contrast(`--on-accent`, `--accent-press`) ≥ 4.5.
  - `test("player palette is the validated set in order")`: `--p1`..`--p5` equal `#28ACDF #B16512 #7DB138 #7D5EE0 #D15D9A`, compared case-insensitively.
  - `test("clipped focusables show focus inside the shape")`: the stylesheet has a `:focus-visible` rule for `.chamfer` and `.chamfer-sm` that sets an inset `box-shadow` with `var(--accent)`.
  - `test("texture layer never takes clicks and hides in print")`: the `.texture` rule contains `pointer-events: none`, and an `@media print` block hides `.texture`.

  Contrast helper: sRGB relative luminance, then `(L1 + 0.05) / (L2 + 0.05)`. Keep it in the test file.

- [ ] **Step 2: Run the test and confirm it fails.**
  Run: `npm --prefix web exec vitest run src/styles.test.ts`
  Expected: FAIL. The old tokens fail the palette and `--on-accent` tests, and the `.chamfer` and `.texture` rules are missing.

- [ ] **Step 3: Install the fonts and add the licence file.**
  - Install: `npm --prefix web install --save-exact @fontsource/barlow@5.3.0 @fontsource/barlow-condensed@5.3.0 @fontsource-variable/jetbrains-mono@5.3.0`
  - In `main.tsx`, import only these: `@fontsource/barlow/{400,500,600}.css`, `@fontsource/barlow-condensed/{600,700,800}.css`, `@fontsource/barlow-condensed/700-italic.css`, `@fontsource-variable/jetbrains-mono`.
  - Write `web/THIRD_PARTY_LICENSES`: both copyright lines, then the full OFL-1.1 text, copied from the installed packages' LICENSE files.

- [ ] **Step 4: Restyle the shell to the spec.**
  - Copy the five assets into `web/src/assets/`.
  - Replace the `:root` tokens with the spec's table plus the three font tokens.
  - Implement the spec's signature elements 1, 2, 3, 5, 7, 8 and 9: header band and breadcrumb, section tabs, setup cards, rounds table, background texture, empty/error states, footer.
  - Chamfer technique: an element with `clip-path` gets its hairline from an inset `box-shadow` or a 1px padding layer, never a `border`.
  - Use `<img>` for assets, with an `alt` only for the glyph ("Tells"); decorative images get `alt=""`.
  - Keep all existing text content and accessible names. Tests that assert text must not change. Case changes are CSS `text-transform` only.

- [ ] **Step 5: Run the gate and the visual checks.**
  - Run: `npm --prefix web run check`
  - Expected: biome clean, tsc clean, all vitest tests pass, including the 5 new ones.
  - Then build and serve: `npm --prefix web run build && uv run tells serve --no-browser --port 8799`.
  - Screenshot FlyQuest Red / Haven at 320, 390, 768 and 1280 px wide.
  - Tab through team select → map select → cards → Replay buttons and screenshot the focus ring on a card and on a Replay button.
  - Expected:
    - no horizontal scroll at any width;
    - the focus ring is visible inside the chamfer;
    - the header band, tabs and cards match the spec.
  - Screenshots go to the scratchpad only. Stop the server.

- [ ] **Step 6: Commit.**
  ```bash
  git add web/package.json web/package-lock.json web/THIRD_PARTY_LICENSES web/index.html web/src/main.tsx web/src/styles.css web/src/styles.test.ts web/src/App.tsx web/src/setups/SetupCard.tsx web/src/setups/SetupList.tsx web/src/evidence/EvidenceList.tsx web/src/assets
  git commit -m "feat: tactical briefing theme for the app shell"
  ```

### Task 2: Map canvases and replay in the new theme

**Files:**
- Modify:
  - `web/src/map/canvas.ts` (Pen font faces, floor and site drawing, spawn tags, reticle ticks, redraw on font load)
  - `web/src/map/MapCanvas.tsx` (view-tag tab, sweep overlay)
  - `web/src/replay/Replay.tsx` (control bar, segmented speeds, scrubber, timeline marks)
  - `web/src/styles.css` (map panel, sweep, replay control styles only)
- Test:
  - `web/src/map/canvas.test.ts` (font faces; redraw on `loadingdone`)
  - `web/src/map/MapCanvas.test.ts` (the existing colour tests keep passing)

**Interfaces:**
- Consumes: Task 1's tokens `--font-body`, `--font-display`, `--font-mono`, `--accent`, `--on-accent`, `--atk`, `--def`, `--map-floor`, `--map-edge`, `--p1`..`--p5`.
- Produces: `Pen.font: (size: number, weight?: number, face?: "body" | "display" | "mono") => string`. The default face is `"body"`. The family is read via `token("--font-<face>")`.

- [ ] **Step 1: Write the failing tests in `canvas.test.ts`.**
  - `test("pen font picks the face token")`: with a stubbed `getComputedStyle` that returns `--font-display: "Barlow Condensed"`, `font(28, 800, "display")` equals `'800 28px "Barlow Condensed"'`. `font(12)` uses `--font-body` with weight 400.
  - `test("canvas redraws when web fonts finish loading")`:
    - stub `document.fonts` as an `EventTarget`;
    - mount `useCanvas` with a paint spy;
    - dispatch `new Event("loadingdone")` on it;
    - the spy is called again;
    - after unmount, the listener is removed: a further dispatch does not call the spy.

- [ ] **Step 2: Run the tests and confirm they fail.**
  Run: `npm --prefix web exec vitest run src/map/canvas.test.ts`
  Expected: FAIL. `font` ignores the face, and there is no fonts listener.

- [ ] **Step 3: Implement.**
  - `Pen.font` takes the face parameter, as in the Interfaces block.
  - `useCanvas` listens for `loadingdone` on `document.fonts` when it exists, and removes the listener on cleanup.
  - Draw the map per the spec's signature element 4:
    - site letters in `font(28, 800, "display")`;
    - ATK/DEF tags in `font(11, 500, "mono")` inside small chamfered tag boxes, in `--atk`/`--def`;
    - dashed site circles in `--map-edge`;
    - reticle "+" ticks at the four frame corners;
    - medoid dots with a 2px `--bg` ring;
    - agent tags in `font(11, 600, "mono")`.
  - In `MapCanvas.tsx`:
    - The view tag ("Opening · t=…", "Later · 25 s") becomes a red tab, keeping the same text content.
    - Add a sweep overlay element, keyed on the selected setup id, that runs one 180ms red line across the panel. CSS animation only, and none under `prefers-reduced-motion: reduce`.
  - Restyle the replay per the spec's signature element 6. Keep every control's accessible name, the keyboard behaviour and the reduced-motion no-autoplay behaviour unchanged.

- [ ] **Step 4: Run the gate and the visual checks.**
  - Run: `npm --prefix web run check`. Expected: all pass, including the 2 new tests.
  - Build and serve on `--port 8799`.
  - Screenshot at 1280 and 390 px:
    - Haven setups with a selected card;
    - mid-sweep, with any reduced-motion emulation off;
    - an open replay paused at about 20 s.
  - Then emulate `prefers-reduced-motion: reduce` and confirm there is no sweep and no autoplay.
  - Expected: site letters render in the condensed display face; player colours are distinct and match the legend.
  - Screenshots go to the scratchpad only. Stop the server.

- [ ] **Step 5: Commit.**
  ```bash
  git add web/src/map/canvas.ts web/src/map/canvas.test.ts web/src/map/MapCanvas.tsx web/src/replay/Replay.tsx web/src/styles.css
  git commit -m "feat: map and replay in the tactical briefing theme"
  ```
