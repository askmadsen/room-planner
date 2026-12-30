"""
arranger.py - geometry helpers and rule-based furniture auto-arrangement.

Pure Python, no GUI dependencies. All lengths are in centimetres.
Rooms are rectilinear polygons (90 degree corners only). Auto-arranged
furniture is placed at 0/90/180/270 degree rotations, and with ``any_angle`` also
diagonally (45 degrees) in room corners and in free space. Collision tests use the
axis-aligned bounding box of every item and zone, which is exact for straight items and
on the safe side for diagonal ones.

Furniture orientation convention (rotation 0): the "front" of an item points
towards +y (down on screen), the "back" towards -y. Rotation is clockwise in
screen coordinates (same as Qt's QGraphicsItem.setRotation).
"""
from __future__ import annotations

import math
import random
import time
from collections import deque
from dataclasses import dataclass, field

EPS = 0.5          # geometric tolerance (cm)
STEP = 10.0        # sliding step along walls (cm)
INT_WALL = 10.0    # interior wall thickness (between rooms)
OUTLET_DEPTH = 20.0  # floor strip in front of a power outlet that furniture must leave free (cm)
EXT_WALL = 20.0    # exterior wall thickness

FRONT = {0: (0.0, 1.0), 90: (-1.0, 0.0), 180: (0.0, -1.0), 270: (1.0, 0.0)}
LAT = {0: (1.0, 0.0), 90: (0.0, 1.0), 180: (-1.0, 0.0), 270: (0.0, -1.0)}


# --------------------------------------------------------------------------
# Categories, rules and room types
# --------------------------------------------------------------------------
CATEGORIES = {  # key: (label, colour)
    'bed': ('Bed', '#6f8fc4'),
    'nightstand': ('Nightstand', '#7fa88f'),
    'wardrobe': ('Wardrobe', '#8d7a66'),
    'dresser': ('Dresser', '#a3825f'),
    'desk': ('Desk', '#c7a26a'),
    'chair': ('Chair', '#9aa3ad'),
    'bookshelf': ('Bookshelf', '#7d6a57'),
    'sofa': ('Sofa', '#8e72b3'),
    'armchair': ('Armchair', '#b9786f'),
    'tv': ('TV / TV stand', '#5a5f6b'),
    'coffee_table': ('Coffee table', '#9c7b5c'),
    'dining_table': ('Dining table', '#b58457'),
    'storage': ('Storage', '#8a8f73'),
    'counter': ('Kitchen counter', '#a9b2ba'),
    'appliance': ('Appliance', '#cfd4d9'),
    'toilet': ('Toilet', '#e4e8ec'),
    'sink': ('Sink', '#c9dbe6'),
    'bath': ('Bath / shower', '#a8cbe0'),
    'rug': ('Rug', '#d6a6a0'),
    'plant': ('Plant', '#5f9e5a'),
    'lamp': ('Floor lamp', '#d8c48f'),
    'side_table': ('Side table', '#a07c58'),
    'mirror': ('Mirror', '#b9c8d4'),
    'basket': ('Laundry basket', '#c8ad84'),
    'other': ('Other', '#8c949e'),
}

# front  = free space needed in front of the item (cm)
# side   = free space at the sides (side_any: at least one side is enough)
# around = free space on all sides (free-standing items)
# allow  = categories that may stand inside this item's clearance zone
RULES = {
    'bed': dict(prio=1, place='wall', front=60, side=50, side_any=True, side_span=0.65,
                allow={'nightstand', 'rug'}, access=True),
    'wardrobe': dict(prio=2, place='wall', front=70, allow={'rug'}, access=True, tall=True),
    'desk': dict(prio=3, place='wall', front=80, allow={'chair', 'rug'}, access=True),
    'tv': dict(prio=4, place='wall', front=0),
    'sofa': dict(prio=5, place='wall', front=70, allow={'coffee_table', 'rug'}, access=True),
    'dining_table': dict(prio=6, place='free', around=70, allow={'chair', 'rug'}),
    'counter': dict(prio=6, place='wall', front=100, allow={'rug'}, access=True),
    'appliance': dict(prio=6, place='wall', front=90, allow={'rug'}, access=True, tall=True),
    'bath': dict(prio=6, place='wall', front=60, allow={'rug'}, access=True),
    'toilet': dict(prio=6, place='wall', front=60, side=15, allow={'rug'}, access=True),
    'sink': dict(prio=6, place='wall', front=60, allow={'rug'}, access=True),
    'bookshelf': dict(prio=7, place='wall', front=60, allow={'rug'}, access=True, tall=True),
    'dresser': dict(prio=7, place='wall', front=65, allow={'rug'}, access=True),
    'storage': dict(prio=7, place='wall', front=60, allow={'rug'}, access=True),
    'armchair': dict(prio=8, place='wall', front=50, allow={'coffee_table', 'rug'}, access=True),
    'other': dict(prio=8, place='wall', front=50, allow={'rug'}),
    'nightstand': dict(prio=9, place='wall'),
    'chair': dict(prio=9, place='wall'),
    'coffee_table': dict(prio=9, place='free'),
    'rug': dict(prio=10, place='free'),
    'mirror': dict(prio=9, place='wall', front=40, allow={'rug'}),
    'side_table': dict(prio=9, place='wall'),
    'plant': dict(prio=10, place='wall', corner=True),
    'lamp': dict(prio=10, place='wall', corner=True),
    'basket': dict(prio=10, place='wall'),
}

DIAGONAL = {'armchair', 'tv', 'desk', 'plant', 'lamp', 'rug', 'coffee_table'}
"""Labels that may stand at 45 degrees when diagonal placement is switched on."""

