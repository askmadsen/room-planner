"""Furniture, walls, doors and floors for the 3D view, built from simple shapes.

Every piece is made of blocks and round posts that follow its real width and depth, so there are no model files.
No Qt here: the functions return plain :class:`Part` lists, which ``gl_view.py`` draws.

Coordinates of a piece: centimetres, x to the right, y towards the front (the back stands at ``-d / 2``, like in the
plan), z up from the floor.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, replace

MATTE, WOOD, FABRIC, METAL, GLASS, CERAMIC, LEAF, LIT, MIRROR = range(9)
"""Surfaces. The floor materials follow in ``FLOORS``."""
FLOORS = {'oak': 10, 'walnut': 11, 'chevron': 12, 'tiles': 13, 'slate': 14, 'carpet': 15, 'concrete': 16}

Color = tuple[float, float, float]
WHITE: Color = (0.95, 0.95, 0.93)
DARK: Color = (0.13, 0.14, 0.16)
STEEL: Color = (0.70, 0.72, 0.75)
LEG: Color = (0.32, 0.22, 0.15)
LINEN: Color = (0.93, 0.92, 0.88)

WALL_HEIGHT, LOW_WALL, DOOR_HEIGHT, SILL, LINTEL = 250.0, 100.0, 210.0, 90.0, 210.0


@dataclass(frozen=True)
class Part:
    """One shape.

    Attributes:
        x, y, z: Centre.
        w, d, h: Full size.
        color: Red, green and blue, 0–1.
        r: Radius of the rounded edges. For a post with ``r = w / 2`` the shape is a cylinder.
        post: Only the upright edges are rounded (table legs, round tables, lamp shades).
        taper: Size at the top compared with the bottom (posts only).
        rot: Turned clockwise, seen from above, in degrees.
        mat: Surface.
        wall: For walls: the direction into the room, so walls that stand in the way can be hidden.
        uid: Which piece of furniture it belongs to.
    """

    x: float
    y: float
    z: float
    w: float
    d: float
    h: float
    color: Color
    r: float = 0.0
    post: bool = False
    taper: float = 1.0
    rot: float = 0.0
    mat: int = MATTE
    wall: tuple[float, float] | None = None
    uid: int = -1


def rgb(color: str) -> Color:
    """``'#rrggbb'`` as three numbers from 0 to 1."""
    c = color.lstrip('#')
    return int(c[0:2], 16) / 255, int(c[2:4], 16) / 255, int(c[4:6], 16) / 255


def tone(c: Color, k: float) -> Color:
    """Darker (``k < 1``) or lighter (``k > 1``, mixed with white)."""
    if k <= 1:
        return c[0] * k, c[1] * k, c[2] * k
    m = min(1.0, k - 1)
    return tuple(v + (1 - v) * m for v in c)  # type: ignore[return-value]


def block(x: float, y: float, z0: float, w: float, d: float, h: float, c: Color, mat: int = MATTE, r: float = 0.6,
          **more) -> Part:
    """A block that stands with its underside at ``z0``. The radius never exceeds half the smallest side."""
    return Part(x, y, z0 + h / 2, w, d, h, c, r=max(0.0, min(r, w / 2, d / 2, h / 2)), mat=mat, **more)


def post(x: float, y: float, z0: float, size: float, h: float, c: Color, mat: int = MATTE, d: float | None = None,
         taper: float = 1.0, r: float | None = None, **more) -> Part:
    """A round post, or an oval one when ``d`` is given."""
    d = size if d is None else d
    return Part(x, y, z0 + h / 2, size, d, h, c, r=min(size, d) / 2 if r is None else min(r, size / 2, d / 2),
                post=True, taper=taper, mat=mat, **more)


def legs(w: float, d: float, h: float, c: Color, size: float = 4.0, inset: float = 3.0, mat: int = WOOD) -> list[Part]:
    """Four legs under a table or a sofa."""
    x, y = w / 2 - inset - size / 2, d / 2 - inset - size / 2
    return [block(sx * x, sy * y, 0, size, size, h, c, mat) for sx in (-1, 1) for sy in (-1, 1)]


def fronts(w: float, d: float, z0: float, h: float, c: Color, columns: int, rows: int, handle: str = 'bar') -> list[Part]:
    """Doors or drawers on the front of a cabinet, with handles."""
    out, gap = [], 0.8
    cw, rh = w / columns, h / rows
    for i in range(columns):
        for j in range(rows):
            x, z = -w / 2 + (i + 0.5) * cw, z0 + j * rh
            out.append(block(x, d / 2 + 0.8, z + gap / 2, cw - gap, 1.8, rh - gap, c, WOOD))
            if handle == 'bar':
                out.append(block(x, d / 2 + 2.6, z + rh * 0.72, min(16, cw * 0.4), 1.4, 1.2, STEEL, METAL))
            elif handle == 'side':
                side = 1 if i % 2 == 0 else -1
                out.append(block(x + side * (cw / 2 - 4), d / 2 + 2.6, z + rh * 0.42, 1.4, 1.4, min(22, rh * 0.3), STEEL,
                                 METAL))
    return out


# ---------------------------------------------------------------- furniture
def _bed(w, d, c, name, rng):
    n = 2 if w >= 130 else 1
    pw = min(70, w / n - 8)
    frame = tone(LEG, 1.12)
    out = [block(0, 0, 8, w, d, 20, frame, WOOD), block(0, -d / 2 + 2.5, 8, w, 5, 82, frame, WOOD, 1.5)]
    out += legs(w, d, 9, LEG, 6)
    out += [block(0, 2, 27, w - 5, d - 8, 21, LINEN, FABRIC, 5)]
    out += [block(0, d * 0.13, 31, w - 1, d * 0.72, 23, c, FABRIC, 6)]
    out += [block(0, -d * 0.19, 47, w - 1.5, d * 0.13, 9.5, tone(LINEN, 1.3), FABRIC, 4)]
    for i in range(n):
        out.append(block((i - (n - 1) / 2) * (w / n), -d / 2 + 30, 46, pw, 42, 15, WHITE, FABRIC, 7,
                         rot=rng.uniform(-3, 3)))
    return out


def _nightstand(w, d, c, name, rng):
    out = [block(0, -0.8, 12, w, d - 1.8, 38, c, WOOD, 1), *fronts(w - 2, d - 3.4, 13, 36, tone(c, 1.08), 1, 2)]
    out += legs(w, d - 2, 12, LEG, 3)
    s = min(w, d)
    out += [post(0, -d * 0.12, 50, s * 0.32, 2, STEEL, METAL), post(0, -d * 0.12, 52, 2, 12, STEEL, METAL),
            post(0, -d * 0.12, 62, s * 0.52, 16, (1.0, 0.90, 0.70), LIT, taper=0.72)]
    return out


def _wardrobe(w, d, c, name, rng):
    n = max(1, round(w / 50))
    return [block(0, -1, 0, w, d - 2, 6, tone(c, 0.6), WOOD, 0), block(0, -1, 6, w, d - 2, 204, tone(c, 0.92), WOOD, 0.8),
            *fronts(w - 1, d - 3.6, 7, 202, tone(c, 1.08), n, 1, 'side')]


def _dresser(w, d, c, name, rng):
    out = [block(0, -1, 10, w, d - 2, 72, tone(c, 0.92), WOOD, 0.8), block(0, 0, 82, w + 1, d, 3, tone(c, 1.08), WOOD),
           *fronts(w - 3, d - 3.6, 11, 70, c, 2 if w > 75 else 1, 3)]
    out += legs(w, d - 2, 10, LEG, 5)
    out += [post(-w * 0.3, -d * 0.1, 85, 12, 20, (0.80, 0.84, 0.82), CERAMIC, taper=0.6)]
    return out


def _desk(w, d, c, name, rng):
    out = [block(0, 0, 71, w, d, 4, c, WOOD, 1)]
    out += [block(s * (w / 2 - 4), y, 0, 4, 4, 71, DARK, METAL) for s in (-1, 1) for y in (-d / 2 + 5, d / 2 - 5)]
    out += [block(s * (w / 2 - 4), 0, 66, 3.5, d - 12, 4, DARK, METAL) for s in (-1, 1)]
    dw = min(40, w * 0.32)
    out += [block(w / 2 - dw / 2 - 7, 0, 25, dw, d - 14, 45, tone(c, 0.93), WOOD),
            *[replace(p, x=p.x + w / 2 - dw / 2 - 7) for p in fronts(dw, d - 14, 26, 43, tone(c, 1.06), 1, 3)]]
    mw = min(60, w * 0.5)
    out += [post(0, -d / 2 + 14, 75, 20, 1.2, STEEL, METAL, d=14), block(0, -d / 2 + 11, 76, 4, 2, 16, STEEL, METAL),
            block(0, -d / 2 + 13, 86, mw, 3, mw * 0.58, DARK, METAL, 1),
            block(0, -d / 2 + 14.7, 87, mw - 2, 0.4, mw * 0.58 - 2, (0.26, 0.42, 0.62), LIT, 0),
            block(0, d * 0.13, 75, min(42, w * 0.35), 13, 1.6, WHITE, MATTE, 0.8),
            block(min(42, w * 0.35) / 2 + 9, d * 0.15, 75, 6, 10, 2.5, WHITE, MATTE, 1.2)]
    return out


def _chair(w, d, c, name, rng):
    if 'office' in name:
        out = [post(0, 0, 4, 5, 40, DARK, METAL), post(0, 0, 6, 9, 6, DARK, METAL)]
        for i in range(5):
            a = math.radians(72 * i + 20)
            reach = min(w, d) * 0.44
            out += [block(math.cos(a) * reach / 2, math.sin(a) * reach / 2, 6, reach, 4, 3.5, DARK, METAL, 1.5,
                          rot=math.degrees(a)),
                    post(math.cos(a) * reach, math.sin(a) * reach, 0, 5.5, 6, DARK)]
        seat = tone(c, 0.45)
        out += [block(0, 1, 43, w * 0.86, d * 0.82, 9, seat, FABRIC, 4),
                block(0, -d * 0.40, 56, w * 0.80, 7, 50, seat, FABRIC, 3.5),
                block(0, -d * 0.42, 42, 6, 4, 24, DARK, METAL)]
        out += [block(s * w * 0.44, 0, 62, 4.5, d * 0.46, 3, DARK, MATTE, 1.5) for s in (-1, 1)]
        out += [block(s * w * 0.44, 0, 48, 3, 4, 15, DARK, METAL) for s in (-1, 1)]
        return out
    out = legs(w, d, 43, LEG, 3.6, 1.5)
    out += [block(0, 0, 43, w, d, 3, tone(LEG, 1.12), WOOD, 1.2), block(0, 1, 45.5, w - 4, d - 6, 4, c, FABRIC, 2)]
    out += [block(s * (w / 2 - 3.3), -d / 2 + 3.3, 45, 3.6, 3.6, 45, LEG, WOOD) for s in (-1, 1)]
    out += [block(0, -d / 2 + 3.3, z, w - 7, 2.4, 9, tone(LEG, 1.12), WOOD, 1) for z in (58, 78)]
    return out


def _bookshelf(w, d, c, name, rng):
    h, out = 190, []
    out += [block(s * (w / 2 - 1.2), 0, 0, 2.4, d, h, c, WOOD) for s in (-1, 1)]
    out += [block(0, -d / 2 + 0.6, 0, w - 2, 1.2, h, tone(c, 0.8), WOOD, 0)]
    n = 5
    for i in range(n + 1):
        out.append(block(0, 0.4, 5 + i * (h - 8) / n, w - 4, d - 1, 2.4, tone(c, 1.05), WOOD))
    covers = [(0.62, 0.24, 0.22), (0.20, 0.36, 0.52), (0.86, 0.80, 0.66), (0.25, 0.42, 0.34), (0.80, 0.58, 0.24),
              (0.36, 0.30, 0.44), (0.90, 0.90, 0.87)]
    for i in range(n):
        z, x, end = 7.4 + 5 * 0 + i * (h - 8) / n, -w / 2 + 4, w / 2 - 5
        end -= rng.uniform(0, w * 0.35)
        while x < end:
            t = rng.uniform(2.6, 5.4)
            bh = rng.uniform(19, 28)
            out.append(block(x + t / 2, d * 0.02, z, t - 0.3, min(d - 6, rng.uniform(15, 21)), bh, rng.choice(covers),
                             MATTE, 0.3))
            x += t
    return out


def _sofa(w, d, c, name, rng, seats=None):
    arm = min(18, w * 0.16)
    seats = seats or (3 if w >= 200 else 2 if w >= 130 else 1)
    inner = w - 2 * arm
    out = legs(w, d, 9, LEG, 4.5, 4)
    out += [block(0, 0, 9, w, d, 19, tone(c, 0.9), FABRIC, 4), block(0, -d / 2 + 10, 20, w - 4, 20, 62, c, FABRIC, 7)]
    out += [block(s * (w / 2 - arm / 2), 1, 12, arm, d - 2, 48, c, FABRIC, 6) for s in (-1, 1)]
    for i in range(seats):
        x = -inner / 2 + (i + 0.5) * inner / seats
        out += [block(x, 9, 27, inner / seats - 0.6, d - 20, 17, tone(c, 1.08), FABRIC, 5),
                block(x, -d / 2 + 25, 40, inner / seats - 2, 17, 42, tone(c, 1.05), FABRIC, 7)]
    if seats > 1:
        for s, col in ((-1, (0.93, 0.80, 0.52)), (1, LINEN)):
            out.append(block(s * (inner / 2 - 17), -d / 2 + 39, 45, 34, 12, 30, col, FABRIC, 5.5, rot=-s * 9))
    return out


def _armchair(w, d, c, name, rng):
    return _sofa(w, d, c, name, rng, 1)


def _coffee_table(w, d, c, name, rng):
    out = [block(0, 0, 38, w, d, 4, c, WOOD, 1.5), block(0, 0, 14, w - 12, d - 12, 2, tone(c, 0.9), WOOD)]
    out += legs(w, d, 38, tone(c, 0.72), 4, 2.5)
    out += [block(-w * 0.2, 0, 42, 24, 17, 2.4, (0.24, 0.40, 0.50), rot=12), block(-w * 0.2, 0, 44.4, 21, 15, 2, LINEN,
                                                                                rot=4),
            post(w * 0.24, -d * 0.05, 42, 16, 6, (0.84, 0.86, 0.84), CERAMIC, taper=1.25)]
    return out


def _tv(w, d, c, name, rng):
    out = [block(0, -0.8, 10, w, d - 2, 34, tone(c, 0.9), WOOD, 1), *fronts(w - 2, d - 3.6, 11, 32, c, 3 if w > 120 else 2, 1)]
    out += legs(w, d - 2, 10, DARK, 4, 5, METAL)
    tw = min(w * 0.86, 145)
    out += [block(0, -d * 0.12, 44, tw * 0.3, 18, 1.4, DARK, METAL), block(0, -d * 0.12, 45, 6, 3, 9, DARK, METAL),
            block(0, -d * 0.12, 52, tw, 4, tw * 0.57, DARK, METAL, 1),
            block(0, -d * 0.12 + 2.1, 53.4, tw - 2.4, 0.5, tw * 0.57 - 2.8, (0.07, 0.09, 0.13), CERAMIC, 0)]
    return out


def _dining_table(w, d, c, name, rng):
    if 'round' in name:
        return [post(0, 0, 71, w, 4, c, WOOD, d=d), post(0, 0, 3, 11, 68, tone(c, 0.75), WOOD),
                post(0, 0, 0, w * 0.5, 4, tone(c, 0.7), WOOD, d=d * 0.5)]
    out = [block(0, 0, 71, w, d, 4, c, WOOD, 1.2), block(0, 0, 63, w - 14, d - 14, 8, tone(c, 0.85), WOOD)]
    out += legs(w, d, 71, tone(c, 0.8), 6.5, 3)
    out += [post(0, 0, 75, 13, 19, (0.72, 0.80, 0.80), CERAMIC, taper=0.62)]
    for i in range(7):
        a = i * 2.4
        out.append(block(math.cos(a) * 6, math.sin(a) * 6, 90 + 3 * (i % 4), 8, 8, 13, (0.34, 0.52, 0.30), LEAF, 4))
    return out


def _storage(w, d, c, name, rng):
    if 'shoe' in name:
        out = [block(s * (w / 2 - 1.2), 0, 0, 2.4, d, 60, c, WOOD) for s in (-1, 1)]
        out += [block(0, 0, z, w - 4, d, 2.2, tone(c, 1.05), WOOD) for z in (8, 32, 57)]
        for z in (10.2, 34.2):
            x = -w / 2 + 14
            while x < w / 2 - 10:
                col = rng.choice([DARK, (0.55, 0.38, 0.26), WHITE, (0.30, 0.36, 0.48)])
                out += [block(x + s * 4.6, 0, z, 8, min(26, d - 3), 8, col, MATTE, 3.4) for s in (-1, 1)]
                x += 22
        return out
    return [block(0, -1, 6, w, d - 2, 84, tone(c, 0.92), WOOD, 0.8), block(0, -1, 0, w - 4, d - 6, 6, tone(c, 0.5)),
            *fronts(w - 1, d - 3.6, 7, 82, c, max(1, round(w / 42)), 1, 'side')]


def _counter(w, d, c, name, rng):
    out = [block(0, -3, 0, w, d - 8, 10, DARK, MATTE, 0), block(0, -1.5, 10, w, d - 4, 76, tone(c, 0.95), MATTE, 0.4),
           *fronts(w - 0.6, d - 6.4, 11, 74, tone(c, 1.5), max(1, round(w / 60)), 1),
           block(0, 0, 86, w, d, 4, (0.36, 0.35, 0.35), CERAMIC, 0.6)]
    if 'sink' in name and w >= 60:
        out += [block(0, 1, 88.4, min(50, w - 14), d - 20, 2.2, STEEL, METAL, 1), post(0, -d / 2 + 7, 90, 3, 26, STEEL, METAL),
                block(0, -d / 2 + 15, 114, 2.6, 18, 2.6, STEEL, METAL, 1.2)]
    return out


def _appliance(w, d, c, name, rng):
    if 'fridge' in name:
        out = [block(0, -1.5, 2, w, d - 3, 183, tone(c, 0.95), CERAMIC, 1.5)]
        for z, h in ((3, 62), (66, 118)):
            out += [block(0, d / 2 - 1.5, z, w - 0.8, 3, h, tone(c, 1.35), CERAMIC, 1.2),
                    block(-w / 2 + 6, d / 2 + 1.5, z + (h - 34 if h < 100 else 6), 1.8, 2.6, 28, STEEL, METAL, 0.8)]
        return out
    out = [block(0, -1, 0, w, d - 2, 85, tone(c, 1.25), CERAMIC, 1), block(0, 0, 85, w, d, 3, tone(c, 1.4), CERAMIC, 1)]
    f = d / 2 - 1
    if any(k in name for k in ('stove', 'hob', 'oven')):
        out += [block(0, 0, 88, w - 3, d - 5, 0.8, DARK, CERAMIC, 0.4)]
        out += [post(sx * w * 0.22, sy * d * 0.21, 88.7, w * 0.29, 0.4, (0.30, 0.10, 0.09), MATTE) for sx in (-1, 1) for sy
                in (-1, 1)]
        out += [block(0, f, 18, w - 8, 2, 46, DARK, CERAMIC, 0.8), block(0, f + 3, 66, w - 14, 2, 2, STEEL, METAL)]
        out += [Part(-w * 0.32 + i * w * 0.21, f + 1.5, 76, 4, 3, 4, STEEL, r=1.5, mat=METAL) for i in range(4)]
    elif 'washing' in name:
        out += [Part(0, f + 0.6, 42, w * 0.62, 3, w * 0.62, STEEL, r=1.5, mat=METAL),
                Part(0, f + 1.4, 42, w * 0.46, 3, w * 0.46, (0.16, 0.20, 0.26), r=1.5, mat=CERAMIC),
                block(w * 0.18, f, 74, w * 0.4, 1.6, 7, DARK, CERAMIC)]
    else:
        out += [block(0, f, 10, w - 1, 2, 64, tone(c, 1.45), CERAMIC, 0.8), block(0, f + 2, 66, w * 0.5, 2, 2, STEEL, METAL),
                block(0, f, 75, w - 1, 2, 9, (0.34, 0.36, 0.40), CERAMIC, 0.8)]
    return out


def _toilet(w, d, c, name, rng):
    c = WHITE
    return [block(0, -d / 2 + 8, 36, w * 0.94, 16, 40, c, CERAMIC, 3), block(0, -d / 2 + 8, 75, w, 17, 3, c, CERAMIC, 1.4),
            post(0, d * 0.10, 0, w * 0.62, 34, c, CERAMIC, d=d * 0.52, taper=1.28),
            post(0, d * 0.13, 34, w * 0.92, 6, c, CERAMIC, d=d * 0.70), post(0, d * 0.13, 40, w * 0.94, 3, tone(c, 0.94),
                                                                            CERAMIC, d=d * 0.71)]


def _sink(w, d, c, name, rng):
    return [block(0, -1, 30, w, d - 2, 50, (0.52, 0.46, 0.40), WOOD, 0.8),
            *fronts(w - 1, d - 3.6, 31, 48, (0.60, 0.53, 0.46), 1 if w < 70 else 2, 2),
            block(0, 0, 80, w, d, 8, WHITE, CERAMIC, 2), post(0, d * 0.06, 87.6, w * 0.62, 0.8, (0.76, 0.80, 0.83), CERAMIC,
                                                            d=d * 0.56),
            post(0, -d / 2 + 6, 88, 3, 14, STEEL, METAL), block(0, -d / 2 + 11, 100, 2.6, 13, 2.4, STEEL, METAL, 1.1),
            block(0, -d / 2 + 0.8, 118, w * 0.92, 1.4, 66, (0.80, 0.86, 0.90), MIRROR, 0.6)]


def _bath(w, d, c, name, rng):
    if 'shower' in name or (max(w, d) < 125 and 'tub' not in name):
        glass = (0.75, 0.88, 0.92)
        return [block(0, 0, 0, w, d, 5, WHITE, CERAMIC, 1.5), post(w * 0.2, 0, 5, 9, 0.6, STEEL, METAL),
                post(-w * 0.28, -d / 2 + 3, 90, 2.2, 110, STEEL, METAL), block(-w * 0.28, -d / 2 + 14, 198, 2.2, 24, 2.2, STEEL,
                                                                              METAL, 1),
                post(-w * 0.28, -d / 2 + 25, 195, 22, 2, STEEL, METAL),
                block(0, d / 2 - 0.6, 5, w, 1, 190, glass, GLASS, 0), block(w / 2 - 0.6, 0, 5, 1, d, 190, glass, GLASS, 0),
                block(w / 2 - 0.8, d / 2 - 0.8, 5, 2, 2, 191, STEEL, METAL)]
    t = 7
    out = [block(0, 0, 0, w, d, 16, WHITE, CERAMIC, 2), block(0, 0, 40, w - 2 * t, d - 2 * t, 1, (0.70, 0.86, 0.92), CERAMIC, 0)]
    out += [block(s * (w / 2 - t / 2), 0, 8, t, d, 50, WHITE, CERAMIC, 2.5) for s in (-1, 1)]
    out += [block(0, s * (d / 2 - t / 2), 8, w, t, 50, WHITE, CERAMIC, 2.5) for s in (-1, 1)]
    out += [post(-w / 2 + t / 2, 0, 58, 3, 14, STEEL, METAL), block(-w / 2 + t / 2 + 7, 0, 70, 16, 2.6, 2.6, STEEL, METAL, 1.2)]
    return out


def _rug(w, d, c, name, rng):
    return [block(0, 0, 0.1, w, d, 1.4, tone(c, 0.82), FABRIC, 0.6),
            block(0, 0, 0.3, w - 14, d - 14, 1.5, tone(c, 1.25), FABRIC, 0.3),
            block(0, 0, 0.5, w - 26, d - 26, 1.6, c, FABRIC, 0.3)]


def _plant(w, d, c, name, rng):
    s = min(w, d)
    tall = 2.5 if s >= 42 else 1.7
    pot = s * 0.5
    out = [post(0, 0, 0, pot * 0.76, pot * 0.8, (0.88, 0.86, 0.82), CERAMIC, taper=1.3),
           post(0, 0, pot * 0.8 - 1, pot * 0.86, 1.5, (0.22, 0.16, 0.12)),
           post(0, 0, pot * 0.7, 2.6, s * tall * 0.5, (0.40, 0.30, 0.20), WOOD)]
    for i in range(22):
        a, up = i * 2.39996, i / 21
        reach = s * 0.42 * math.sin(math.pi * (0.22 + 0.70 * up))
        size = s * rng.uniform(0.26, 0.36)
        out.append(Part(math.cos(a) * reach * 0.78, math.sin(a) * reach * 0.78, pot + s * (0.25 + (tall - 0.55) * up), size,
                        size * 0.62, size * 0.55, tone(c, rng.uniform(0.72, 1.12)), r=size * 0.27, rot=math.degrees(a),
                        mat=LEAF))
    return out


def _lamp(w, d, c, name, rng):
    s = min(w, d)
    return [post(0, 0, 0, s * 0.66, 2.4, DARK, METAL), post(0, 0, 2, 2.4, 130, DARK, METAL),
            post(0, 0, 124, s * 0.98, 30, (1.0, 0.91, 0.72), LIT, taper=0.72)]


def _side_table(w, d, c, name, rng):
    return [post(0, 0, 50, w, 3, c, WOOD, d=d), post(0, 0, 2, 4, 48, tone(c, 0.7), WOOD),
            post(0, 0, 0, w * 0.6, 2.4, tone(c, 0.7), WOOD, d=d * 0.6), post(w * 0.1, 0, 53, 8, 9, WHITE, CERAMIC)]


def _mirror(w, d, c, name, rng):
    return [block(0, 0, 0, w, min(d, 5), 170, LEG, WOOD, 1.5),
            block(0, min(d, 5) / 2 + 0.1, 4, w - 7, 0.6, 162, (0.80, 0.86, 0.90), MIRROR, 0.2)]


def _basket(w, d, c, name, rng):
    out = [post(0, 0, 0, w * 0.86, 50, c, FABRIC, d=d * 0.86, taper=1.12)]
    out += [post(0, 0, z, w * (0.89 + 0.0021 * z), 2, tone(c, 0.8), FABRIC, d=d * (0.89 + 0.0021 * z)) for z in range(6, 48, 9)]
    return out + [block(0, 0, 45, w * 0.78, d * 0.76, 11, LINEN, FABRIC, 5)]


def _stairs(w, d, c, name, rng):
    n = max(6, round(d / 24))
    run = d / n
    return [block(0, d / 2 - (i + 0.5) * run, 0, w, run + 0.4, (i + 1) * WALL_HEIGHT / (n + 1), tone((0.72, 0.56, 0.40), 1.05),
                  WOOD, 0.8) for i in range(n)]


def _other(w, d, c, name, rng):
    if 'stair' in name:
        return _stairs(w, d, c, name, rng)
    return [block(0, 0, 0, w, d, 80, c, MATTE, 2)]


BUILD = {'bed': _bed, 'nightstand': _nightstand, 'wardrobe': _wardrobe, 'dresser': _dresser, 'desk': _desk, 'chair': _chair,
         'bookshelf': _bookshelf, 'sofa': _sofa, 'armchair': _armchair, 'tv': _tv, 'coffee_table': _coffee_table,
         'dining_table': _dining_table, 'storage': _storage, 'counter': _counter, 'appliance': _appliance,
         'toilet': _toilet, 'sink': _sink, 'bath': _bath, 'rug': _rug, 'plant': _plant, 'lamp': _lamp,
         'side_table': _side_table, 'mirror': _mirror, 'basket': _basket, 'other': _other}


def furniture(cat: str, name: str, w: float, d: float, color: str, uid: int = 0) -> list[Part]:
    """The shapes of one piece of furniture, standing in its own middle.

    Args:
        cat: Category from ``arranger.CATEGORIES``.
        name: Its name, which tells an office chair from a dining chair.
        w, d: Width and depth in centimetres.
        color: ``'#rrggbb'``.
        uid: Number of the piece. Gives each bookshelf its own books, the same every time.

    Returns:
        The parts.
    """
    parts = BUILD.get(cat, _other)(max(w, 4.0), max(d, 4.0), rgb(color), name.lower(), random.Random(uid))
    good = [p for p in parts if min(p.w, p.d, p.h) > 0]              # details that do not fit on a tiny piece
    return good or _other(max(w, 4.0), max(d, 4.0), rgb(color), '', random.Random(uid))


def place(parts: list[Part], x: float, y: float, rot: float, uid: int = -1) -> list[Part]:
    """Moves parts from the middle of a piece to its place in the plan."""
    a = math.radians(rot)
    c, s = math.cos(a), math.sin(a)
    return [replace(p, x=x + p.x * c - p.y * s, y=y + p.x * s + p.y * c, rot=p.rot + rot, uid=uid) for p in parts]


# --------------------------------------------------------------------- rooms
def _along(a, b, n, t0, t1, thick, z0, z1, color, mat=MATTE, out=0.0, wall=True, r=0.0):
    """A slab along a wall from a to b, from ``t0`` to ``t1`` cm along it. ``out``: how far into the room it starts."""
    length = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
    tx, ty = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    if t1 - t0 < 0.3 or z1 - z0 < 0.3:
        return []
    m, off = (t0 + t1) / 2, out - thick / 2
    return [Part(a[0] + tx * m + n[0] * off, a[1] + ty * m + n[1] * off, (z0 + z1) / 2, t1 - t0, thick, z1 - z0, color, r=r,
                 rot=math.degrees(math.atan2(ty, tx)), mat=mat, wall=tuple(n) if wall else None)]


def room_parts(rooms: list[dict], openings: list[dict], top: float) -> list[Part]:
    """Walls, skirting boards, windows and doors.

    Args:
        rooms: ``{'poly': corners, 'edges': edge_info(poly)}``.
        openings: ``{'room': index, 'edge': int, 'a', 'b': ends on the wall, 'kind', 'hinge': point, 'swing': 'in'}``.
        top: Height of the walls.

    Returns:
        The parts. Those that belong to a wall know which way the room is.
    """
    out: list[Part] = []
    paint, trim, wood = (0.93, 0.915, 0.885), (0.97, 0.97, 0.96), (0.78, 0.62, 0.45)
    thick = 10.0
    for ri, room in enumerate(rooms):
        edges = room['edges']
        for ei, (p, q, t, length, n) in enumerate(edges):
            before, after = edges[ei - 1], edges[(ei + 1) % len(edges)]
            # At an outer corner both walls grow by their thickness, so there is no hole in the corner
            grow0 = thick if before[2][0] * n[0] + before[2][1] * n[1] < 0 else 0
            grow1 = thick if after[2][0] * n[0] + after[2][1] * n[1] > 0 else 0
            cuts = []
            for o in openings:
                if o['room'] == ri and o['edge'] == ei and o['kind'] != 'outlet':
                    s = sorted((e[0] - p[0]) * t[0] + (e[1] - p[1]) * t[1] for e in (o['a'], o['b']))
                    cuts.append((max(0.0, s[0]), min(length, s[1]), o))
            pos = -grow0
            for s0, s1, o in sorted(cuts, key=lambda c: c[0]):
                out += _along(p, q, n, pos, s0, thick, 0, top, paint)
                out += _along(p, q, n, max(0, pos), s0, 1.4, 0, min(8, top), trim, out=1.4)
                window = o['kind'] == 'window'
                head = LINTEL if window else DOOR_HEIGHT
                if window:
                    out += _along(p, q, n, s0, s1, thick, 0, min(SILL, top), paint)
                    out += _along(p, q, n, s0, s1, 1.4, 0, min(8, top), trim, out=1.4)
                    if top >= SILL:
                        out += _along(p, q, n, s0 - 3, s1 + 3, thick + 6, SILL - 1, SILL + 2, trim, out=5, r=0.8)
                    if top > SILL + 20:
                        z0, z1, f = SILL + 2, min(LINTEL, top), 5
                        for a0, a1 in ((s0, s0 + f), (s1 - f, s1)) + ((((s0 + s1) / 2 - 2, (s0 + s1) / 2 + 2),)
                                                                      if s1 - s0 > 90 else ()):
                            out += _along(p, q, n, a0, a1, 6, z0, z1, trim, out=-2)
                        out += _along(p, q, n, s0, s1, 6, z0, z0 + f, trim, out=-2)
                        out += _along(p, q, n, s0, s1, 6, z1 - f, z1, trim, out=-2)
                        out += _along(p, q, n, s0 + f, s1 - f, 1, z0 + f, z1 - f, (0.72, 0.86, 0.94), GLASS, out=-4)
                elif top > 20:
                    z1 = min(DOOR_HEIGHT, top)
                    out += _along(p, q, n, s0 - 5, s0 + 1, thick + 3, 0, z1, trim, out=1.5)
                    out += _along(p, q, n, s1 - 1, s1 + 5, thick + 3, 0, z1, trim, out=1.5)
                    if top > DOOR_HEIGHT:
                        out += _along(p, q, n, s0 - 5, s1 + 5, thick + 3, DOOR_HEIGHT - 1, DOOR_HEIGHT + 5, trim, out=1.5)
                    if o['kind'] == 'door' and o.get('hinge'):
                        out += _door(o, t, n, s1 - s0, min(DOOR_HEIGHT - 2, top), wood)
                if top > head:
                    out += _along(p, q, n, s0, s1, thick, head, top, paint)
                pos = s1
            out += _along(p, q, n, pos, length + grow1, thick, 0, top, paint)
            out += _along(p, q, n, max(0, pos), length, 1.4, 0, min(8, top), trim, out=1.4)
    return out


def _door(o: dict, t, n, width: float, h: float, color: Color) -> list[Part]:
    """A door standing open, on its own hinge side and opening the way the plan shows."""
    hx, hy = o['hinge']
    ox, oy = o['b'] if math.dist(o['hinge'], o['a']) < math.dist(o['hinge'], o['b']) else o['a']
    along = (ox - hx) * t[0] + (oy - hy) * t[1]
    side = 1 if o.get('swing', 'in') == 'in' else -1
    a = math.radians(78)
    dx = t[0] * math.copysign(1, along) * math.cos(a) + n[0] * side * math.sin(a)
    dy = t[1] * math.copysign(1, along) * math.cos(a) + n[1] * side * math.sin(a)
    if side < 0:
        hx, hy = hx - n[0] * 10, hy - n[1] * 10
    rot, w = math.degrees(math.atan2(dy, dx)), width - 2
    at = lambda k: (hx + dx * w * k, hy + dy * w * k)  # noqa: E731
    (x, y), (kx, ky) = at(0.5), at(0.93)
    parts = [Part(x, y, 1 + h / 2, w, 4, h - 1, color, r=0.6, rot=rot, mat=WOOD)]
    if h > 105:
        parts.append(Part(kx, ky, 102, 11, 11, 2, STEEL, r=0.9, rot=rot, mat=METAL))
    return parts


def triangles(poly: list[tuple[float, float]]) -> list[tuple[int, int, int]]:
    """Cuts a floor of any shape into triangles (ear clipping). Returns corner numbers."""
    idx = list(range(len(poly)))
    area = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in idx)
    if area < 0:
        idx.reverse()

    def cross(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    out = []
    while len(idx) > 3:
        for k in range(len(idx)):
            i, j, m = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = poly[i], poly[j], poly[m]
            if cross(a, b, c) <= 1e-9:
                if abs(cross(a, b, c)) <= 1e-9:
                    idx.pop(k)
                    break
                continue
            if any(cross(a, b, poly[v]) >= 0 and cross(b, c, poly[v]) >= 0 and cross(c, a, poly[v]) >= 0
                   for v in idx if v not in (i, j, m)):
                continue
            out.append((i, j, m))
            idx.pop(k)
            break
        else:
            break
    if len(idx) == 3:
        out.append((idx[0], idx[1], idx[2]))
    return out
