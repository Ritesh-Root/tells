# Tells — UI redesign (design spec)

Replaces the visual direction of the M1 slice (spec §7.3 still holds: dark-first, coach tool, no Riot or Cloud9 artwork, team names as text). Behaviour, data, layout breakpoints and copy stay as M1 built them; this changes how it looks.

## Concept

"Tactical briefing board": a pre-match intel screen in the game's own colour language. A calm, readable HUD body (navy panels, hairlines, reticle ticks) with poster energy only where it does not cost reading: the red angular header band, red slanted section tabs and slash ornaments. It must never read as a generic SaaS dashboard.

## Tokens (`web/src/styles.css`, `:root`)

| Token | Value | Role |
|---|---|---|
| `--bg` | `#0F1923` | navy field, canvas background |
| `--surface` | `#15212C` | panels, cards |
| `--surface-2` | `#1B2935` | raised: selects, table header, chips |
| `--line` | `rgba(236, 232, 225, 0.14)` | hairlines |
| `--map-floor` | `#1F2E3B` | walkable cells |
| `--map-edge` | `rgba(236, 232, 225, 0.20)` | map outline, site circles |
| `--text` | `#ECE8E1` | bone, body text |
| `--text-dim` | `#AEB6BD` | secondary text |
| `--text-faint` | `#8A96A0` | meta text; ≥ 4.5:1 on every surface and `--map-floor` |
| `--accent` | `#FF4655` | selection, focus ring, primary button, key numerals, header band |
| `--accent-press` | `#ED414F` | pressed/hover on red (navy text 4.62:1; #D93A48 gave 3.93:1) |
| `--on-accent` | `#0F1923` | any text or icon on a red fill (5.29:1); bone on red fails (2.75:1) |
| `--atk` | `#FF4655` | attacking side |
| `--def` | `#3FD9C3` | defending side |
| `--win` | `#3FD9C3` | "Won", always with the word |
| `--loss` | `#FF4655` | "Lost", always with the word |
| `--p1`…`--p5` | `#28ACDF` `#B16512` `#7DB138` `#7D5EE0` `#D15D9A` | player palette, fixed order |

The player palette passes the categorical checks on `--map-floor`, across all pairs: normal-vision ΔE ≥ 17.9 and worst CVD ΔE 10.3 (OKLab ×100), and contrast ≥ 3:1. Player colours mark identity on dots, swatches and legend; text next to them uses text tokens, never the player colour.

Red as text only at ≥ 24px or ≥ 19px bold (4.42–5.29:1 on the surfaces). Small labels stay bone or dim.

## Type

- Display: **Barlow Condensed** 600/700/800, uppercase. Used for headings, section tabs, share numerals, map site letters and the wordmark.
- Body: **Barlow** 400/500/600.
- Micro-labels, table headers, numbers, the scope breadcrumb and map tags: **JetBrains Mono** (variable), weight 500, uppercase, `letter-spacing: 0.12em`, `font-variant-numeric: tabular-nums`.
- All three are OFL-1.1, self-hosted from `@fontsource` packages pinned exactly at 5.3.0. Import only the weights listed.
- `web/THIRD_PARTY_LICENSES` carries the copyright lines and the OFL-1.1 text.

## Shapes

- **Chamfered corners:** cut the top-right and bottom-left corners by 10px using `clip-path: polygon(...)`. Applies to panels, cards, selects and buttons. Use 6px on small controls.
- **Hairline borders on clipped shapes:** draw them as a 1px inset layer, because a plain `border` is cut at the chamfers.
- **Focus:** `clip-path` also clips `outline`. Every clipped focusable shows focus inside the shape, as a 2px `--accent` inset ring (`box-shadow: inset 0 0 0 2px`). Unclipped elements keep `outline: 2px solid var(--accent); outline-offset: 2px`.
- No rounded pills, no drop shadows, no gradients. The only exception is the Codex textures.

## Signature elements

1. **Header:** a full-width bar.
   - Left: the Codex `header-band.svg` shard band behind the glyph and the "TELLS" wordmark (Barlow Condensed 800, `--on-accent` on the red block).
   - Right: the scope line as a mono breadcrumb, e.g. `TEAM // HAVEN // ON DEFENSE // 141 ROUNDS · 12 SERIES`. The `//` separators are `--accent`; the content is bone. It wraps on narrow screens.
2. **Section tabs:** "DEFENSIVE SETUPS", "POSITIONS", "ROUNDS IN THIS SETUP". Each is a red slanted tab: a parallelogram `clip-path`, Barlow Condensed 700 italic uppercase in `--on-accent`, ending with the Codex `slash.svg`.
3. **Setup cards:**
   - The formation title is in Barlow Condensed 700.
   - The share numeral is Barlow Condensed 800, 44px. The interval sits beneath it in mono 12px.
   - The whisker is `--accent` when the card is selected and `--text-dim` otherwise.
   - Evidence lines are in Barlow.
   - Agent chips: a `--p*` square swatch plus the bone agent name on `--surface-2`.
   - When selected, the card gets a 3px `--accent` left bar, a 1px `--accent` hairline, and the share numeral turns `--accent`.
4. **Map panels:**
   - A chamfered frame with reticle "+" ticks at its four corners.
   - The view tag ("OPENING · T+6.4S", "LATER · 25 S") is a red tab.
   - Floor cells in `--map-floor` (not lighter: the player palette and `--text-faint` are validated on it), with the silhouette outlined in a 1.5px bone stroke at 35% alpha.
   - Site letters in Barlow Condensed 800, 28px, bone at 50%, inside dashed `--map-edge` circles, drawn under every dot and tag.
   - "ATK" / "DEF" in mono, inside small chamfered tags: ATK in `--atk`, DEF in `--def`. Both pass contrast on `--bg`.
   - Medoid dots carry a 2px `--bg` ring and a 2-letter agent tag. Ghost dots are smaller and faint.
   - Changing the selected setup runs one 180ms red sweep line across each map panel. It does not run under `prefers-reduced-motion: reduce`.
5. **Rounds table:** mono uppercase headers in `--text-dim` on `--surface-2`; rows separated by hairlines; "WON" in `--win` and "LOST" in `--loss`, in Barlow Condensed 700 with the word always shown; "—" for an unknown result. The Replay button is a chamfered hairline button that turns red-outlined on hover.
6. **Replay:**
   - The control bar is chamfered. Play/pause is a red fill with an `--on-accent` icon.
   - Speeds (1×/2×/4×) are a chamfered segmented group; the selected one is a red fill with `--on-accent` text.
   - The scrubber has a red track and thumb.
   - Timeline marks: kill ✕ in `--loss`, plant ◆ in bone, snapshot ticks in `--text-dim`.
   - The aim tick and dots follow the existing replay code.
7. **Background:** the Codex `texture-grid.png`. It is a fixed, full-viewport layer with `mix-blend-mode: screen` at opacity 0.07 and `pointer-events: none`, and is hidden in print.
8. **Empty and error states:** the Codex `empty-state.png` as a screen-blended banner at opacity about 0.85 across the top of the empty panel, which is capped at 400 px wide. Beneath it, the reason in Barlow Condensed 700 uppercase, with the counts beneath that in Barlow.
9. **Footer:** mono 11px `--text-faint`, with the notice verbatim: "Not endorsed by Riot Games. Match data provided by GRID."

## Motion

- Hover and press transitions ≤ 120ms, on colour and border only.
- The 180ms map sweep on a setup change.
- The replay.
- Nothing else moves. Under `prefers-reduced-motion: reduce` the sweep is off and the replay never autoplays (as in M1).

## Assets

Assets are generated with the Codex CLI (`image_generation`) and hand-written SVG. They are original and contain no Riot artwork, logos or fonts. They live in `web/src/assets/`:
- `texture-grid.png`: tileable, line work on black.
- `empty-state.png`: line work on black.
- `header-band.svg`
- `glyph.svg`: the product mark; the favicon uses it too.
- `slash.svg`

Raster files are PNG, each ≤ 120 KB.

## Unchanged

- Layout breakpoints: ≥ 1680px three columns (setups | maps | rounds); 760–1679px two (setups | centre), with the rounds table under the map panels and legend in the centre column; < 760px one. Visual order always follows DOM and keyboard order. Map panels stay roughly square and sit side by side whenever each can be at least 300px wide.
- No horizontal page scroll at 320px.
- Keyboard order, accessible names, URL state, copy and the replay label all stay as M1 built them.
