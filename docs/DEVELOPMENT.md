# Room Planner: developer notes

Everything you need to change the program. The user guide is the [README](../README.md).

## Project layout

```
room_planner/
├── README.md              user guide (pictures in docs/images/)
├── LICENSE                MIT
├── requirements.txt       PySide6>=6.5
├── run.bat / run.sh       start from source (create .venv on the first run)
├── build_windows.bat      build dist\RoomPlanner.exe
├── build_linux.sh         build dist/RoomPlanner
├── src/                   the program
│   ├── room_planner.py    window, plan items, floors, measuring, files, undo  (~3900 lines)
│   ├── arranger.py        geometry and the auto-arrange engine (incl. 45°), no Qt      (~1200 lines)
│   ├── styles.py          drawing styles, floor materials, textures, furniture painters (~1100 lines)
│   ├── ui.py              the look (colours, icons, style sheet) and the building blocks of the panels
│   ├── furniture3d.py     furniture, walls, doors and windows as 3D shapes, no Qt
│   ├── gl_view.py         draws them with the graphics card: camera, light, shadows, materials
│   ├── view3d.py          the 3D view in the window, and the simple drawing without OpenGL
│   ├── pdf_export.py      Print: options, page preview, standard scales, title block
│   ├── check/up/down.png  small pictures for the style sheet
│   └── templates/         plans bundled into the program (File → New from template)
├── tests/                 pytest: arranger (no Qt), plan features and the whole window (Qt offscreen)
├── packaging/
│   └── RoomPlanner.spec   PyInstaller recipe used by both build scripts and GitHub
├── tools/
│   ├── make_templates.py      rebuilds the furnished home templates (incl. the two-storey house)
│   └── make_readme_images.py  regenerates every picture in docs/images/
├── docs/
│   ├── DEVELOPMENT.md     this file
│   ├── ROADMAP.md         ideas and open decisions
│   ├── github-setup.md    step-by-step: put the project on GitHub with automatic builds
│   └── images/            README pictures (generated)
└── .github/workflows/build.yml   builds Windows + Linux on every push; Releases on version tags
```

Generated folders that are never committed: `.venv/`, `.build-venv/`, `build/`, `dist/`.

## How `room_planner.py` is organised

| Part | Role |
|---|---|
| `PRESETS` | The furniture library: name, label, width, depth |
| `Units`, `LenSpin` | cm/m display and length input fields |
| `FloorItem`, `RoomItem`, `RoomLabel`, `DimItem` | Walls and floors, room selection and dragging, name tags, wall lengths |
| `OpeningItem` | Doors, doorways, windows and outlets, and the link to a neighbouring room |
| `FurnitureItem` | A piece of furniture: drawing (Classic style), clearance zones, lock, red-state reasons |
| `FocusOverlay` | Dims everything except the focused room |
| `MeasureItem` | The measuring tape (line + length label) |
| `PlannerScene` | Holds rooms, openings and furniture; floors (`levels`, `level`, `active_rooms()`, `set_level()`); snapping; collision checks; theme and realistic options; save/load to a dict |
| `PlannerView` | Zoom, pan, keyboard shortcuts, measure mode, grid background |
| `RoomEditor`, `PolyPreview` | The room editor in the panel, and the large drawing beside it |
| `Piece`, `furniture_picture`, `render_layout` | Small pictures for the furniture library and the layouts, drawn by the same painters as the plan |
| `ArrangeWorker` | Runs the arranger in a background thread |
| `MainWindow` | The window (below), undo/redo, files, templates, measuring, 3D, print |
| `example_floor()`, `main()` | The example floor, and start-up including `--selftest` |

## How the window is built

`_build_window` makes the frame, `_build_actions` the menus and shortcuts, `_build_pages` the panels, `_build_inspector` the settings of the chosen thing.

