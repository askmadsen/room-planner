"""Builds the ready-made home templates in ``src/templates/``.

Each home is described below as rooms (side lengths), openings and a furniture list. The script
loads every home into a hidden Room Planner window, lets auto-arrange place the furniture, and saves
the arranged plan as a template. Run it again after changing a home or the arrange rules:

    .venv/Scripts/python tools/make_templates.py      (Windows)
    .venv/bin/python tools/make_templates.py          (Linux)
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import room_planner as rp  # noqa: E402  (needs the path set up above)

TEMPLATE_DIR = os.path.join(ROOT, 'src', 'templates')


def rect(w: float, h: float) -> list[list]:
    """Side list for a w × h rectangle (edges: 0 top, 1 right, 2 bottom, 3 left)."""
    return [[w, 'R'], [h, 'R'], [w, 'R'], [h, 'R']]


class Home:
    """Collects rooms, openings and furniture for one template, with automatic ids."""

    def __init__(self, name: str, floors: tuple[str, ...] = ('Ground floor',)):
        self.name = name
        self.floors = list(floors)
        self.rooms: list[dict] = []
        self.openings: list[dict] = []
        self.furniture: list[dict] = []
        self.diagonal: set[int] = set()         # rooms arranged with diagonal placements allowed
        self._next = 1

    def _id(self) -> int:
        self._next += 1
        return self._next

    def room(self, name: str, rtype: str, sides: list[list], x: float, y: float, floor: int = 0,
             material: str = 'auto', diagonal: bool = False) -> int:
        """Adds a room and returns its id.

        Args:
            name: Room name.
            rtype: Room type (decides the arrange rules).
            sides: Side list, see ``rect``.
            x, y: Position on the floor.
            floor: Index into the home's floors.
            material: Floor material for the realistic style.
            diagonal: Let auto-arrange use 45° placements in this room.
        """
        rid = self._id()
        self.rooms.append(dict(id=rid, name=name, type=rtype, sides=sides, x=x, y=y, floor=floor, material=material))
        if diagonal:
            self.diagonal.add(rid)
        return rid

    def opening(self, room: int, edge: int, offset: float, width: float, kind: str, **extra) -> None:
        """Adds a door, doorway, window or outlet to a wall of ``room``."""
        self.openings.append(dict(id=self._id(), room=room, edge=edge, offset=offset, width=width, kind=kind,
                                  **extra))

    def door(self, room: int, edge: int, offset: float, width: float = 90, hinge: str = 'left',
             swing: str = 'in') -> None:
        """Adds a hinged door."""
        self.opening(room, edge, offset, width, 'door', hinge=hinge, swing=swing)

    def add(self, room: int, *items: tuple) -> None:
        """Adds furniture as (name, label, width, depth) tuples."""
        for name, cat, w, d in items:
            self.furniture.append(dict(id=self._id(), room=room, name=name, cat=cat, w=w, d=d, x=0, y=0, rot=0))

    def fixed(self, room: int, name: str, cat: str, w: float, d: float, x: float, y: float, rot: float = 0) -> None:
        """Adds a locked item at a given position (e.g. stairs) that auto-arrange works around."""
        self.furniture.append(dict(id=self._id(), room=room, name=name, cat=cat, w=w, d=d, x=x, y=y, rot=rot,
                                   locked=True, color='#8c7b6b'))

    def plan(self) -> dict:
        """The home as an unarranged plan dictionary (file format version 3)."""
        return dict(version=3, units='cm', floors=self.floors, rooms=self.rooms, openings=self.openings,
                    furniture=self.furniture)


BED = {'single': ('Single bed', 'bed', 90, 200), 'double': ('Double bed', 'bed', 140, 200),
       'queen': ('Queen bed', 'bed', 160, 200), 'king': ('King bed', 'bed', 180, 200)}
NIGHT = ('Nightstand', 'nightstand', 45, 40)
CHAIR = ('Dining chair', 'chair', 45, 50)
PLANT = ('Plant, large', 'plant', 50, 50)
SMALL_PLANT = ('Plant, small', 'plant', 35, 35)
LAMP = ('Floor lamp', 'lamp', 40, 40)
SIDE = ('Side table', 'side_table', 45, 45)
MIRROR = ('Floor mirror', 'mirror', 60, 12)
BASKET = ('Laundry basket', 'basket', 45, 35)


def studio() -> Home:
    """A 37 m² studio: one living/sleeping room, kitchen and bathroom."""
    h = Home('Studio apartment')
    liv = h.room('Living and sleeping', 'Living room', rect(600, 450), 0, 0)
    kit = h.room('Kitchen', 'Kitchen', rect(280, 250), 610, 0)
    bath = h.room('Bathroom', 'Bathroom', rect(280, 190), 610, 260)
    h.door(liv, 2, 60, 95, hinge='right')                         # entrance
    h.opening(liv, 1, 40, 110, 'doorway')                          # to the kitchen
    h.door(bath, 3, 70, 80)
    for room, edge, off, w in ((liv, 0, 80, 160), (liv, 0, 360, 160), (liv, 3, 150, 140), (kit, 0, 90, 100)):
        h.opening(room, edge, off, w, 'window')
    for room, edge, off in ((liv, 3, 60), (liv, 2, 300), (liv, 0, 280), (kit, 2, 40), (bath, 1, 60)):
        h.opening(room, edge, off, 20, 'outlet')
    h.add(liv, BED['double'], NIGHT, NIGHT, ('Wardrobe', 'wardrobe', 150, 60), ('Sofa, 2-seat', 'sofa', 160, 90),
          ('TV stand', 'tv', 140, 40), ('Coffee table', 'coffee_table', 90, 55), ('Rug', 'rug', 200, 140),
          PLANT, LAMP)
    h.add(kit, ('Kitchen counter 120', 'counter', 120, 60), ('Kitchen counter 60', 'counter', 60, 60),
          ('Fridge', 'appliance', 60, 65), ('Stove', 'appliance', 60, 60), ('Dining table (2)', 'dining_table', 80, 70),
          CHAIR, CHAIR)
    h.add(bath, ('Shower', 'bath', 90, 90), ('Toilet', 'toilet', 40, 65), ('Sink', 'sink', 60, 45),
          ('Washing machine', 'appliance', 60, 60))
    return h


def two_bedroom() -> Home:
    """A 78 m² apartment: two bedrooms, bathroom, hallway, living room and kitchen-diner."""
    h = Home('Two-bedroom apartment')
    bed1 = h.room('Main bedroom', 'Bedroom', rect(400, 380), 0, 0)
    bed2 = h.room('Kids room', 'Bedroom', rect(320, 380), 410, 0)
    bath = h.room('Bathroom', 'Bathroom', rect(240, 380), 740, 0)
    hall = h.room('Hallway', 'Hallway', rect(980, 140), 0, 390)
    liv = h.room('Living room', 'Living room', rect(600, 450), 0, 540)
    kit = h.room('Kitchen', 'Kitchen', rect(370, 450), 610, 540)
    h.door(bed1, 2, 60, 90)
    h.door(bed2, 2, 50, 85, hinge='right')
    h.door(bath, 2, 60, 80)
    h.door(hall, 3, 25, 95)                                        # entrance
    h.opening(liv, 0, 380, 130, 'doorway')
    h.opening(kit, 0, 40, 90, 'doorway')
    h.opening(liv, 1, 150, 120, 'doorway')
    for room, edge, off, w in ((bed1, 0, 130, 140), (bed2, 0, 100, 120), (bath, 1, 120, 80), (liv, 2, 100, 220),
                               (liv, 3, 150, 150), (kit, 2, 120, 140), (kit, 1, 150, 100)):
        h.opening(room, edge, off, w, 'window')
    for room, edge, off in ((bed1, 3, 150), (bed1, 1, 80), (bed2, 1, 200), (liv, 3, 60), (liv, 1, 330),
                            (kit, 2, 60), (kit, 1, 40), (bath, 0, 40)):
        h.opening(room, edge, off, 20, 'outlet')
    h.add(bed1, BED['queen'], NIGHT, NIGHT, ('Wardrobe, large', 'wardrobe', 200, 60), ('Dresser', 'dresser', 100, 45),
          ('Rug', 'rug', 200, 140), MIRROR, SMALL_PLANT)
    h.add(bed2, BED['single'], NIGHT, ('Desk', 'desk', 120, 60), ('Office chair', 'chair', 55, 55),
          ('Wardrobe', 'wardrobe', 100, 60), ('Bookshelf', 'bookshelf', 80, 30))
    h.add(bath, ('Bathtub', 'bath', 170, 75), ('Toilet', 'toilet', 40, 65), ('Sink', 'sink', 60, 45),
          ('Washing machine', 'appliance', 60, 60), BASKET)
    h.add(hall, ('Shoe rack', 'storage', 80, 30), ('Coat closet', 'wardrobe', 100, 50))
    h.add(liv, ('Sofa, 3-seat', 'sofa', 220, 95), ('Armchair', 'armchair', 80, 85), ('TV stand', 'tv', 160, 40),
          ('Coffee table', 'coffee_table', 110, 60), ('Rug, large', 'rug', 240, 170),
          ('Bookshelf, wide', 'bookshelf', 120, 35), PLANT, LAMP, SIDE)
    h.add(kit, ('Kitchen counter 120', 'counter', 120, 60), ('Kitchen counter 120', 'counter', 120, 60),
          ('Fridge', 'appliance', 60, 65), ('Stove', 'appliance', 60, 60), ('Dishwasher', 'appliance', 60, 60),
          ('Dining table (4)', 'dining_table', 140, 90), CHAIR, CHAIR, CHAIR, CHAIR)
    return h


def family_house() -> Home:
    """A 120 m² house: three bedrooms, office, two bathrooms, kitchen and an L-shaped living room."""
    h = Home('Family house')
    master = h.room('Main bedroom', 'Bedroom', rect(420, 380), 0, 0, material='carpet')
    bath1 = h.room('Bathroom', 'Bathroom', rect(230, 380), 430, 0)
    bed2 = h.room('Bedroom 2', 'Bedroom', rect(320, 380), 670, 0)
    bed3 = h.room('Bedroom 3', 'Bedroom', rect(250, 380), 1000, 0)
    hall = h.room('Hallway', 'Hallway', rect(1250, 150), 0, 390)
    liv = h.room('Living room', 'Living room',
                 [[640, 'R'], [280, 'R'], [220, 'L'], [200, 'R'], [420, 'R'], [480, 'R']], 0, 550,
                 material='chevron', diagonal=True)
    wc = h.room('Guest WC', 'Bathroom', rect(210, 190), 430, 840)
    kit = h.room('Kitchen', 'Kitchen', rect(330, 480), 650, 550)
    office = h.room('Office', 'Office', rect(260, 480), 990, 550)
    h.door(master, 2, 60, 90)
    h.door(bath1, 2, 60, 80, hinge='right')
    h.door(bed2, 2, 60, 85)
    h.door(bed3, 2, 40, 80, hinge='right')
    h.door(hall, 3, 25, 100)                                       # entrance
    h.opening(liv, 0, 240, 150, 'doorway')
    h.door(wc, 0, 60, 75)
    h.opening(kit, 0, 40, 100, 'doorway')
    h.opening(liv, 1, 60, 140, 'doorway')
    h.door(office, 0, 40, 85, hinge='right')
    for room, edge, off, w in ((master, 0, 140, 140), (master, 3, 120, 120), (bath1, 0, 70, 80), (bed2, 0, 100, 120),
                               (bed3, 0, 65, 110), (bed3, 1, 130, 100), (liv, 5, 120, 200), (liv, 4, 100, 220),
                               (kit, 2, 100, 140), (office, 1, 150, 150), (office, 2, 60, 120)):
        h.opening(room, edge, off, w, 'window')
    for room, edge, off in ((master, 1, 100), (master, 3, 300), (bed2, 1, 150), (bed3, 3, 200), (liv, 5, 360),
                            (liv, 1, 230), (kit, 1, 120), (office, 1, 60), (office, 3, 300)):
        h.opening(room, edge, off, 20, 'outlet')
    h.add(master, BED['king'], NIGHT, NIGHT, ('Wardrobe, large', 'wardrobe', 200, 60), ('Dresser', 'dresser', 100, 45),
          ('Armchair', 'armchair', 80, 85), ('Rug, large', 'rug', 240, 170))
    h.add(bath1, ('Bathtub', 'bath', 170, 75), ('Toilet', 'toilet', 40, 65), ('Sink', 'sink', 60, 45),
          ('Washing machine', 'appliance', 60, 60))
    h.add(bed2, BED['double'], NIGHT, NIGHT, ('Wardrobe', 'wardrobe', 100, 60), ('Desk', 'desk', 120, 60),
          ('Office chair', 'chair', 55, 55))
    h.add(bed3, BED['single'], NIGHT, ('Wardrobe', 'wardrobe', 100, 60), ('Bookshelf', 'bookshelf', 80, 30))
    h.add(hall, ('Shoe rack', 'storage', 80, 30), ('Coat closet', 'wardrobe', 100, 50),
          ('Storage cabinet', 'storage', 80, 40))
    h.add(liv, ('Sofa, 3-seat', 'sofa', 220, 95), ('Armchair', 'armchair', 80, 85), ('TV stand', 'tv', 160, 40),
          ('Coffee table', 'coffee_table', 110, 60), ('Rug, large', 'rug', 240, 170),
          ('Bookshelf, wide', 'bookshelf', 120, 35), ('Bookshelf, wide', 'bookshelf', 120, 35), PLANT, LAMP, SIDE)
    h.add(wc, ('Toilet', 'toilet', 40, 65), ('Sink', 'sink', 60, 45))
    h.add(kit, ('Kitchen counter 120', 'counter', 120, 60), ('Kitchen counter 120', 'counter', 120, 60),
          ('Kitchen counter 60', 'counter', 60, 60), ('Fridge', 'appliance', 60, 65), ('Stove', 'appliance', 60, 60),
          ('Dishwasher', 'appliance', 60, 60), ('Dining table (6)', 'dining_table', 180, 95),
          CHAIR, CHAIR, CHAIR, CHAIR, CHAIR, CHAIR)
    h.add(office, ('Desk, large', 'desk', 160, 80), ('Office chair', 'chair', 55, 55),
          ('Bookshelf', 'bookshelf', 80, 30), ('Bookshelf', 'bookshelf', 80, 30), ('Armchair', 'armchair', 80, 85),
          SMALL_PLANT, LAMP)
    return h


def two_storey() -> Home:
    """A two-storey house: living spaces downstairs, bedrooms upstairs, stairs on both floors."""
    h = Home('Two-storey house', ('Ground floor', 'First floor'))
    # ground floor
    hall = h.room('Hallway', 'Hallway', rect(260, 520), 0, 0, material='slate')
    wc = h.room('Guest WC', 'Bathroom', rect(260, 160), 0, 530)
    liv = h.room('Living room', 'Living room', rect(560, 450), 270, 0, material='chevron', diagonal=True)
    kit = h.room('Kitchen and dining', 'Kitchen', rect(560, 330), 270, 460, material='concrete')
    h.door(hall, 3, 200, 100)                                      # entrance
    h.opening(hall, 1, 200, 110, 'doorway')                        # to the living room
    h.door(hall, 1, 400, 90, hinge='right')                        # to the kitchen
    h.door(wc, 0, 140, 75)
    for room, edge, off, w in ((liv, 0, 120, 200), (liv, 1, 120, 180), (kit, 2, 120, 160), (kit, 1, 90, 120),
                               (wc, 2, 90, 60)):
        h.opening(room, edge, off, w, 'window')
    for room, edge, off in ((liv, 1, 360), (liv, 2, 450), (kit, 1, 40), (kit, 0, 280), (hall, 3, 60)):
        h.opening(room, edge, off, 20, 'outlet')
    h.fixed(hall, 'Stairs', 'other', 100, 260, 130, 50, 90)
    h.add(hall, ('Shoe rack', 'storage', 80, 30), ('Coat closet', 'wardrobe', 100, 50), MIRROR)
    h.add(wc, ('Toilet', 'toilet', 40, 65), ('Sink', 'sink', 60, 45))
    h.add(liv, ('Sofa, 3-seat', 'sofa', 220, 95), ('Armchair', 'armchair', 80, 85), ('TV stand', 'tv', 160, 40),
          ('Coffee table', 'coffee_table', 110, 60), ('Rug, large', 'rug', 240, 170), PLANT, LAMP, SIDE)
    h.add(kit, ('Kitchen counter 120', 'counter', 120, 60), ('Kitchen counter 120', 'counter', 120, 60),
          ('Fridge', 'appliance', 60, 65), ('Stove', 'appliance', 60, 60), ('Dishwasher', 'appliance', 60, 60),
          ('Dining table (6)', 'dining_table', 180, 95), CHAIR, CHAIR, CHAIR, CHAIR, CHAIR, CHAIR, SMALL_PLANT)
    # first floor
    land = h.room('Landing', 'Hallway', rect(260, 520), 0, 0, floor=1, material='oak')
    bed1 = h.room('Main bedroom', 'Bedroom', rect(560, 400), 270, 0, floor=1, material='carpet', diagonal=True)
    bed2 = h.room('Bedroom 2', 'Bedroom', rect(300, 380), 270, 410, floor=1, material='oak')
    bath = h.room('Bathroom', 'Bathroom', rect(250, 380), 580, 410, floor=1)
    h.opening(land, 1, 200, 100, 'doorway')
    h.door(bed2, 3, 40, 85)
    h.door(land, 2, 40, 80)
    h.door(bath, 0, 30, 80, hinge='right')
    for room, edge, off, w in ((bed1, 0, 180, 200), (bed1, 1, 110, 160), (bed2, 2, 90, 120), (bath, 1, 140, 80),
                               (land, 3, 300, 90)):
        h.opening(room, edge, off, w, 'window')
    for room, edge, off in ((bed1, 3, 300), (bed1, 1, 40), (bed2, 1, 200)):
        h.opening(room, edge, off, 20, 'outlet')
    h.fixed(land, 'Stairs', 'other', 100, 260, 130, 50, 90)
    h.add(bed1, BED['king'], NIGHT, NIGHT, ('Wardrobe, large', 'wardrobe', 200, 60), ('Armchair', 'armchair', 80, 85),
          ('Rug, large', 'rug', 240, 170), LAMP, PLANT)
    h.add(bed2, BED['single'], NIGHT, ('Desk', 'desk', 120, 60), ('Office chair', 'chair', 55, 55),
          ('Wardrobe', 'wardrobe', 100, 60), SMALL_PLANT)
    h.add(bath, ('Bathtub', 'bath', 170, 75), ('Toilet', 'toilet', 40, 65), ('Sink', 'sink', 60, 45), BASKET)
    h.add(land, ('Bookshelf', 'bookshelf', 80, 30), SMALL_PLANT)
    return h


def arrange(window: 'rp.MainWindow', plan: dict, seed: int = 0, diagonal: set[int] | None = None) -> dict:
    """Loads ``plan`` into ``window``, auto-arranges every room and returns the arranged plan.

    Args:
        window: A Room Planner main window (may be hidden).
        plan: Plan dictionary with unplaced furniture.
        seed: Random seed for the arranger, so the result is reproducible.
        diagonal: Ids of rooms in which 45° placements are allowed.

    Returns:
        The plan as the program would save it, with furniture positions filled in.
    """
    scene = window.scene
    scene.load_dict(plan)
    for room in scene.rooms:
        furn = [f for f in scene.furn if f.room_id == room.rid]
        specs = [rp.Spec(f.uid, f.name, f.cat, f.w, f.d, (f.x(), f.y(), f.rotation()) if f.locked else None)
                 for f in furn]
        result = rp.Arranger(room.global_poly(), scene.openings_for(room), specs, room.rtype,
                             seed=seed, time_limit=4.0, any_angle=room.rid in (diagonal or set())).run()
        for f in furn:
            if f.uid in result.placements:
                x, y, rot = result.placements[f.uid]
                f.setPos(x, y)
                f.setRotation(rot)
        missing = [f.name for f in furn if f.uid not in result.placements and not f.locked]
        print(f'  {room.name:<22} {result.quality:<12} {"not placed: " + ", ".join(missing) if missing else ""}')
    scene.update_collisions()
    return scene.to_dict()


def main() -> None:
    """Arranges every home and writes it to ``src/templates/<name>.json``."""
    path = os.path.join(ROOT, 'tools', '.scratch-settings.ini')
    from PySide6.QtCore import QSettings
    rp.QSettings = lambda *_: QSettings(path, QSettings.Format.IniFormat)   # leave your own settings alone
    app = rp.QApplication([])
    window = rp.MainWindow()
    for home in (studio(), two_bedroom(), family_house(), two_storey()):
        print(home.name)
        data = arrange(window, home.plan(), diagonal=home.diagonal)
        with open(os.path.join(TEMPLATE_DIR, f'{home.name}.json'), 'w', encoding='utf-8') as fh:
            json.dump(data, fh, indent=1)
    window.dirty = False
    del app


if __name__ == '__main__':
    main()
