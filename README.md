# Room Planner

**Plan rooms and whole homes in 2D, then let the program arrange the furniture for you.**

Draw rooms from the wall lengths you measured, add doors, windows and power outlets, pick furniture from a library or enter its size, and press *Suggest layouts*. The program finds layouts that keep doors free, outlets reachable and every wardrobe, desk and bed easy to get to.

You can plan several floors, measure distances, walk through your home in 3D and print it to PDF at a standard scale. It runs on Windows and Linux as a single file, with no installation.

![A two-storey house planned in Room Planner](docs/images/window.png)

<table>
<tr>
<td width="33%"><img src="docs/images/home-studio.png" alt="Studio apartment"><br><b>Studio apartment</b> · 37 m²</td>
<td width="33%"><img src="docs/images/home-two-storey-first.png" alt="Two-storey house, first floor"><br><b>Two-storey house</b> · first floor</td>
<td width="33%"><img src="docs/images/home-family-house-blueprint.png" alt="Family house as a blueprint"><br><b>Family house</b> · 120 m², Blueprint style</td>
</tr>
<tr>
<td><img src="docs/images/3d-preview.png" alt="3D view"><br><b>3D view</b> of the ground floor</td>
<td><img src="docs/images/home-two-bedroom.png" alt="Two-bedroom apartment"><br><b>Two-bedroom apartment</b> · 78 m²</td>
<td><img src="docs/images/pdf-page.png" alt="A printed PDF page"><br><b>Print to PDF</b> at 1:100</td>
</tr>
</table>

All homes come with the program (**File → New from template**), fully furnished by auto-arrange.

---

## Contents

