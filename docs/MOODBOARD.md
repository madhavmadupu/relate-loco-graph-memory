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

## Decisions applied

| Idea | Where it shows up |
|---|---|
| Blueprint grid | `body` and `#graph` backgrounds in `style.css`: two stacked CSS gradient grids (24 px minor, 120 px major on the page, 30 px in the graph). No image files. |
| Calm dense panels | `.card`, `.stat`, `.warn-card`: 1 px borders, 4 to 6 px radius, no shadows. |
| Color-coded network nodes | Six kind colors plus six distinct shapes (circle person, square document, diamond decision, hexagon action, triangle claim, octagon topic) so color is never the only cue. Legend generated from the same table in `app.js`. |
| One accent | Cyan `#3ee0ff` only for focus ring, active tab, primary button, traced path and the focus node. No node kind uses it. |
| Clear hierarchy, small caps | Tabs, section headings, stat captions, severity tags and the judge mode label use uppercase with letter spacing. |
| Mono data readouts | Stat values, chips, ids, relationship paths, edge labels and table numbers use the system monospace stack. |
| Strong focus state | `:focus-visible` draws a 2 px accent outline plus a soft halo. Graph nodes get a white outline on keyboard focus. |
| Path tracing | The "Trace path" control lights the relationship path for one result and dims the rest, so a single hop chain reads cleanly on camera. |
| Restraint | No external fonts, icons or scripts. `prefers-reduced-motion` is respected. The only motion is a short border and opacity transition. |

## Not done on purpose

- No copied composition: the layout (header, stats strip, judge mode strip, graph left, tabbed results right) was designed around the three questions the product answers.
- No light theme and no theme switcher, to keep the code small.
- The boards were treated as direction. This file does not claim any specific pin was reproduced.