- **Tools:** `Rail` (in `ui.py`) shows the tools. `set_tool(name)` opens the page `tool_pages[name]` and puts the plan, the 3D view, the paper or the room drawing in `self.stage`.
- **Add a panel:** write a `_..._page()` that returns a `Page`, add it to `tool_pages`, and add its name and icon to the `Rail` and `ui.ICONS`.
- **Inspector:** lies on top of the plan, so the plan never changes size. `refresh_inspector()` fills it, `place_inspector()` shows it, but not while a mouse button is down. `view.covered` tells `fit_rect()` how much of the plan it hides.
- **Fields:** `ui.fields()` lays out a name above each field; `ui.show_field()` hides both.
- **After every change** `on_modified()` runs. It also redraws the 3D view and the paper (`refresh_stage()`).

## Drawing styles (`styles.py`)

A `Theme` holds every colour the program draws plus three switches: `floor_kind` (`grid`, `material`, `plain`), and `furniture` (`classic`, `realistic`, `line`). The scene keeps the current theme in `scene.theme`; every `paint()` method reads its colours from there.

- **Add a style:** add a `Theme(...)` to `THEMES`. It appears in the menu and under *Look* automatically.
- **Change how a piece looks in the Realistic style:** edit `_RealisticPainter._<label>` (for example `_bed`, `_sofa`). Every method draws in the item's local coordinates: centre at (0, 0), width along x, the back at `-d/2`, the front at `+d/2`.
- **Line styles (Blueprint, Print):** `_LinePainter.paint()` holds one small symbol per label.
- **Floors:** `paint_floor()` draws one of `FLOOR_MATERIALS` (a room setting); `'auto'` picks tiles for `TILED_ROOMS` and oak elsewhere. Add a material with a key in `FLOOR_MATERIALS`, a branch in `paint_floor()`, a colour in `view3d.FLOOR_COLOURS`, and for 3D a number in `furniture3d.FLOORS` with its pattern in `gl_view.FLOOR_FRAGMENT`.
- **Realistic options:** `RealisticOptions` (`textures`, `window_light`) lives on the scene. Textures are generated once by `texture()` and tiled with `texture_brush()`. The light direction comes from `PlannerScene.light_at()` (nearest window of the item's room) and is turned into the item's local frame before painting.
- **Colour presets:** `SWATCHES` (shown in the furniture inspector).

User settings (`QSettings`), not part of a plan: `style`, `labels/<style>` (defaults in `STYLE_LABELS`), `realistic/textures`, `realistic/window_light`, `arrange/any_angle`, `inspector/more`, `last_file`.

## Floors, measuring, 3D and PDF

- **Floors:** every `RoomItem` has a `level` (index into `scene.levels`). Openings and furniture belong to a room and so to its floor. `scene.set_level()` hides everything on other floors (`apply_level_visibility()`); snapping, door links (`OpeningItem.link`), the room list, `room_at()`, `floor_bounds()` and collisions only look at the same floor.
- **Measuring:** `PlannerView.measuring` turns dragging into measuring; the scene's `MeasureItem` draws the line. Points snap to room corners within 12 screen pixels.
- **3D:** `MainWindow.update_3d()` collects rooms, openings and furniture; `view3d.build_scene()` turns them into `Part`s, which are boxes and posts with rounded edges (`furniture3d.py`). `gl_view.Renderer` sends them to the graphics card once and draws them all with one call per shape, first into a shadow map, then into the picture. The picture is made off screen and painted like any image, so showing and saving use the same code.
- **3D without OpenGL 3.3:** `gl_view.available()` is false, and `RoomView3D` paints `view3d.build_model()` (flat faces and boxes from `view3d.HEIGHTS`) instead. That is also what happens on Qt's *offscreen* platform.
- **Print:** `MainWindow._for_print()` sets style, labels, wall lengths and the floor, and puts everything back afterwards. `pdf_export.export_pdf()` writes the file and `preview()` draws one page on the screen, both through `_page()`, at the largest of `SCALES` that fits. `scene.text_scale` enlarges the screen-size labels (room tags, wall lengths) for the printer's resolution.

## File format (version 3)

A plan is a plain JSON file, easy to edit or to generate with a script.

```json
{
  "version": 3,
  "units": "cm",
  "floors": ["Ground floor", "First floor"],
  "rooms": [
    {"id": 1, "name": "Bedroom", "type": "Bedroom", "dims": true, "x": 0, "y": 0, "floor": 1, "material": "carpet",
     "sides": [[335, "R"], [361, "R"], [107, "L"], [24, "R"], [220, "R"], [25, "L"], [8, "R"], [360, "R"]]}
  ],
  "openings": [
    {"id": 2, "room": 1, "edge": 4, "offset": 136, "width": 84, "kind": "door", "hinge": "left", "swing": "in"},
    {"id": 3, "room": 1, "edge": 0, "offset": 23,  "width": 10, "kind": "outlet"}
  ],
  "furniture": [
    {"id": 10, "room": 1, "name": "Bed 140x200", "cat": "bed", "w": 140, "d": 200,
     "x": 100, "y": 110, "rot": 0, "color": "#6f8fc4", "locked": false, "front": 90}
  ]
}
```

`units` is the display unit (`"cm"` or `"m"`); every length in the file is in centimetres either way.

| Rooms | Meaning |
|---|---|
| `id` | Unique number, referenced by openings and furniture |
| `name`, `type` | Display name; one of Bedroom, Living room, Office, Dining room, Kitchen, Hallway, Bathroom, Other |
| `sides` | `[length, turn]` pairs. `turn` (`"R"`/`"L"`) applies after that side; the last turn is ignored. The first side heads right |
| `x`, `y` | Position on the floor (cm). The outline is first shifted so its smallest x and y are 0 |
| `dims` | `true` to draw the wall lengths (optional) |
| `floor` | Index into `floors` (optional, default 0) |
| `material` | Floor material: `oak`, `walnut`, `chevron`, `tiles`, `slate`, `carpet`, `concrete` (optional, default `auto`) |

| Openings | Meaning |
|---|---|
| `room` | The room's `id` |
| `edge` | Wall number: the index of the side in `sides` (rectangles: 0 top, 1 right, 2 bottom, 3 left) |
| `offset` | Distance in cm from the start of that wall (in walking direction) to the start of the opening |
| `width` | Opening width in cm |
| `kind` | `door`, `doorway`, `window` or `outlet` |
| `hinge`, `swing` | Doors only: `left`/`right`, `in`/`out` |

| Furniture | Meaning |
|---|---|
| `room` | The room's `id` |
| `name`, `cat` | Display name and label: `bed`, `nightstand`, `wardrobe`, `dresser`, `desk`, `chair`, `bookshelf`, `sofa`, `armchair`, `tv`, `coffee_table`, `dining_table`, `storage`, `counter`, `appliance`, `toilet`, `sink`, `bath`, `rug`, `plant`, `lamp`, `side_table`, `mirror`, `basket`, `other` |
| `w`, `d` | Width and depth in cm |
| `x`, `y` | Centre position on the floor in cm |
| `rot` | Degrees clockwise on screen; at 0 the front points down; any angle |
| `color` | Hex colour |
| `locked` | `true` keeps it fixed during auto-arrange |
| `front`, `side`, `around` | Clearance overrides in cm (left out when equal to the default) |

`floors` is a list of names; a plan without it (version 2) opens on one floor called *Ground floor*. Unknown fields are ignored and missing optional fields get defaults, so older plans keep opening.

## Using the arrange engine on its own

`arranger.py` has no Qt dependency, so it can be scripted and tested directly:

```python
import sys; sys.path.insert(0, 'src')
from arranger import Arranger, Spec, poly_from_sides

poly, error = poly_from_sides([[400, 'R'], [350, 'R'], [400, 'R'], [350, 'R']])
openings = [dict(kind='door', edge=2, offset=280, width=90, into=True),
            dict(kind='window', edge=0, offset=140, width=120)]
items = [Spec(1, 'Double bed', 'bed', 140, 200),
         Spec(2, 'Nightstand', 'nightstand', 45, 40),
         Spec(3, 'Wardrobe', 'wardrobe', 100, 60)]

result = Arranger(poly, openings, items, 'Bedroom', seed=0, time_limit=3.0, any_angle=False).run()
print(result.quality, result.warnings)
for item_id, (x, y, rotation) in result.placements.items():
    print(item_id, round(x), round(y), rotation)
```

`Spec` also takes `fixed=(x, y, rot)` for locked items and `front=`, `side=`, `around=` for clearance overrides. `result.unplaced` lists the ids that did not fit. With `any_angle=True`, labels in `DIAGONAL` also try 45° poses (`corner_poses()`, and free poses at 45°/135°). `front_vec()`, `lat_vec()` and `rot_for_front()` work for any angle, and the zones of diagonal items are their bounding boxes (`oriented_aabb()`).

## Common changes

| Change | Where |
|---|---|
| Add a library item | A line in `PRESETS` (`room_planner.py`) |
| Add a furniture label | `CATEGORIES` (name and colour) and `RULES` (placement, clearances; `corner=True` to like corners) in `arranger.py`; add it to `DIAGONAL` if it may stand at 45°; if it attaches to another piece, also `attached_poses` and `build_order`. Give it a `_<label>` method in `_RealisticPainter`, a symbol in `_LinePainter`, a shape in `furniture3d.BUILD` and a height in `view3d.HEIGHTS` |
| How a piece looks in 3D | Its function in `furniture3d.py`: width along x, back at `-d/2`, front at `+d/2`, z up |
| Default clearances or placement | `RULES` in `arranger.py` |
| Room types and their behaviour | `ROOM_TYPES` in `arranger.py` |
| How layouts are scored | `Arranger.score` |
| Wall thickness, outlet strip depth | `EXT_WALL`, `INT_WALL`, `OUTLET_DEPTH` in `arranger.py` |
| A new menu action | Create it with `_act(...)` in `_build_actions` and add it to a menu |
| Template opened on the first start | `DEFAULT_TEMPLATE` at the top of `room_planner.py` |
| A new template | Save a plan into `src/templates/`, or add a home to `tools/make_templates.py` and run it |

## Tools

Both tools run the real program in a hidden window (Qt's *offscreen* platform). For the 3D pictures `make_readme_images.py` starts itself once more with the normal platform, because OpenGL needs it. They use a throwaway settings file (`tools/.scratch-settings.ini`), so your own style and last-opened plan stay untouched.

```bash
.venv/Scripts/python tools/make_templates.py        # rebuild Studio / Two-bedroom / Family house
.venv/Scripts/python tools/make_readme_images.py    # rebuild docs/images/*.png
```

(Use `.venv/bin/python` on Linux.) Re-run `make_readme_images.py` after any visual change so the README stays accurate. On Windows it points Qt at `C:\Windows\Fonts`; the offscreen platform has no fonts otherwise.

## Testing

```bash
.venv/Scripts/python -m pip install pytest
.venv/Scripts/python -m pytest tests     # arranger (incl. 45°), floors, per-floor collisions,
                                         # measuring, PDF pages, labels per style, and
                                         # every tool and panel of the window, 3D shapes, clicking in 3D
```

The GitHub workflow runs them on Linux before building. Other checks:

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python src/room_planner.py --selftest
# prints: selftest ok: templates=[...] arranged=2 3d-faces=... parts=... opengl=False (True on the normal platform)
```

- The build scripts and the GitHub workflow run `--selftest` on the finished executable.
- `tools/make_readme_images.py` exercises most of the program (templates, styles, panels, arranging, layouts, collisions, clearances); if it runs through and the pictures look right, the program works.
- The engine can be scripted directly (example above) to check many rooms at once.

## Building

`build_windows.bat` / `build_linux.sh` create `.build-venv/`, install PyInstaller, build with `packaging/RoomPlanner.spec`, and run the self-test. The spec resolves paths relative to itself, so it can also be called from anywhere: `pyinstaller packaging/RoomPlanner.spec`. See [github-setup.md](github-setup.md) for automatic builds and releases on GitHub.
