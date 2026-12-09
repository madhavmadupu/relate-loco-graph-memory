# UI moodboard

Design direction for the LOCO Graph Memory interface. These Pinterest idea pages were used for mood and direction only. No image, icon, layout or asset was downloaded, hotlinked or copied. Every shape, color and rule in the UI is written from scratch in `loco/static/` (plain HTML, CSS, JS and inline SVG, no CDN).

## Sources

- https://www.pinterest.com/ideas/data-dashboard/918935150517/
- https://www.pinterest.com/ideas/dashboard-dark-theme/929651995227/
- https://co.pinterest.com/ideas/data-visualization-inspiration/961779931792/
- https://www.pinterest.com/ideas/ui-diagram/912186616522/
- https://in.pinterest.com/ideas/ui-graphs/954632858900/
- https://www.pinterest.com/ideas/black-and-white-interface/896886019382/
- https://ph.pinterest.com/ideas/ui-panel-design/960018331022/
- https://www.pinterest.com/ideas/minimalist-electronic-interface/896289895029/

## Patterns taken from the direction

In my own words, the recurring ideas across these boards:

1. **Dark technical canvas.** Near-black blue backgrounds with a faint measuring grid, like a drafting sheet, make dense data feel calm instead of loud.
2. **Panels, not cards.** Thin hairline borders and small radii group information without shadows or decoration.
3. **Color is a code, not decoration.** In network diagrams each node type gets its own hue and, in the better ones, its own shape, so the graph reads at a glance.
4. **One strong accent.** A single bright color marks focus, the active control and the primary action. Everything else stays muted.
5. **Hierarchy by type.** Small uppercase labels with wide letter spacing for categories, larger plain text for content, monospace for numbers and identifiers.
6. **Readouts.** Counters and ids look like instrument values: monospace, tabular, compact.
7. **Generous focus states.** Interactive elements show a clear ring, which suits keyboard use and screen recordings.
8. **Nothing that does not carry data.** No gradients, glows or ornamental icons.

## Redesign, 9 Dec 2026: minimal dark

Direction for this pass: move from a cyan blueprint toward a minimal dark look (near-black neutrals, hairline cards, one violet accent, white pill buttons, large radii, tinted status pills). The brief for this pass described the target board only in words; the board page itself was not reachable through web search, so no pin was viewed and nothing was copied. Everything below is written from scratch in `loco/static/` (plain HTML, CSS, JS, inline SVG, no CDN, no fonts, no network at runtime).

| Decision | Where it shows up |
|---|---|
| Neutral near-black surfaces | `#080808` page, `#0e0e0f` cards, `#151516` and `#1d1d20` raised areas, 8% white hairlines. The faint grid stays, at 32 px and about 3% white. |
| One violet accent | `#a78bfa` for focus ring, active preset, traced path, section eyebrows and the "graph only" score. The old cyan is gone. Decision nodes moved from violet to cyan `#4fd1e6` so the accent is never a node color. |
| White pill buttons | Recall and the active tab and pressed Trace path are white with near-black text (19.8:1). Secondary buttons are hairline pills. |
| Radii 12 to 24 | Cards 24, preset cards and warning cards 18, inputs and buttons fully rounded. |
| Tinted status pills | Status, freshness and warning flags are tinted fills with colored text: amber open or aging, green done or fresh, red superseded or old or flagged, blue asserted. Kind badges carry the node shape next to the name, so color is never the only cue. |
| Lead with the three questions | Judge mode cards are phrased as questions: what context matters (1), what breaks if this changes (2), where is memory stale or contradicted (3). Card 4 is the proof and shows keyword 2 against +8 graph-only before any click. |
| Proof first in Flat vs graph | Two large readouts (2 and +8) sit above the verdict, and the contradiction item is listed first with a red tinted frame. |
| Graph legibility | Canvas sized to the container (760x520 desktop, 400x540 mobile) so labels render at about 13 px. Larger nodes, collision-aware labels (hidden labels appear on hover or focus), lighter-contrast edges, a legend with the real shapes. |
| Traced path emphasis | Traced edges turn violet and thick with violet arrowheads, traced nodes get a violet ring, everything else drops to about 18% opacity, and a bar above the graph spells out the path with a Clear trace button. |
| Spacing and hierarchy | 16 to 24 px card padding, one compact stats strip of mono pills, results flow in the page (no nested scroll) while the graph card stays sticky beside them on wide screens. |
| Accessibility | WCAG AA text contrast on every pair (muted text 7.5:1, dim text 6.1:1, violet text 7.1:1), 2 px violet focus-visible ring, roving tabindex with arrow, Home and End keys on tabs, polite status line instead of a live region over the whole panel, `prefers-reduced-motion` removes transitions and the spinner, forced-colors outlines. |
| Loading and empty states | Spinner and dimmed content while a query runs, plus empty states for no connections, nothing downstream, no keyword matches and a healthy memory. |
| Mobile | Presets collapse to one-line question rows, stats and sample queries scroll sideways, the graph switches to a portrait canvas, tabs and results stack. Checked at 390 px with no horizontal overflow. |

Still deliberately not done: no light theme or switcher (about a quarter of the described direction is light mode, skipped to keep the code small and the screenshots consistent), no web fonts (the stack asks for Inter and falls back to system fonts), no icons or illustrations.

## Original decisions (6 Dec 2026)

| Idea | Where it shows up |
|---|---|
| Blueprint grid | `body` and `#graph` backgrounds in `style.css`: two stacked CSS gradient grids (24 px minor, 120 px major on the page, 30 px in the graph). No image files. |
| Calm dense panels | `.card`, `.stat`, `.warn-card`: 1 px borders, 4 to 6 px radius, no shadows. |
| Color-coded network nodes | Six kind colors plus six distinct shapes (circle person, square document, diamond decision, hexagon action, triangle claim, octagon topic) so color is never the only cue. Legend generated from the same table in `app.js`. |
| One accent (superseded by the violet accent above) | Cyan `#3ee0ff` only for focus ring, active tab, primary button, traced path and the focus node. No node kind uses it. |
| Clear hierarchy, small caps | Tabs, section headings, stat captions, severity tags and the judge mode label use uppercase with letter spacing. |
| Mono data readouts | Stat values, chips, ids, relationship paths, edge labels and table numbers use the system monospace stack. |
| Strong focus state | `:focus-visible` draws a 2 px accent outline plus a soft halo. Graph nodes get a white outline on keyboard focus. |
| Path tracing | The "Trace path" control lights the relationship path for one result and dims the rest, so a single hop chain reads cleanly on camera. |
| Restraint | No external fonts, icons or scripts. `prefers-reduced-motion` is respected. The only motion is a short border and opacity transition. |

## Not done on purpose

- No copied composition: the layout (header, stats strip, judge mode strip, graph left, tabbed results right) was designed around the three questions the product answers.
- No light theme and no theme switcher, to keep the code small.
- The boards were treated as direction. This file does not claim any specific pin was reproduced.