ROOM_TYPES = {
    'Bedroom': dict(prio={'bed': 0, 'wardrobe': 1}),
    'Living room': dict(prio={'tv': 0, 'sofa': 1}, front_mult={'sofa': 1.15}),
    'Office': dict(prio={'desk': 0, 'bookshelf': 2}, window_bonus=2.0),
    'Dining room': dict(prio={'dining_table': 0}, chairs_to='dining_table'),
    'Kitchen': dict(prio={'counter': 0, 'appliance': 0, 'dining_table': 4},
                    chairs_to='dining_table', cluster={'counter', 'appliance'}),
    'Hallway': dict(front_mult_all=0.8, walk_extra=8),
    'Bathroom': dict(prio={'bath': 0, 'toilet': 1, 'sink': 2},
                     corner_bonus={'bath': 3.0, 'toilet': 1.0}),
    'Other': dict(),
}


# --------------------------------------------------------------------------
# Geometry
# --------------------------------------------------------------------------
def front_vec(rot):
    """Unit vector the front of an item points to at rotation ``rot`` (degrees, clockwise)."""
    if rot in FRONT:
        return FRONT[rot]
    th = math.radians(rot)
    return (-math.sin(th), math.cos(th))


def lat_vec(rot):
    """Unit vector along the item's width at rotation ``rot``."""
    if rot in LAT:
        return LAT[rot]
    th = math.radians(rot)
    return (math.cos(th), math.sin(th))


def rot_for_front(f):
    """Rotation (degrees, 0 <= r < 360) at which an item's front points along vector ``f``."""
    for r, v in FRONT.items():
        if abs(v[0] - f[0]) < 1e-6 and abs(v[1] - f[1]) < 1e-6:
            return r
    r = round(math.degrees(math.atan2(-f[0], f[1])), 6) % 360
    return int(round(r)) if abs(r - round(r)) < 1e-6 else r


def is_axis(rot):
    """True for 0/90/180/270 degree rotations."""
    return rot in FRONT


def oriented_aabb(cx, cy, rot, local):
    """Axis-aligned box around a rectangle given in an item's local frame.

    Args:
        cx, cy: Item centre.
        rot: Item rotation in degrees.
        local: (x0, y0, x1, y1) in local coordinates: x along the width, y towards the front.

    Returns:
        (x0, y0, x1, y1) in room coordinates.
    """
    f, l = front_vec(rot), lat_vec(rot)
    pts = [(cx + l[0] * x + f[0] * y, cy + l[1] * x + f[1] * y)
           for x in (local[0], local[2]) for y in (local[1], local[3])]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def rect_overlap(a, b, eps=EPS):
    return a[0] < b[2] - eps and b[0] < a[2] - eps and a[1] < b[3] - eps and b[1] < a[3] - eps


def point_in_poly(x, y, poly):
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y):
            xc = (xj - xi) * (y - yi) / (yj - yi) + xi
            if x < xc:
                inside = not inside
        j = i
    return inside