1. [Download and start](#1-download-and-start)
2. [A tour of the window](#2-a-tour-of-the-window)
3. [Your first plan in five steps](#3-your-first-plan-in-five-steps)
4. [Rooms](#4-rooms)
5. [Several floors](#5-several-floors)
6. [Doors, doorways, windows and outlets](#6-doors-doorways-windows-and-outlets)
7. [Furniture](#7-furniture)
8. [Clearances: the space furniture needs](#8-clearances-the-space-furniture-needs)
9. [Auto-arrange and layouts](#9-auto-arrange-and-layouts)
10. [Measuring](#10-measuring)
11. [Drawing styles, labels and the realistic look](#11-drawing-styles-labels-and-the-realistic-look)
12. [3D view](#12-3d-view)
13. [Files, ready homes, undo, print and pictures](#13-files-ready-homes-undo-print-and-pictures)
14. [Keyboard and mouse](#14-keyboard-and-mouse)
15. [How auto-arrange decides](#15-how-auto-arrange-decides)
16. [Troubleshooting](#16-troubleshooting)
17. [Limitations, status and license](#17-limitations-status-and-license)

---

## 1. Download and start

Pick whichever fits you. All three give you the same program.

| | Windows | Linux |
|---|---|---|
| **A. Ready-made file** (no Python needed) | Download `RoomPlanner-windows.exe` from the **[download page](https://github.com/askmadsen/room-planner/releases/latest)** and double-click it. | Download `RoomPlanner-linux.tar.gz` from the same page, extract it and double-click `RoomPlanner`. |
| **B. Build the file yourself** | Double-click `build_windows.bat`. After about a minute you get `dist\RoomPlanner.exe`. | Run `./build_linux.sh`. You get `dist/RoomPlanner`. |
| **C. Run from the source code** | Double-click `run.bat`. | Run `./run.sh`. |

**What you need:**
- For A, nothing at all.
- For B and C, **Python 3.10 or newer**:
  - Windows: from [python.org](https://www.python.org). Tick *Add python.exe to PATH* during installation.
  - Linux: usually already installed. On a fresh Ubuntu/Debian, run `sudo apt install python3-venv libxcb-cursor0` once.

**Good to know:**
- The first run of `run.bat` / `run.sh` installs the Qt library into a local `.venv` folder, which takes about a minute. Later starts are immediate.
- To open a saved plan straight away, add its path: `run.bat "C:\path\to\plan.json"` or `./run.sh path/to/plan.json`.
- Windows shows **"Windows protected your PC"** for programs without a paid signing certificate. Click **More info → Run anyway**.
- On Linux, make a downloaded file executable once: right-click → *Properties* → *Allow executing*, or `chmod +x RoomPlanner`.
- Want to see everything at once? Use **File → New from template → Two-storey house**.

---

## 2. A tour of the window

![The Room Planner window with its parts numbered](docs/images/window-annotated.png)

| # | Part | What it is for |
|---|---|---|
| 1 | **Menu bar** | Every command, also those you rarely need. **Help → Shortcuts** (F1) lists every key. |
| 2 | **Tools** | Pick what you want to do: *Rooms, Doors, Furniture, Arrange, Measure, 3D, Print*, and *Look* at the bottom. Click the open tool again to hide its panel and get more room for the plan. |
| 3 | **Panel** | What belongs to the chosen tool, here the furniture. The **Room** box at the top says which room it goes into. |
| 4 | **Floors** | One name per floor, once there is more than one, and **+ Floor** ([section 5](#5-several-floors)). |
| 5 | **Undo, redo, save** | The button says *Saved* when there is nothing new to save. |
| 6 | **Plan** | Drag things to move them, scroll to zoom, middle-drag or Alt+drag to move the plan. |
| 7 | **Settings of the chosen thing** | Only there when you have clicked a room, a piece of furniture, a door, window or outlet. **×** closes it. |
| 8 | **Status bar** | A hint, the mouse position, and the zoom. |

**One room at a time.** Double-click a room to work on it alone. The other rooms are dimmed, and furniture, arranging, the 3D view and saved pictures all use that room. **Esc** or the button **Whole floor** goes back.

![One room focused, the rest dimmed](docs/images/window-focus.png)

---

## 3. Your first plan in five steps

1. **Measure your room.** Go around the room and write down the length of each wall, floor edge to floor edge.
2. **Add the room.** Click **Rooms → + Room**. Choose *Rectangle*, *L-shape* or *Own shape* and type the lengths. The drawing follows while you type. Click **Add room**.
3. **Add doors, windows and outlets.** Click **Doors**, then *Door*, *Window*, … and drag each one along the wall to its place.
4. **Add furniture.** Click **Furniture**, then a picture to add that piece, or drag the picture onto the plan.
5. **Let it arrange.** Click **Arrange → Suggest layouts** and pick the one you like. Or drag things by hand.

| Before: furniture just added | After arranging |
|---|---|
| ![Furniture piled in the middle, shown in red](docs/images/arrange-before.png) | ![The same furniture arranged](docs/images/arrange-after.png) |

Red means something is wrong: here everything overlaps. After arranging, the bed has free space on both sides, the nightstands sit next to it, the desk faces into the room with its chair, and the door swing and the outlets stay clear.

---

## 4. Rooms

### Drawing a room

Click **Rooms → + Room**, or press **Ctrl+R**. The large drawing shows every wall length and the floor area while you type.

![A new room with a cut-out corner](docs/images/room-dialog-l-shape.png)

| Shape | You type |
|---|---|
| **Rectangle** | Width and length |
| **L-shape** | Width, length and the size of the cut-out corner |
| **Own shape** | Every wall: its length, and which way the next wall turns |

For **Own shape** the walls are numbered, in the list and in the drawing:

![Own shape, wall by wall](docs/images/room-dialog-custom.png)

**How the sides work:**
- You walk around the room **clockwise**, starting at the **blue dot**. The first wall always goes to the right.
- After each side you say whether the next wall turns **right** or **left**, as seen on the screen. The last side has no turn, because it closes the shape.
- Enter the **inside** measurements. Walls are drawn outside that line: 20 cm on the outside, and 10 cm between two rooms that touch.
- The floor area is shown in green when the outline ends where it started (within 0.5 cm) and no walls cross. Until then **Add room** is off, and a red text says how far off the last wall ends.
- Only 90° corners are possible, so any room made of straight horizontal and vertical walls works.

**Room types** (Bedroom, Living room, Office, Dining room, Kitchen, Hallway, Bathroom, Other) change how auto-arrange furnishes the room. A bedroom gets its bed first, a kitchen groups counters and appliances, and so on ([section 15](#15-how-auto-arrange-decides)).

### Building a floor plan

- New rooms appear to the right of the existing ones on the current floor. **Drag rooms** to put them together.
- Rooms **snap** to each other: facing walls leave a 10 cm interior wall, walls in one line align, and corners line up within 25 cm.
- **Change shape** changes the outline later. **Delete** removes the room with its furniture and openings.
- Each room shows a tag with its name, type and floor area in m².

<img src="docs/images/inspector-room.png" align="right" width="300" alt="Settings of a room">

### Room settings

With **Rooms** or **Look** open, click a room to see its settings (picture on the right):

| Field | What it does |
|---|---|
| **Name**, **Room type** | As when you made it. |
| **On floor** | Moves the room,  with its doors, windows and furniture, to another floor. |
| **Floor material** | The floor finish in the Realistic style and in 3D: oak, dark wood, chevron parquet, light tiles, dark slate, carpet or concrete. *Automatic* uses tiles in bathrooms and kitchens and oak elsewhere. |
| **Show wall lengths** | Writes the length of every wall next to the room. Saved with the plan. |

<br clear="right">

---

## 5. Several floors

![Floor names above the plan](docs/images/floors.png)

A plan can have any number of floors (storeys). You see and edit one floor at a time.

- **+ Floor** above the plan adds an empty floor and shows it. The names of the floors appear next to it.
- **Click a name** to see that floor. **Double-click** it, or use **Floors → Rename floor…**, to rename it.
- **Floors → Delete floor…** removes the current floor with its rooms and furniture, after asking.
- To move an existing room to another floor, select it and choose the floor in its settings (**On floor**).
- Rooms on different floors never snap to each other, never connect through doors, and their furniture never collides.
- Tip: put the stairs on every floor as a locked piece of your own size named *Stairs* (kind *Other*), at the same position. The Realistic and line styles draw anything with "stairs" in the name with treads and an "up" arrow, and in 3D it is a real staircase.
- The 3D view and saved pictures show the current floor. **Print** can print every floor, one page each.

Plans with one floor work exactly as before, and older plan files open on a single floor.

---

## 6. Doors, doorways, windows and outlets

<img src="docs/images/doors.png" align="right" width="300" alt="The Doors panel">

1. Click **Doors**.
2. Click the room on the plan, or choose it in the **Room** box.
3. Click **Door**, **Open doorway**, **Window** or **Power outlet**. It appears on a wall.
4. **Drag it along the walls** to its place, even onto another wall.
<br clear="right">

![A room with a door, a doorway, a window, an outlet and its wall lengths](docs/images/openings.png)

| Type | Looks like | Default width | Space kept free in front of it |
|---|---|---|---|
| **Door** | A gap with the door leaf and a dashed swing arc | 90 cm | The whole swing area when it opens into the room, otherwise a 50 cm strip |
| **Doorway** | An open gap, no door | 100 cm | A 50 cm deep strip |
| **Window** | Light blue glass in the wall | 120 cm | Nothing, but tall furniture avoids windows and desks like them |
| **Power outlet** | A small orange plate with a faint strip | 20 cm | A 20 cm deep strip as wide as the outlet |

<img src="docs/images/inspector-door.png" align="right" width="300" alt="Settings of a door">

**Click one** to see its settings (picture on the right):
- its **type** and **width**;
- for doors, on which side the **hinges** are (left or right, seen from inside the room) and whether it **opens** into the room or out of it.

**Quick keys** for a selected door: **H** flips the hinge, **S** flips the swing.

**Connected rooms.** A door or doorway in a wall shared with another room on the same floor connects the two. The settings say which room it leads to. The swing area is kept free in the room it opens into, and the arranger's walking path starts from there.

**Outlets.** The orange plate is exactly as wide as you set it. Furniture standing in its keep-clear strip turns red, and auto-arrange avoids it. Rugs may lie on top.
<br clear="right">

---

## 7. Furniture

### Adding furniture

<img src="docs/images/library.png" align="right" width="280" alt="Furniture library">

- **From the library:** click **Furniture**, then a picture. It appears in the middle of the room in the **Room** box. Or **drag the picture onto the plan** and drop it where you want it.
  - **Furniture:** beds, nightstands, wardrobes, dressers, desks, office and dining chairs, bookshelves, sofas, armchairs, coffee tables, TV stands and dining tables.
  - **Kitchen and bathroom:** storage, kitchen counters, fridge, stove, dishwasher, washing machine, toilet, sink, shower and bathtub.
  - **Rugs and decor:** rugs, large and small plants, floor lamp, side table, floor mirror and laundry basket.

  Type in the search box to filter the list.
- **Your own piece:** click **+ Own size** below the pictures. Choose the **kind** that matches what it really is, because arranging and the 3D view use it. For example, a "Grandma's chest" of the kind *Dresser* is placed against a wall with space in front.

<img src="docs/images/custom-item.png" width="280" alt="Your own piece">
<br clear="right">

**Decor** in the Realistic style:

![Plants, floor lamp, side table, floor mirror and laundry basket](docs/images/decor.png)

Auto-arrange puts plants and floor lamps in free corners, side tables next to the sofa (or an armchair), mirrors against a wall with room to stand in front, and laundry baskets along a wall.

### Moving, rotating and editing

<img src="docs/images/inspector-furniture.png" align="right" width="300" alt="Settings of a piece of furniture">

- **Move** by dragging, or nudge with the arrow keys (5 cm, Shift: 1 cm).
- **Rotate** with **R** (90°) or **E** (15°). Hold Shift for the other direction. Its settings also have a field and buttons for it.
- **Snap** (under *Look*) snaps to a 5 cm grid and to walls within 12 cm. Turn it off for free placement.
- **Its settings** (right) have the size, rotation, colour and *Locked*. Click **Name, exact place, free space** for the rest: name, kind, position and clearances ([section 8](#8-clearances-the-space-furniture-needs)). Changing the kind resets the clearances and the colour to what is usual for that kind.
- **Colour presets:** the row of swatches under *Colour* sets oak, walnut, white, charcoal, grey linen, navy, sage, terracotta, mustard or blush in one click. Click the big colour bar for any other colour.
- **Locked** items can't be dragged, and auto-arrange leaves them where they are and works around them. A small yellow lock marks them.
- **Copy** (Ctrl+D) and **Delete** (Del) work on everything selected. Select several items with a rubber band or Ctrl+click.
- **Front and back:** every piece has a front. At 0° it points down on the screen. In the Classic style a small triangle marks the front and a thick line the back. In the Realistic style you see it directly: pillows at the head of a bed, the backrest of a sofa, the monitor at the back of a desk.
<br clear="right">

### Red means a problem

![The desk overlaps the bed, both turn red](docs/images/collision.png)

An item turns **red** when it:
- overlaps another piece of furniture on the same floor,
- sticks out of the room,
- blocks a door or doorway, or
- stands in front of a power outlet.

Hover over it to read the reason. Rugs may overlap anything, so you can put a table on a rug.

---

## 8. Clearances: the space furniture needs

![Clearance zones in front of the wardrobe and desk and beside the bed](docs/images/clearances.png)

Switch on **Look → Show the free space furniture needs** to see the free space each item needs, as blue-grey zones. Examples:
- in front of wardrobes and desks,
- at the foot and sides of a bed,
- all around a dining table.

**Changing them:** click a piece, then **Name, exact place, free space**.

| Field | Meaning |
|---|---|
| **Free in front** | Free space in front of the item. |
| **Free at the sides** | Free space beside it. A bed needs it on *at least one* side, a toilet on both. |
| **Free all around** | Only for free-standing items such as a dining table. |
| **Back to the usual free space** | Back to the values for its kind ([table in section 15](#152-default-clearances-and-placement-rules)). |

**Good to know:**
- The slider below it (0–80%, usually 14%) sets how strong the zones look. At 0 they disappear.
- Auto-arrange respects your clearance values.
- When you place furniture by hand, clearances are only shown, not enforced. Only overlaps, walls, doors and outlets turn items red.

---

## 9. Auto-arrange and layouts

<img src="docs/images/layouts.png" align="right" width="300" alt="Layout thumbnails">

Click **Arrange** and choose a room that has furniture:

- **Suggest layouts** (Ctrl+L) draws up to six *different* layouts. Click one to use it: the pieces glide into place. A ⚠ means it is not perfect; hold the mouse over it to read why. It also says how roomy the layout is:
  - *comfortable*: all clearances kept,
  - *tight*: clearances reduced to about half,
  - *best effort*: some items have little or no clearance.
- **Just arrange it** (Ctrl+Shift+A) uses the best layout it finds right away.
- **Locked** items stay where they are. Everything else in the room is rearranged.
- Items that can't fit at all are parked beside the room in red.
- **Undo** (Ctrl+Z) brings back the previous arrangement.

The text below the layouts explains the result: how much free space was kept, what didn't fit and why, and warnings such as *"the furniture covers 68% of the floor"*.
<br clear="right">

### Diagonal placements (any angle)

Tick **Also try diagonal places (45°)**. Armchairs, TV stands, desks, plants, floor lamps, rugs and coffee tables may then stand at 45°. Mostly that means across a room corner, which often frees up the walls. The program remembers the setting.

| Straight only | With diagonal placements |
|---|---|
| ![Living room arranged straight](docs/images/arrange-straight.png) | ![The same living room with the TV stand across a corner](docs/images/arrange-diagonal.png) |

A diagonal placement is only chosen when it scores better than a straight one; it gets a bonus when tucked into a corner and a small penalty elsewhere. You can also rotate anything by hand to any angle with **E** (15° steps) or the rotation field.

---

## 10. Measuring

![Measuring from the wardrobe to the bed](docs/images/measure.png)

1. Click **Measure**, or press **M** after clicking the plan.
2. **Drag** from one point to another. The distance is shown in the middle of the red line, in the current unit.
3. Hold **Shift** to keep the line horizontal or vertical. Points **snap to room corners** when you get close.
4. The last measurement stays visible until you measure again. **Esc** or **M** ends measuring and clears the line.

While measuring, dragging doesn't move furniture or rooms. Turn measuring off to edit again.

---

## 11. Drawing styles, labels and the realistic look

### Four styles

<img src="docs/images/look.png" align="right" width="280" alt="The Look panel">

Click **Look** to choose how plans are drawn, on screen and in saved pictures. For paper you choose the style under **Print**. **Classic** is the default for new users. The program remembers your choice.
<br clear="right">

| Classic                                                                                | Realistic                                                                                                                                                                |
| -------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| ![Classic style](docs/images/style-classic.png)                                        | ![Realistic style](docs/images/style-realistic.png)                                                                                                                      |
| Flat colours per furniture type, with name and size on every piece. Clear for editing. | Wood, tile, carpet and concrete floors, soft shadows, pillows, cushions, books, ceramics, appliances and decor. No labels by default: the drawings speak for themselves. |
| **Blueprint**                                                                          | **Print**                                                                                                                                                                |
| ![Blueprint style](docs/images/style-blueprint.png)                                    | ![Print style](docs/images/style-print.png)                                                                                                                              |
| White architectural symbols on blue paper, with names.                                 | Black on white with standard plan symbols and names, made for printing.                                                                                                  |

### Furniture labels

**Look → Text on furniture** decides how much is written on each piece. Each style remembers its own setting:

| Style | Default labels |
|---|---|
| Classic | Name and size |
| Realistic | No labels |
| Blueprint, Print | Name only |

| Name and size | Name only | No labels |
|---|---|---|
| ![Name and size](docs/images/labels-full.png) | ![Name only](docs/images/labels-name.png) | ![No labels](docs/images/labels-none.png) |

### Realistic options

**Look** has two switches for the Realistic style: *Wood grain and fabric* and *Light from the windows*. Both are remembered.

| Plain                                                | **Wood grain and fabric**                                                                   | With **light from the windows** too                                                     |
| ---------------------------------------------------- | --------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| ![Realistic, plain](docs/images/realistic-plain.png) | ![Realistic with textures](docs/images/realistic-textures.png)                    | ![Realistic with light from the windows](docs/images/realistic-light.png)                 |
| Clean colours and soft shadows to the bottom right.  | Wood grain, fabric weave, carpet fibre and stone texture on floors and furniture. | Shadows fall away from the nearest window of each room, as if the daylight came in there. |

**Floor materials** are chosen per room in its settings ([section 4](#room-settings)):

![Oak, dark wood, chevron, light tiles, dark slate, carpet and concrete](docs/images/floor-materials.png)

**Furniture colours:** use the coloured dots in the settings of the piece ([section 7](#moving-rotating-and-editing)).

---

## 12. 3D view

![The 3D view in the window](docs/images/window-3d.png)

Click **3D** (or press **Ctrl+3**) to see the whole floor, or the one room you are working on, in 3D. It shows real furniture shapes in your sizes and colours, the floor of each room, windows, open doors, soft shadows and wood grain.

| | How |
|---|---|
| **Turn** | Drag. Drag up and down to look from higher or lower |
| **Zoom** | Scroll |
| **Move the picture** | Drag with the right mouse button |
| **Change a piece** | Click it. Its settings appear as on the plan, so you can change its colour or size and see it at once |
| **Walls** | *Open towards you* hides the walls that are in the way. Or choose *Low, 1 m* or *Full height* |
| **Save picture** | Saves what you see as a PNG |

**Walk through the rooms** puts you inside at eye height. Drag to look around, and walk with **W A S D**, the arrow keys or the scroll wheel. You can walk through walls.

| Walls of 1 m | Walking through the rooms |
|---|---|
| ![3D view with low walls](docs/images/3d-low-walls.png) | ![Standing in the living room](docs/images/3d-walk.png) |

The 3D view needs a graphics driver with OpenGL 3.3, which almost every computer has. Without it, the program shows a simpler drawing with boxes, and you cannot walk.

---

## 13. Files, ready homes, undo, print and pictures

- **New, Open…, Save, Save as…** are in the File menu, and **Save** is also at the top right. Plans are small `.json` files.
- **Where plans go:** `Documents/Room Planner/` by default. The program reopens your last plan at the next start.
- **Unsaved changes:** closing the program or opening another plan asks whether to save first.
- **Undo / Redo** (Ctrl+Z / Ctrl+Shift+Z) keep the last 150 steps.
- **Units:** switch between cm and m under **Look** at any time. Plans always store centimetres, so nothing changes in the file.
- **Print → Save picture (PNG)** (Ctrl+E) saves the floor, or the room you are working on, in the current style at double size.

### Print

![The Print page shows the paper](docs/images/print.png)

Click **Print** (Ctrl+P). You see the paper exactly as it will be. **Save PDF** makes the file, which you can print from any program.

| Option | Choices |
|---|---|
| **Paper** | A4 or A3. The orientation follows the plan's shape. |
| **Drawing style** | Any of the four. *Print* is preselected. |
| **Floors** | The current floor, or every floor with one page each. |
| **Wall lengths** | Writes every wall's length, for all rooms. |

Each page is drawn at the most detailed **standard scale** that fits: 1:20, 1:50, 1:100, 1:200 or 1:500. That means you can measure on paper with a ruler. The page has a title block with the floor name, the plan name, the date, the scale and a **scale bar**.

### Templates

Templates are ready-made plans under **Rooms → Start from a ready home**, or **File → New from template**. Opening one gives you an unsaved copy, so the template itself never changes.

| Template | What it is |
|---|---|
| **My bedroom** | A 12.6 m² bedroom with its door and outlets, no furniture. Opens on the very first start. |
| **Empty room** | A 4 × 3.5 m room with a door and a window. |
| **Studio apartment** | 37 m²: living/sleeping room, kitchen and bathroom, furnished. |
| **Two-bedroom apartment** | 78 m²: two bedrooms, bathroom, hallway, living room and kitchen-diner, furnished. |
| **Family house** | 120 m²: three bedrooms, office, two bathrooms, kitchen and an L-shaped living room, furnished. |
| **Two-storey house** | Two floors: hallway with stairs, guest WC, living room and kitchen downstairs; landing, two bedrooms and a bathroom upstairs. Different floor materials per room, and diagonal placements in the living room and main bedroom. |

| Two-storey house, ground floor                          | Family house, Realistic                            | Two-bedroom apartment, Print                                              |
| ------------------------------------------------------- | -------------------------------------------------- | ------------------------------------------------------------------------- |
| ![Ground floor](docs/images/home-two-storey-ground.png) | ![Family house](docs/images/home-family-house.png) | ![Two-bedroom apartment as print](docs/images/home-two-bedroom-print.png) |

**File → Load example floor** adds another five-room example and arranges it on the spot.

---

## 14. Keyboard and mouse

**F1** shows this list inside the program. Letter keys work when the canvas has focus (click it first).

| Action | How |
|---|---|
| Zoom | Mouse wheel |
| Pan | Middle-drag, or Alt+drag |
| Focus a room | Double-click it, or its name in the room list |
| Back to the whole floor | Esc, or *Whole floor* |
| Move furniture or rooms | Drag |
| Slide a door, window or outlet along the walls | Drag it |
| Rotate 90° / 15° | R / E (Shift: other direction) |
| Flip a door's hinge / swing | H / S |
| Nudge | Arrow keys: 5 cm (Shift: 1 cm) |
| Measure | M, then drag (Shift: straight line); Esc or M to stop |
| Delete / Duplicate | Del / Ctrl+D |
| Undo / Redo | Ctrl+Z / Ctrl+Shift+Z |
| Add room | Ctrl+R |
| Just arrange it / Suggest layouts | Ctrl+Shift+A / Ctrl+L |
| 3D view | Ctrl+3 |
| New / Open / Save / Save as | Ctrl+N / Ctrl+O / Ctrl+S / Ctrl+Shift+S |
| Save picture / Print / Quit | Ctrl+E / Ctrl+P / Ctrl+Q |

---

## 15. How auto-arrange decides

Auto-arrange is a rule-based search, not machine learning. It places the most important furniture first, tries positions along the walls (or free positions), scores them, and backs up when something later doesn't fit.

### 15.1 The steps

1. **Obstacles.** Door swings, doorway strips and outlet strips become no-go areas. Locked items are fixed obstacles. Doors in a shared wall count in the room they open into.
2. **Quick check.** If the furniture's total footprint is larger than the floor, you get a warning straight away. Anything that can't fit even in the empty room is reported and left out.
3. **Order.** The room type's key pieces come first (a bed in a bedroom, TV and sofa in a living room, …), then large before small. Small pieces attach to their main piece:
   - nightstands to a bed (up to two),
   - a chair to a desk, or up to ten chairs to a dining table,
   - a coffee table to a sofa,
   - side tables to a sofa (up to two) or an armchair,
   - a rug to a coffee table, bed, sofa or dining table.
4. **Positions.** Wall pieces slide along every wall with their back against it. Free-standing pieces are tried on a grid in two orientations. Normally only 0°, 90°, 180° and 270° are used; with **diagonal placements** switched on, suitable pieces also try 45° across every room corner and in free space.
5. **Checks.** A piece must be inside the room, overlap nothing, keep its own clearances free, and not stand in another piece's clearance. Diagonal pieces are checked with the box around them, which is on the safe side.
6. **Preferences.** For example:
   - corners are good, and tall furniture avoids windows;
   - plants and floor lamps like corners;
   - a bed away from the door, with room for both nightstands, scores higher;
   - a desk near a window scores higher;
   - the sofa faces the TV at 1.8–4.5 m, and tables sit near the centre;
   - a dining table is kept out of the line between sofa and TV;
   - a diagonal piece must sit in a corner to be worth it.
7. **Walking path.** At the end it checks that you can walk from the door to the front of every piece that needs access (wardrobes, desks, beds, …). A person counts as 27 cm wide in the comfortable pass and 18 cm in the tight pass; hallways add 8 cm.
8. **Fallbacks.** First *comfortable* clearances, then *tight* (about 55%), then *best effort*, which places what it can and warns about each item.

*Suggest layouts* repeats the search with different random tie-breaks and keeps up to six results that really differ. One auto-arrange takes at most about 4 s, each layout about 1.6 s.

### 15.2 Default clearances and placement rules

All values are in cm and are the starting values in the settings of a piece.

| Label | Placed | Front | Sides | All around | Other rules |
|---|---|---|---|---|---|
| Bed | wall | 60 | 50 on at least one side (front 65% of the bed) | – | Nightstands and rugs may stand in the zones |
| Wardrobe | wall | 70 | – | – | Tall: avoids windows |
| Desk | wall | 80 | – | – | Chair and rug may stand in front; likes windows; may go diagonal |
| TV / TV stand | wall | 0 | – | – | Faces into the room; may go diagonal |
| Sofa | wall | 70 | – | – | Faces the TV; coffee table and rug may stand in front |
| Dining table | free | – | – | 70 | Chairs and rug may stand around it |
| Kitchen counter | wall | 100 | – | – | Forms a run with appliances in a kitchen |
| Appliance | wall | 90 | – | – | Tall |
| Bath / shower | wall | 60 | – | – | Likes a corner in a bathroom |
| Toilet | wall | 60 | 15 on both | – | |
| Sink | wall | 60 | – | – | |
| Bookshelf | wall | 60 | – | – | Tall |
| Dresser | wall | 65 | – | – | |
| Storage | wall | 60 | – | – | |
| Armchair | wall | 50 | – | – | Faces the sofa / TV; may go diagonal |
| Mirror | wall | 40 | – | – | |
| Other | wall | 50 | – | – | |
| Nightstand, Chair | wall | – | – | – | Attached to bed / desk or dining table |
| Side table | wall | – | – | – | Next to the sofa or an armchair |
| Plant, Floor lamp | wall | – | – | – | Like corners; may go diagonal |
| Laundry basket | wall | – | – | – | |
| Coffee table | free | – | – | – | In front of the sofa; may go diagonal |
| Rug | free | – | – | – | Ignored by all collision checks; may go diagonal |

### 15.3 Room types

| Room type | Effect |
|---|---|
| Bedroom | Bed first, then wardrobe |
| Living room | TV, then sofa, with 15% more space in front of the sofa |
| Office | Desk first; windows count double for the desk |
| Dining room | Dining table first; chairs go to the table |
| Kitchen | Counters and appliances first, grouped together; chairs go to the table |
| Hallway | Clearances in front reduced to 80%, and a wider walking path |
| Bathroom | Bath/shower, toilet, sink; bath and toilet like corners |
| Other | Default rules |

### 15.4 Messages you may see

| Message | Meaning |
|---|---|
| *The furniture covers X m², but the room is only Y m².* | Everything cannot fit. Remove something. |
| *The furniture covers N% of the floor, which leaves very little space.* | It may fit, but the room will feel full. |
| *"Name" (w×d cm) does not fit in this room at all.* | Even the empty room is too small for it. |
| *Space is tight: clearances in front of furniture were reduced to about half.* | The tight pass was needed. |
| *"Name": reduced / no clearance in front.* | Best effort: this piece may be hard to use. |
| *Some furniture may be hard to reach from the door.* | The walking-path check failed for some pieces. |

---

## 16. Troubleshooting

| Problem                                                | What to try                                                                                                                  |
| ------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| `run.bat` says Python was not found                    | Install Python 3 from python.org and tick *Add python.exe to PATH*, then run it again.                                       |
| `./run.sh` fails while installing PySide6              | Check the internet connection and that `python3 -m venv` works (`sudo apt install python3-venv` on Debian/Ubuntu).           |
| Error about the Qt platform plugin "xcb"               | `sudo apt install libxcb-cursor0` (Ubuntu 22.04 and newer).                                                                  |
| "Windows protected your PC"                            | The program isn't signed. Click **More info → Run anyway**.                                                                  |
| The program starts but no window appears               | Close every Room Planner in the taskbar and start it again. The window always opens centred on the main screen.              |
| A downloaded `.exe` won't start                        | Right-click → *Properties* → tick **Unblock**, and check *Windows Security → Protection history* in case it was quarantined. |
| The built Linux file says "cannot execute"             | `chmod +x RoomPlanner`.                                                                                                      |
| The built Linux file reports a missing `GLIBC` version | It was built on a newer Linux than the one running it. Build on the older system.                                            |
| "The sides do not close" for your own shape            | The last side must end where the first started. Check the lengths and the right/left turns.                                  |
| Rooms "disappeared"                                    | They are probably on another floor. Look at the floor names above the plan.                                                   |
| Furniture doesn't move when dragged                    | It may be locked (lock symbol, *Locked in place* in its settings), or **Measure** is still on.                                   |
| R, E, H, S or M do nothing                             | Click the canvas first so it has keyboard focus.                                                                             |
| Auto-arrange says "has no furniture yet"               | It works on the selected or focused room, and that room needs furniture.                                                     |
| Auto-arrange parks items in red beside the room        | They don't fit with the rules and clearances. Reduce clearances, remove an item, or enlarge the room.                        |
| The PDF plan looks small on the page                   | It uses the most detailed standard scale that fits. Choose A3, or print one floor at a time.                                 |

---

## 17. Limitations, status and license

**Limitations:**
- Only 90° room corners: no angled or curved walls.
- Floors are separate plans stacked in one file; the program doesn't check that stairs or walls line up between floors.
- No fixed objects such as radiators or pillars yet. Use a locked custom item instead.
- Windows don't block furniture; only tall pieces avoid them.
- Auto-arrange uses 0/90/180/270°, plus 45° when diagonal placements are on. You can rotate by hand to any angle.
- The rules are simple heuristics. Layouts are good starting points, not guaranteed best.
- Hand-placed furniture isn't checked against clearances.
- The furniture in 3D is built from simple shapes and generated patterns, not photos or models of real products.
- No floor-plan image import.

**Status:**

| Part | State |
|---|---|
| Running from source (Windows) | Tested, including 35 automated tests (`pytest tests`) |
| Single-file Windows build | Builds and passes the self-test |
| Running from source / building on Linux | Not re-tested after the latest changes |
| GitHub automatic builds | Workflow written (with the tests), not yet run on GitHub ([setup guide](docs/github-setup.md)) |
| macOS | Not set up |

**License:** MIT. See [LICENSE](LICENSE).

**For developers:** the project layout, the file format (now version 3, with floors), how to use the arrange engine on its own, how to add furniture types, styles, floor materials or templates, and how the README pictures are made are all in **[docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)**. Ideas and decisions are in **[docs/ROADMAP.md](docs/ROADMAP.md)**.
