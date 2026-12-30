# Room Planner: roadmap and decisions

## Decisions (made 27 Nov 2026)

| # | Question | Decision | Where it shows |
|---|---|---|---|
| 1 | Which drawing style do new users see first? | **Classic** stays the default. | `set_style(... 'classic')` in `MainWindow` |
| 2 | Keep all four styles? | **Yes:** Classic, Realistic, Blueprint and Print. | *Look* |
| 3 | Default furniture labels | **Per style:** Classic *name and size*, Realistic *no labels*, Blueprint and Print *name only*. Each style remembers the user's own change. | `STYLE_LABELS` in `room_planner.py` |
| 4 | License | **MIT** | [`LICENSE`](../LICENSE) |
| 5 | Should the realistic look go further? | **Yes, all visual ideas below, each switchable.** | README §11 and §12 |

## Decided on 30 Dec 2026

| Question | Decision |
|---|---|
| The new design | **Style 1, dark with icons down the left side**. Setting up a room must stay just as easy, and nothing may disappear |
| Nicer 3D | **Yes**, drawn by the graphics card through Qt's own OpenGL |

## Done

### Visual (Realistic style)

| Idea | How to switch it |
|---|---|
| Floor material per room: oak, dark wood, chevron, light tiles, dark slate, carpet, concrete (or automatic) | Settings of a room → *Floor material* |
| Decor items: plants (2 sizes), floor lamp, side table, floor mirror, laundry basket, plus stairs drawn with treads | Furniture library |
| Furniture colour presets (10 swatches) | Settings of a piece, under *Colour* |
| Light and shadow direction from the nearest window | *Look* → *Light from the windows* |
| Textures: wood grain, fabric weave, carpet, stone (generated, not photos) | *Look* → *Wood grain and fabric* |
| 3D view of a room or a floor: real furniture shapes, soft shadows, walls that open towards you, walking inside, click to change a piece, save picture | *3D*, Ctrl+3 |

### Features

| Feature | Where |
|---|---|
| Measure tool (drag, Shift for straight, snaps to corners) | *Measure*, key M |
| Print to PDF at a standard scale with title block and scale bar, one page per floor | *Print* with a live picture of the page, Ctrl+P |
| Several floors with tabs; rooms can be moved between floors | Names above the plan, Floors menu, settings of a room |
| Any-angle auto-arrange (45° in corners and free space for suitable pieces) | *Arrange*, tick box |
| New window: one tool at a time, furniture as pictures you can drag onto the plan, room editor with a large drawing | everywhere |

### Housekeeping

- `pytest` suite in `tests/` (arranger, plan features and the whole window), also run by the GitHub workflow.

## Ideas for later (waiting for user feedback)

| Idea | Why it might help | Effort |
|---|---|---|
| Shopping list | Price and link per item; total cost and a CSV of what is still to buy | Small |
| Fixed objects | Radiators, pillars and built-in closets as their own kind of obstacle | Medium |
| Trace a floor plan | Load a picture of an estate-agent plan, set its scale from one wall, draw rooms over it | Medium |
| Wall items and heights | TVs and shelves on the wall, furniture allowed under window sills | Medium |
| Photo textures | Real wood and fabric photos instead of generated textures | Medium |
| Look around with real models | Ready-made 3D models for a few pieces. They take space, need a licence check, and stretch badly to your sizes | Medium |
| Web version | Run in the browser (the engine works in Pyodide; the interface would need rewriting) | Large |
| Split `room_planner.py` | Items, scene, dialogs and window in separate modules once it grows further | Medium |