def rect_in_poly(r, poly):
    """True if axis-aligned rect r=(x0,y0,x1,y1) lies inside rectilinear poly."""
    if r[2] - r[0] <= 0 or r[3] - r[1] <= 0:
        return False
    if not point_in_poly((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, poly):
        return False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if abs(y1 - y2) < 1e-9:
            if r[1] + EPS < y1 < r[3] - EPS and min(x1, x2) < r[2] - EPS and max(x1, x2) > r[0] + EPS:
                return False
        else:
            if r[0] + EPS < x1 < r[2] - EPS and min(y1, y2) < r[3] - EPS and max(y1, y2) > r[1] + EPS:
                return False
    return True


def aabb(cx, cy, w, d, rot):
    th = math.radians(rot)
    c, s = abs(math.cos(th)), abs(math.sin(th))
    hx = (w * c + d * s) / 2
    hy = (w * s + d * c) / 2
    return (round(cx - hx, 6), round(cy - hy, 6), round(cx + hx, 6), round(cy + hy, 6))


def polygon_area(poly):
    a = 0.0
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        a += x0 * y1 - x1 * y0
    return abs(a) / 2


def polygon_centroid(poly):
    a = cx = cy = 0.0
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        cr = x0 * y1 - x1 * y0
        a += cr
        cx += (x0 + x1) * cr
        cy += (y0 + y1) * cr
    if abs(a) < 1e-9:
        return poly[0]
    a /= 2
    return (cx / (6 * a), cy / (6 * a))


def edge_info(poly):
    """List of (p, q, t, L, n): endpoints, unit direction, length, inward normal."""
    out = []
    n = len(poly)
    for i in range(n):
        p = poly[i]
        q = poly[(i + 1) % n]
        dx, dy = q[0] - p[0], q[1] - p[1]
        L = math.hypot(dx, dy)
        t = (round(dx / L) + 0.0, round(dy / L) + 0.0)
        n1 = (-t[1] + 0.0, t[0] + 0.0)
        mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        nn = n1 if point_in_poly(mx + n1[0] * 2, my + n1[1] * 2, poly) else (-n1[0] + 0.0, -n1[1] + 0.0)
        out.append((p, q, t, L, nn))
    return out


def _segments_intersect(a, b, c, d):
    def orient(p, q, r):
        v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return 0 if abs(v) < 1e-9 else (1 if v > 0 else -1)

    def on(p, q, r):
        return (min(p[0], q[0]) - 1e-9 <= r[0] <= max(p[0], q[0]) + 1e-9 and
                min(p[1], q[1]) - 1e-9 <= r[1] <= max(p[1], q[1]) + 1e-9)

    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    if o1 != o2 and o3 != o4:
        return True
    return ((o1 == 0 and on(a, b, c)) or (o2 == 0 and on(a, b, d)) or
            (o3 == 0 and on(c, d, a)) or (o4 == 0 and on(c, d, b)))


def poly_from_sides(sides, tol=0.5):
    """Build a polygon from [(length, 'R'|'L'), ...].

    Walking starts at (0,0) heading east (right on screen). After each side we
    turn right or left by 90 degrees. Returns (poly, None) or (None, error).
    """
    if len(sides) < 4:
        return None, 'A room needs at least 4 sides.'
    x = y = 0.0
    dx, dy = 1.0, 0.0
    pts = [(0.0, 0.0)]
    for i, (length, turn) in enumerate(sides):
        if length <= 0:
            return None, f'Side {i + 1} must be longer than 0.'
        x += dx * length
        y += dy * length
        if i < len(sides) - 1:
            pts.append((x, y))
            if turn == 'R':
                dx, dy = -dy, dx
            else:
                dx, dy = dy, -dx
    if abs(x) > tol or abs(y) > tol:
        return None, f'The sides do not close: the last side ends {x:+.0f} cm, {y:+.0f} cm from the start.'
    if abs(dy) < 0.5:
        return None, 'The last side must be vertical so it meets the first side at a corner.'
    n = len(pts)
    for i in range(n):
        for j in range(i + 1, n):
            if j == i + 1 or (i == 0 and j == n - 1):
                continue
            if _segments_intersect(pts[i], pts[(i + 1) % n], pts[j], pts[(j + 1) % n]):
                return None, 'The walls cross each other.'
    mx = min(p[0] for p in pts)
    my = min(p[1] for p in pts)
    return [(round(p[0] - mx, 6), round(p[1] - my, 6)) for p in pts], None


def opening_segment(edges, edge_idx, offset, width):
    """Clamp an opening to its wall. Returns (A, B, t, n, width)."""
    p, q, t, L, n = edges[min(edge_idx, len(edges) - 1)]
    wd = min(width, L)
    off = max(0.0, min(offset, L - wd))
    A = (p[0] + t[0] * off, p[1] + t[1] * off)
    B = (A[0] + t[0] * wd, A[1] + t[1] * wd)
    return A, B, t, n, wd


def strip_rect(A, B, n, depth):
    xs = [A[0], B[0], A[0] + n[0] * depth, B[0] + n[0] * depth]
    ys = [A[1], B[1], A[1] + n[1] * depth, B[1] + n[1] * depth]
    return (min(xs), min(ys), max(xs), max(ys))


def opening_keepout(edges, op):
    """Floor area next to an opening that furniture must not block (or None)."""
    if op['kind'] == 'window':
        return None
    A, B, t, n, wd = opening_segment(edges, op['edge'], op['offset'], op['width'])
    if op['kind'] == 'outlet':
        depth = OUTLET_DEPTH
    else:
        depth = wd if (op['kind'] == 'door' and op.get('into', True)) else 50.0
    return strip_rect(A, B, n, depth)


def find_link(A, B, n, others, max_gap=35.0):
    """Find a wall of another room facing the opening segment A-B.

    others: list of (room_id, edges). Returns (room_id, edge_idx, offset, gap)
    for the closest facing wall, or None.
    """
    best = None
    for rid, edges in others:
        for i, (p, q, t, L, n2) in enumerate(edges):
            if abs(n2[0] + n[0]) > 1e-6 or abs(n2[1] + n[1]) > 1e-6:
                continue
            gap = -((A[0] - p[0]) * n2[0] + (A[1] - p[1]) * n2[1])
            if not (0.0 < gap <= max_gap):
                continue
            sa = (A[0] - p[0]) * t[0] + (A[1] - p[1]) * t[1]
            sb = (B[0] - p[0]) * t[0] + (B[1] - p[1]) * t[1]
            lo, hi = min(sa, sb), max(sa, sb)
            if lo < -1 or hi > L + 1:
                continue
            if best is None or gap < best[3]:
                best = (rid, i, max(0.0, lo), gap)
    return best


# --------------------------------------------------------------------------
# Auto-arrangement
# --------------------------------------------------------------------------
@dataclass
class Spec:
    id: int
    name: str
    cat: str
    w: float
    d: float
    fixed: tuple | None = None   # (cx, cy, rot) for locked items
    front: float | None = None   # clearance overrides in cm (None = category default)
    side: float | None = None
    around: float | None = None


@dataclass
class Result:
    placements: dict = field(default_factory=dict)   # id -> (cx, cy, rot)
    unplaced: list = field(default_factory=list)     # ids
    warnings: list = field(default_factory=list)
    info: list = field(default_factory=list)
    quality: str = 'comfortable'                     # comfortable | tight | best effort
    seed: int = 0


class Entry:
    __slots__ = ('id', 'name', 'cat', 'cx', 'cy', 'rot', 'w', 'd', 'body', 'hard', 'groups',
                 'allow', 'parent', 'fixed', 'mode')

    def __init__(self, **kw):
        self.parent = None
        self.fixed = False
        self.mode = 'comfort'
        self.name = ''
        for k, v in kw.items():
            setattr(self, k, v)


def front_zone(b, f, z):
    x0, y0, x1, y1 = b
    if f[1] > 0.5:
        return (x0, y1, x1, y1 + z)
    if f[1] < -0.5:
        return (x0, y0 - z, x1, y0)
    if f[0] > 0.5:
        return (x1, y0, x1 + z, y1)
    return (x0 - z, y0, x0, y1)


def side_zones(b, f, s, span=1.0):
    x0, y0, x1, y1 = b
    if abs(f[1]) > 0.5:
        L = (y1 - y0) * span
        ya, yb = (y1 - L, y1) if f[1] > 0 else (y0, y0 + L)
        return [(x0 - s, ya, x0, yb), (x1, ya, x1 + s, yb)]
    L = (x1 - x0) * span
    xa, xb = (x1 - L, x1) if f[0] > 0 else (x0, x0 + L)
    return [(xa, y0 - s, xb, y0), (xa, y1, xb, y1 + s)]


def expand(b, a):
    return (b[0] - a, b[1] - a, b[2] + a, b[3] + a)


class Arranger:
    def __init__(self, poly, openings, specs, room_type='Bedroom', seed=0, time_limit=3.0, any_angle=False):
        self.poly = [(float(x), float(y)) for x, y in poly]
        self.edges = edge_info(self.poly)
        xs = [p[0] for p in self.poly]
        ys = [p[1] for p in self.poly]
        self.bbox = (min(xs), min(ys), max(xs), max(ys))
        self.diag = math.hypot(self.bbox[2] - self.bbox[0], self.bbox[3] - self.bbox[1])
        self.centroid = polygon_centroid(self.poly)
        self.area = polygon_area(self.poly)
        self.room_type = room_type
        self.rt = ROOM_TYPES.get(room_type, {})
        self.seed = seed
        self.rng = random.Random(seed)
        self.noise = 0.0 if seed == 0 else 3.0
        self.time_limit = time_limit
        self.any_angle = any_angle
        self.specs = list(specs)

        # Per-room rules (room type modifiers)
        self.rules = {k: dict(v) for k, v in RULES.items()}
        for cat, p in self.rt.get('prio', {}).items():
            self.rules[cat]['prio'] = p
        for cat, m in self.rt.get('front_mult', {}).items():
            self.rules[cat]['front'] = self.rules[cat].get('front', 0) * m
        if 'front_mult_all' in self.rt:
            for r in self.rules.values():
                r['front'] = r.get('front', 0) * self.rt['front_mult_all']

        # Openings
        self.keepouts, self.door_pts, self.windows = [], [], []
        for op in openings:
            if op['edge'] >= len(self.edges):
                continue
            A, B, t, n, wd = opening_segment(self.edges, op['edge'], op['offset'], op['width'])
            mid = ((A[0] + B[0]) / 2, (A[1] + B[1]) / 2)
            if op['kind'] == 'window':
                self.windows.append((strip_rect(A, B, n, 35.0), mid))
            elif op['kind'] == 'outlet':
                self.keepouts.append(opening_keepout(self.edges, op))
            else:
                self.keepouts.append(opening_keepout(self.edges, op))
                self.door_pts.append((mid[0] + n[0] * 35, mid[1] + n[1] * 35))

        self.parent = {}
        self.state = []
        self._outside = None
        self._grid = None

    # ---------------------------------------------------------------- helpers
    def rule(self, cat):
        return self.rules.get(cat, self.rules['other'])

    def find(self, eid):
        for e in self.state:
            if e.id == eid:
                return e
        return None

    def make_entry(self, s, cx, cy, rot, mode, check_room=True):
        body = aabb(cx, cy, s.w, s.d, rot)
        if check_room and not rect_in_poly(body, self.poly):
            return None
        rule = self.rule(s.cat)
        hard, groups = [], []
        if mode != 'none' and s.cat != 'rug':
            k = 1.0 if mode == 'comfort' else 0.55
            f = front_vec(rot)
            axis = is_axis(rot)
            hw, hd = s.w / 2, s.d / 2
            z = (s.front if s.front is not None else rule.get('front', 0)) * k
            if z > 0.5:
                hard.append(front_zone(body, f, z) if axis else oriented_aabb(cx, cy, rot, (-hw, hd, hw, hd + z)))
            a = (s.around if s.around is not None else rule.get('around', 0)) * k
            if a > 0.5:
                hard.append(expand(body, a))
            sd = (s.side if s.side is not None else rule.get('side', 0)) * k
            if sd > 0.5:
                span = rule.get('side_span', 1.0) * s.d
                sides = (side_zones(body, f, sd, rule.get('side_span', 1.0)) if axis else
                         [oriented_aabb(cx, cy, rot, (-hw - sd, hd - span, -hw, hd)),
                          oriented_aabb(cx, cy, rot, (hw, hd - span, hw + sd, hd))])
                if rule.get('side_any'):
                    groups.append(sides)
                else:
                    hard.extend(sides)
            if check_room:
                for zr in hard:
                    if not rect_in_poly(zr, self.poly):
                        return None
                ng = []
                for g in groups:
                    g2 = [zr for zr in g if rect_in_poly(zr, self.poly)]
                    if not g2:
                        return None
                    ng.append(g2)
                groups = ng
        return Entry(id=s.id, name=s.name, cat=s.cat, cx=cx, cy=cy, rot=rot, w=s.w, d=s.d,
                     body=body, hard=hard, groups=groups, allow=rule.get('allow', set()),
                     mode=mode)

    def zone_free(self, z, owner, extra=None):
        for p in self.state:
            if p is owner or p.cat in ('rug', 'door'):
                continue
            if rect_overlap(z, p.body):
                return False
        if extra is not None and rect_overlap(z, extra):
            return False
        return True

    def group_ok(self, o, extra=None):
        for g in o.groups:
            if not any(self.zone_free(z, o, extra) for z in g):
                return False
        return True

    def check(self, e):
        if e.cat == 'rug':
            return True
        b = e.body
        for o in self.state:
            if o.cat == 'rug':
                continue
            if rect_overlap(b, o.body):
                return False
        for z in e.hard:
            for o in self.state:
                if o.cat in ('rug', 'door') or o.cat in e.allow:
                    continue
                if rect_overlap(z, o.body):
                    return False
        if e.groups and not self.group_ok(e):
            return False
        for o in self.state:
            if o.cat in ('door', 'rug') or e.cat in o.allow:
                continue
            for z in o.hard:
                if rect_overlap(z, b):
                    return False
        for o in self.state:
            if o.groups and not self.group_ok(o, b):
                return False
        return True

    # ------------------------------------------------------------ candidates
    def wall_poses(self, s):
        out = []
        w, d = s.w, s.d
        for (p, q, t, L, n) in self.edges:
            if L < w - EPS:
                continue
            rot = rot_for_front(n)
            offs = set()
            sv = w / 2
            while sv <= L - w / 2 + 1e-6:
                offs.add(round(sv, 1))
                sv += STEP
            offs.add(round(w / 2, 3))
            offs.add(round(L - w / 2, 3))
            for o in self.state:
                if o.cat in ('rug',):
                    continue
                corners = [(o.body[0], o.body[1]), (o.body[2], o.body[3])]
                proj = [(cx - p[0]) * t[0] + (cy - p[1]) * t[1] for cx, cy in corners]
                lo, hi = min(proj), max(proj)
                offs.add(round(hi + w / 2, 3))
                offs.add(round(lo - w / 2, 3))
            for sv in offs:
                if w / 2 - 1e-6 <= sv <= L - w / 2 + 1e-6:
                    cx = p[0] + t[0] * sv + n[0] * d / 2
                    cy = p[1] + t[1] * sv + n[1] * d / 2
                    out.append((cx, cy, rot, 0.0))
        return out

    def free_poses(self, s, rots=(0, 90), step=20.0):
        out = []
        x0, y0, x1, y1 = self.bbox
        for rot in rots:
            b = aabb(0, 0, s.w, s.d, rot)
            hx, hy = b[2], b[3]
            x = x0 + hx
            while x <= x1 - hx + 1e-6:
                y = y0 + hy
                while y <= y1 - hy + 1e-6:
                    out.append((x, y, rot, 0.0))
                    y += step
                x += step
        return out

    def corner_poses(self, s):
        """Diagonal poses with the item's back across each convex room corner, front along the bisector."""
        out = []
        n = len(self.edges)
        for i in range(n):
            q, n1 = self.edges[i][1], self.edges[i][4]
            n2 = self.edges[(i + 1) % n][4]
            bis = (n1[0] + n2[0], n1[1] + n2[1])
            ln = math.hypot(*bis)
            if ln < 1e-6:
                continue
            u = (bis[0] / ln, bis[1] / ln)
            if point_in_poly(q[0] - u[0] * 2, q[1] - u[1] * 2, self.poly):
                continue                                  # reflex corner: the room continues behind it
            k = (s.w + s.d) / 2
            out.append((q[0] + u[0] * k, q[1] + u[1] * k, rot_for_front(u), 0.0))
        return out

    def attached_poses(self, s, P):
        out = []
        f = front_vec(P.rot)
        l = lat_vec(P.rot)
        fe = (P.cx + f[0] * P.d / 2, P.cy + f[1] * P.d / 2)   # parent front-edge centre
        c = s.cat
        if c == 'nightstand' and P.cat == 'bed':
            for sg in (-1, 1):
                off = P.w / 2 + s.w / 2 + 2
                cx = P.cx + l[0] * sg * off + f[0] * (-P.d / 2 + s.d / 2)
                cy = P.cy + l[1] * sg * off + f[1] * (-P.d / 2 + s.d / 2)
                out.append((cx, cy, P.rot, 5.0))
        elif c == 'chair' and P.cat == 'desk':
            back = rot_for_front((-f[0], -f[1]))
            out.append((fe[0] + f[0] * s.d / 2, fe[1] + f[1] * s.d / 2, back, 5.0))
        elif c == 'chair' and P.cat == 'dining_table':
            out += self._dining_slots(s, P)
        elif c == 'side_table' and P.cat in ('sofa', 'armchair'):
            for sg in (1, -1):
                off = P.w / 2 + s.w / 2 + 2
                cx = P.cx + l[0] * sg * off + f[0] * (-P.d / 2 + s.d / 2)
                cy = P.cy + l[1] * sg * off + f[1] * (-P.d / 2 + s.d / 2)
                out.append((cx, cy, P.rot, 5.0))
        elif c == 'coffee_table' and P.cat == 'sofa':
            for gap in (40, 32, 50):
                out.append((fe[0] + f[0] * (gap + s.d / 2), fe[1] + f[1] * (gap + s.d / 2), P.rot, 5.0))
        elif c == 'rug':
            if P.cat in ('coffee_table', 'dining_table'):
                out.append((P.cx, P.cy, P.rot, 5.0))
            elif P.cat == 'bed':
                for under in (60, 40, 80):
                    k = s.d / 2 - under
                    out.append((fe[0] + f[0] * k, fe[1] + f[1] * k, P.rot, 5.0))
            elif P.cat == 'sofa':
                for under in (30, 15):
                    k = s.d / 2 - under
                    out.append((fe[0] + f[0] * k, fe[1] + f[1] * k, P.rot, 5.0))
        return out

    def _dining_slots(self, s, P):
        x0, y0, x1, y1 = P.body
        bw, bh = x1 - x0, y1 - y0
        sides = [  # (midpoint, tangent, outward normal, length)
            (((x0 + x1) / 2, y0), (1, 0), (0, -1), bw),
            (((x0 + x1) / 2, y1), (1, 0), (0, 1), bw),
            ((x0, (y0 + y1) / 2), (0, 1), (-1, 0), bh),
            ((x1, (y0 + y1) / 2), (0, 1), (1, 0), bh),
        ]
        sides.sort(key=lambda sd: -sd[3])
        lists = []
        for idx, (m, t, nrm, L) in enumerate(sides):
            k = max(1, int(L // (s.w + 12))) if idx < 2 else 1
            sp = L / k
            sl = []
            for i in range(k):
                pos = (i + 0.5) * sp - L / 2
                cx = m[0] + t[0] * pos + nrm[0] * (s.d / 2 + 2)
                cy = m[1] + t[1] * pos + nrm[1] * (s.d / 2 + 2)
                sl.append((cx, cy, rot_for_front((-nrm[0], -nrm[1]))))
            lists.append(sl)
        out = []
        for i in range(max(len(x) for x in lists)):
            for sl in lists:
                if i < len(sl):
                    out.append((sl[i][0], sl[i][1], sl[i][2], 5.0 - 0.01 * len(out)))
        return out

    def candidates(self, s, mode):
        rule = self.rule(s.cat)
        pid = self.parent.get(s.id)
        P = self.find(pid) if pid is not None else None
        res = []
        if P is not None:
            res = self._evaluate(s, self.attached_poses(s, P), mode, pid)
            if res:
                return res
            self._near = P   # fallback: stay close to the intended partner
        place = rule.get('place', 'wall')
        if s.cat == 'rug':
            poses = self.free_poses(s, (0, 90), 25.0)
        elif place == 'wall':
            poses = self.wall_poses(s)
            if mode == 'none':
                poses += self.free_poses(s, (0, 90, 180, 270), 25.0)
        else:
            poses = self.free_poses(s, (0, 90), 20.0)
            if mode == 'none':
                poses += self.wall_poses(s)
        if self.any_angle and s.cat in DIAGONAL:
            poses += self.corner_poses(s)
            if place == 'free' or s.cat == 'rug':
                poses += self.free_poses(s, (45, 135), 25.0)
        out = self._evaluate(s, poses, mode, None, getattr(self, '_near', None))
        self._near = None
        return out

    def _evaluate(self, s, poses, mode, pid, near=None):
        out = []
        seen = set()
        for (cx, cy, rot, bonus) in poses:
            key = (round(cx, 1), round(cy, 1), rot)
            if key in seen:
                continue
            seen.add(key)
            e = self.make_entry(s, cx, cy, rot, mode)
            if e is None or not self.check(e):
                continue
            e.parent = pid
            sc = bonus + self.score(e)
            if near is not None:
                sc -= math.hypot(e.cx - near.cx, e.cy - near.cy) / 60
            if self.noise:
                sc += self.rng.uniform(0, self.noise)
            out.append((sc, e))
        out.sort(key=lambda t: -t[0])
        return out

    # --------------------------------------------------------------- scoring
    def touch_count(self, b):
        cnt = 0
        for (p, q, t, L, n) in self.edges:
            if abs(t[1]) < 0.5:  # horizontal wall
                y = p[1]
                lo, hi = min(p[0], q[0]), max(p[0], q[0])
                side = b[1] if n[1] > 0 else b[3]
                if abs(side - y) < 1.5 and b[2] > lo + 1 and b[0] < hi - 1:
                    cnt += 1
            else:
                x = p[0]
                lo, hi = min(p[1], q[1]), max(p[1], q[1])
                side = b[0] if n[0] > 0 else b[2]
                if abs(side - x) < 1.5 and b[3] > lo + 1 and b[1] < hi - 1:
                    cnt += 1
        return cnt

    def window_overlap(self, b):
        return any(rect_overlap(b, w[0]) for w in self.windows)

    def window_dist(self, e):
        if not self.windows:
            return None
        return min(math.hypot(e.cx - m[0], e.cy - m[1]) for _, m in self.windows)

    def ray_len(self, o, f):
        best = 1e9
        for (p, q, t, L, n) in self.edges:
            if abs(t[1]) < 0.5 and abs(f[1]) > 0.5:
                lo, hi = min(p[0], q[0]), max(p[0], q[0])
                if lo <= o[0] <= hi:
                    tt = (p[1] - o[1]) / f[1]
                    if tt > 1e-6:
                        best = min(best, tt)
            elif abs(t[0]) < 0.5 and abs(f[0]) > 0.5:
                lo, hi = min(p[1], q[1]), max(p[1], q[1])
                if lo <= o[1] <= hi:
                    tt = (p[0] - o[0]) / f[0]
                    if tt > 1e-6:
                        best = min(best, tt)
        return 0.0 if best == 1e9 else best

    @staticmethod
    def ray_hit(o, f, b):
        if abs(f[1]) > 0.5:
            if not (b[0] < o[0] < b[2]):
                return None
            dist = (b[1] - o[1]) if f[1] > 0 else (o[1] - b[3])
        else:
            if not (b[1] < o[1] < b[3]):
                return None
            dist = (b[0] - o[0]) if f[0] > 0 else (o[0] - b[2])
        return dist if dist > -1 else None

    def door_far(self, e):
        if not self.door_pts:
            return 0.5
        dmin = min(math.hypot(e.cx - x, e.cy - y) for x, y in self.door_pts)
        return min(1.0, dmin / max(1.0, self.diag))

    def score(self, e):
        rule = self.rule(e.cat)
        cat = e.cat
        b = e.body
        f = front_vec(e.rot)
        fc = (e.cx + f[0] * e.d / 2, e.cy + f[1] * e.d / 2)
        s = 0.0
        if not is_axis(e.rot):
            # diagonal only pays off tucked into a corner (both walls touched); elsewhere a small penalty
            s += (1.0 + self.rt.get('corner_bonus', {}).get(cat, 0.0)) if self.touch_count(b) >= 2 else -1.5
        tc = self.touch_count(b) if cat != 'rug' else 0
        if rule.get('corner') and tc >= 2:
            s += 2.5
        if rule.get('place') == 'wall' and tc >= 2 and cat != 'bed':
            s += 1.5 + self.rt.get('corner_bonus', {}).get(cat, 0.0)
        if rule.get('tall') and self.window_overlap(b):
            s -= 6.0
        cluster = self.rt.get('cluster')
        if cluster and cat in cluster:
            for o in self.state:
                if o.cat in cluster and self._touch(b, o.body):
                    s += 3.0
                    break
        if cat == 'bed':
            if e.groups:
                s += 1.2 * sum(1 for z in e.groups[0] if self.zone_free(z, e))
            # room for its nightstands on both sides of the head end
            n_ns = sum(1 for c, p in self.parent.items() if p == e.id and self._cat_of(c) == 'nightstand')
            if n_ns:
                fits = 0
                for sg in (-1, 1):
                    l = lat_vec(e.rot)
                    off = e.w / 2 + 25
                    px = e.cx + l[0] * sg * off + f[0] * (-e.d / 2 + 22)
                    py = e.cy + l[1] * sg * off + f[1] * (-e.d / 2 + 22)
                    if rect_in_poly((px - 20, py - 20, px + 20, py + 20), self.poly):
                        fits += 1
                s += 2.5 * min(n_ns, fits)
            if self.window_overlap(b):
                s -= 1.5
            s += 2.0 * self.door_far(e)
        elif cat == 'desk':
            wd = self.window_dist(e)
            if wd is not None:
                s += max(0.0, 4.0 - wd / 90.0) * self.rt.get('window_bonus', 1.0)
        elif cat == 'tv':
            s += min(self.ray_len(fc, f), 480) / 160
            if self.window_overlap(b):
                s -= 1.5
        elif cat == 'sofa':
            tv = next((o for o in self.state if o.cat == 'tv'), None)
            if tv is not None:
                dist = self.ray_hit(fc, f, tv.body)
                if dist is not None:
                    s += 6.0 + (1.5 if 180 <= dist <= 450 else 0.0)
            else:
                s += min(self.ray_len(fc, f), 450) / 150
        elif cat == 'armchair':
            for o in self.state:
                if o.cat in ('sofa', 'tv', 'coffee_table') and self.ray_hit(fc, f, o.body) is not None:
                    s += 2.0
                    break
            s += min(self.ray_len(fc, f), 300) / 300
        elif cat in ('dining_table', 'coffee_table', 'rug'):
            s -= math.hypot(e.cx - self.centroid[0], e.cy - self.centroid[1]) / 100
            if cat == 'dining_table':
                sl = self._sightline()
                if sl and rect_overlap(expand(b, 40), sl):
                    s -= 8.0
        elif cat in ('toilet', 'bath'):
            s += 1.0 * self.door_far(e)
        return s

    def _cat_of(self, sid):
        for s in self.specs:
            if s.id == sid:
                return s.cat
        return None

    def _sightline(self):
        """Rectangle between the sofa and the TV (kept free of tables)."""
        sofa = next((o for o in self.state if o.cat == 'sofa'), None)
        tv = next((o for o in self.state if o.cat == 'tv'), None)
        if not sofa or not tv:
            return None
        xs = sorted([sofa.body[0], sofa.body[2], tv.body[0], tv.body[2]])
        ys = sorted([sofa.body[1], sofa.body[3], tv.body[1], tv.body[3]])
        f = front_vec(sofa.rot)
        if abs(f[0]) > 0.5:   # facing along x: span between, overlap in y
            return (xs[1], max(sofa.body[1], tv.body[1]) - 20, xs[2], min(sofa.body[3], tv.body[3]) + 20)
        return (max(sofa.body[0], tv.body[0]) - 20, ys[1], min(sofa.body[2], tv.body[2]) + 20, ys[2])

    @staticmethod
    def _touch(a, b):
        if (abs(a[2] - b[0]) < 1.5 or abs(b[2] - a[0]) < 1.5) and min(a[3], b[3]) - max(a[1], b[1]) > 10:
            return True
        if (abs(a[3] - b[1]) < 1.5 or abs(b[3] - a[1]) < 1.5) and min(a[2], b[2]) - max(a[0], b[0]) > 10:
            return True
        return False

    # ----------------------------------------------------------- walkability
    def _setup_grid(self):
        cell = 10.0
        x0, y0, x1, y1 = self.bbox
        nx = max(1, int(math.ceil((x1 - x0) / cell)))
        ny = max(1, int(math.ceil((y1 - y0) / cell)))
        outside = bytearray(nx * ny)
        for j in range(ny):
            cy = y0 + (j + 0.5) * cell
            for i in range(nx):
                if not point_in_poly(x0 + (i + 0.5) * cell, cy, self.poly):
                    outside[j * nx + i] = 1
        self._grid = (cell, x0, y0, nx, ny)
        self._outside = outside

    def walk_ok(self, r):
        if not self.door_pts:
            return True
        if self._grid is None:
            self._setup_grid()
        cell, x0, y0, nx, ny = self._grid
        blocked = bytearray(self._outside)
        for e in self.state:
            if e.cat in ('rug', 'door'):
                continue
            bx0, by0, bx1, by1 = expand(e.body, r)
            i0 = max(0, int(math.ceil((bx0 - x0) / cell - 0.5)))
            i1 = min(nx - 1, int(math.floor((bx1 - x0) / cell - 0.5)))
            j0 = max(0, int(math.ceil((by0 - y0) / cell - 0.5)))
            j1 = min(ny - 1, int(math.floor((by1 - y0) / cell - 0.5)))
            for j in range(j0, j1 + 1):
                row = j * nx
                for i in range(i0, i1 + 1):
                    blocked[row + i] = 1

        def idx(pt):
            i = int((pt[0] - x0) / cell)
            j = int((pt[1] - y0) / cell)
            if 0 <= i < nx and 0 <= j < ny:
                return j * nx + i
            return None

        seen = bytearray(nx * ny)
        dq = deque()
        for pt in self.door_pts:
            k = idx(pt)
            if k is not None and not blocked[k]:
                seen[k] = 1
                dq.append(k)
        if not dq:
            return False
        while dq:
            k = dq.popleft()
            i, j = k % nx, k // nx
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ii, jj = i + di, j + dj
                if 0 <= ii < nx and 0 <= jj < ny:
                    kk = jj * nx + ii
                    if not seen[kk] and not blocked[kk]:
                        seen[kk] = 1
                        dq.append(kk)

        for e in self.state:
            if e.cat == 'door' or not self.rule(e.cat).get('access'):
                continue
            f = front_vec(e.rot)
            fe = (e.cx + f[0] * e.d / 2, e.cy + f[1] * e.d / 2)
            fdot = fe[0] * f[0] + fe[1] * f[1]
            extra = 0.0
            for c in self.state:
                if c.parent == e.id and c.cat in ('chair', 'coffee_table'):
                    corners = [(c.body[0], c.body[1]), (c.body[2], c.body[3]),
                               (c.body[0], c.body[3]), (c.body[2], c.body[1])]
                    far = max(x * f[0] + y * f[1] for x, y in corners) - fdot
                    extra = max(extra, far)
            pt = (fe[0] + f[0] * (extra + r + 6), fe[1] + f[1] * (extra + r + 6))
            if not point_in_poly(pt[0], pt[1], self.poly):
                continue
            k = idx(pt)
            if k is None:
                continue
            i, j = k % nx, k // nx
            ok = False
            for di, dj in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                ii, jj = i + di, j + dj
                if 0 <= ii < nx and 0 <= jj < ny and seen[jj * nx + ii]:
                    ok = True
                    break
            if not ok:
                return False
        return True

    # ----------------------------------------------------------------- order
    def base_state(self):
        st = []
        for r in self.keepouts:
            st.append(Entry(id=-1, cat='door', cx=(r[0] + r[2]) / 2, cy=(r[1] + r[3]) / 2, rot=0,
                            w=0, d=0, body=r, hard=[], groups=[], allow=set(), fixed=True))
        for s in self.specs:
            if s.fixed is None:
                continue
            cx, cy, rot = s.fixed
            rr = rot % 360
            if abs(rr / 90 - round(rr / 90)) < 0.01:
                rr = int(round(rr / 90)) * 90 % 360
            e = self.make_entry(s, cx, cy, rr, 'comfort', check_room=False)
            e.fixed = True
            st.append(e)
        return st

    def build_order(self, free):
        fixed = [s for s in self.specs if s.fixed is not None]
        allp = free + fixed
        parent = {}

        def of(cat):
            return [s for s in allp if s.cat == cat]

        def assign(children, parents, cap):
            cnt = {p.id: 0 for p in parents}
            rest = []
            for c in children:
                opts = [p for p in parents if cnt[p.id] < cap]
                if not opts:
                    rest.append(c)
                    continue
                p = min(opts, key=lambda p: cnt[p.id])
                parent[c.id] = p.id
                cnt[p.id] += 1
            return rest

        chairs = [s for s in free if s.cat == 'chair']
        if self.rt.get('chairs_to') == 'dining_table':
            chairs = assign(chairs, of('dining_table'), 10)
            assign(chairs, of('desk'), 1)
        else:
            chairs = assign(chairs, of('desk'), 1)
            assign(chairs, of('dining_table'), 10)
        assign([s for s in free if s.cat == 'nightstand'], of('bed'), 2)
        assign([s for s in free if s.cat == 'coffee_table'], of('sofa'), 1)
        side = assign([s for s in free if s.cat == 'side_table'], of('sofa'), 2)
        assign(side, of('armchair'), 1)
        rugs = [s for s in free if s.cat == 'rug']
        for pc in ('coffee_table', 'bed', 'sofa', 'dining_table'):
            rugs = assign(rugs, of(pc), 1)
        self.parent = parent

        kids = {}
        for cid, pid in parent.items():
            kids.setdefault(pid, []).append(cid)
        by_id = {s.id: s for s in free}

        def key(s):
            return (self.rule(s.cat).get('prio', 8), -s.w * s.d, s.id)

        order = []

        def add(s):
            order.append(s)
            for cid in sorted(kids.get(s.id, []), key=lambda c: key(by_id[c]) if c in by_id else (99,)):
                if cid in by_id:
                    add(by_id[cid])

        for s in sorted([s for s in free if s.id not in parent], key=key):
            add(s)
        fixed_ids = {s.id for s in fixed}
        for s in sorted([s for s in free if parent.get(s.id) in fixed_ids], key=key):
            add(s)
        return order

    # ------------------------------------------------------------------ main
    def run(self):
        res = Result(seed=self.seed)
        free = [s for s in self.specs if s.fixed is None]
        if not free:
            res.info.append('Nothing to arrange (all items are locked).')
            return res

        foot = sum(s.w * s.d for s in self.specs if s.cat != 'rug')
        if foot > self.area:
            res.warnings.append(
                f'The furniture covers {foot / 1e4:.1f} m², but the room is only {self.area / 1e4:.1f} m². '
                'Everything cannot fit.')
        elif foot > 0.6 * self.area:
            res.warnings.append(
                f'The furniture covers {100 * foot / self.area:.0f}% of the floor, which leaves very little space.')

        # Items that cannot fit anywhere, even in an empty room
        self.state = self.base_state()
        self.parent = {}
        impossible = []
        for s in free:
            if not self.candidates(s, 'none'):
                impossible.append(s)
        for s in impossible:
            res.unplaced.append(s.id)
            res.warnings.append(f'"{s.name}" ({s.w:.0f}×{s.d:.0f} cm) does not fit in this room at all.')
        free = [s for s in free if s not in impossible]
        order = self.build_order(free)

        per_mode = self.time_limit * 0.45
        for mode, r, label in (('comfort', 27, 'comfortable'), ('tight', 18, 'tight')):
            r += self.rt.get('walk_extra', 0)
            self.state = self.base_state()
            self._deadline = time.time() + per_mode
            self._timeout = False
            if self._dfs(order, 0, mode, r):
                self._collect(res)
                res.quality = label
                if mode == 'tight':
                    res.warnings.append('Space is tight: clearances in front of furniture were reduced to about half.')
                res.info.append(f'Arranged {len(order)} item(s) with {label} clearances.')
                return res

        # Best-effort greedy fallback
        self.state = self.base_state()
        reduced = []
        for s in order:
            placed = False
            for mode in ('comfort', 'tight', 'none'):
                c = self.candidates(s, mode)
                if c:
                    self.state.append(c[0][1])
                    if mode != 'comfort':
                        reduced.append((s, mode))
                    placed = True
                    break
            if not placed:
                res.unplaced.append(s.id)
                res.warnings.append(f'"{s.name}" could not be placed: there is not enough free space left.')
        self._collect(res)
        res.quality = 'best effort'
        for s, mode in reduced:
            res.warnings.append(f'"{s.name}": {"reduced" if mode == "tight" else "no"} clearance in front.')
        if not self.walk_ok(15):
            res.warnings.append('Some furniture may be hard to reach from the door.')
        n_ok = len(res.placements)
        res.info.append(f'Best effort: placed {n_ok} of {n_ok + len(res.unplaced)} item(s).')
        return res

    def _dfs(self, order, i, mode, r):
        if i == len(order):
            return self.walk_ok(r)
        if time.time() > self._deadline:
            self._timeout = True
            return False
        cands = self._diverse(self.candidates(order[i], mode), 4)
        for _, e in cands:
            self.state.append(e)
            if self._dfs(order, i + 1, mode, r):
                return True
            self.state.pop()
            if self._timeout:
                return False
        return False

    @staticmethod
    def _diverse(cands, k):
        out = []
        for sc, e in cands:
            if all(not (o.rot == e.rot and abs(o.cx - e.cx) < 45 and abs(o.cy - e.cy) < 45) for _, o in out):
                out.append((sc, e))
                if len(out) >= k:
                    break
        return out

    def _collect(self, res):
        for e in self.state:
            if e.cat != 'door' and not e.fixed:
                res.placements[e.id] = (e.cx, e.cy, e.rot)


def same_layout(a, b, tol=25.0):
    """True if two placement dicts are (nearly) the same arrangement."""
    if set(a) != set(b):
        return False
    for k in a:
        if a[k][2] != b[k][2] or abs(a[k][0] - b[k][0]) > tol or abs(a[k][1] - b[k][1]) > tol:
            return False
    return True
