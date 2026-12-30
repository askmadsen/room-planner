"""The 3D view in the window, and the simple drawing it falls back to.

Normally ``gl_view.py`` draws the picture with the graphics card. If that is not possible, the simple drawing here is
used: rooms extruded into walls and furniture shown as shaded boxes. It is a list of flat polygons ("faces") in centimetres
(x right, y down as in the plan, z up), shown with a parallel projection that you can orbit.
Faces are sorted back to front (painter's algorithm), which is exact enough for walls and boxes
that don't intersect.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from PySide6.QtCore import QElapsedTimer, QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from furniture3d import FLOORS, furniture, place, room_parts
from gl_view import Camera, Scene3D, pick, renderer

WALL_HEIGHT = 250.0
CUTAWAY_HEIGHT = 100.0
DOOR_HEIGHT = 210.0
SILL, LINTEL = 90.0, 210.0

HEIGHTS = {  # typical heights in cm, per furniture label
    'bed': 55, 'nightstand': 55, 'wardrobe': 200, 'dresser': 85, 'desk': 75, 'chair': 90, 'bookshelf': 190,
    'sofa': 85, 'armchair': 85, 'tv': 55, 'coffee_table': 45, 'dining_table': 75, 'storage': 90,
    'counter': 90, 'appliance': 85, 'toilet': 75, 'sink': 85, 'bath': 55, 'rug': 1, 'plant': 110,
    'lamp': 160, 'side_table': 55, 'mirror': 170, 'basket': 55, 'other': 80,
}

FLOOR_COLOURS = {'oak': '#d6b98f', 'walnut': '#7a5538', 'chevron': '#c9a477', 'tiles': '#e3e6ea',
                 'slate': '#4b5058', 'carpet': '#b9ad9c', 'concrete': '#bfbdb8'}


@dataclass
class Face:
    """One flat polygon in 3D.

    Attributes:
        pts: Corner points (x, y, z) in centimetres.
        color: Base colour; the face is shaded by its direction.
        normal: Outward unit normal, for shading and back-face culling (``None``: always drawn).
        alpha: Opacity 0–255.
        layer: Drawn in ascending layer order before depth (floors use 0, so they never cover furniture).
    """

    pts: list[tuple[float, float, float]]
    color: QColor
    normal: tuple[float, float, float] | None = None
    alpha: int = 255
    layer: int = 1


@dataclass
class Model3D:
    """Everything the preview draws."""

    faces: list[Face] = field(default_factory=list)

    def bounds(self) -> tuple[float, float, float, float]:
        """(x0, y0, x1, y1) of all faces in plan coordinates."""
        xs = [p[0] for f in self.faces for p in f.pts] or [0.0, 1.0]
        ys = [p[1] for f in self.faces for p in f.pts] or [0.0, 1.0]
        return min(xs), min(ys), max(xs), max(ys)


def box(cx: float, cy: float, w: float, d: float, rot: float, z0: float, z1: float, color: QColor,
        alpha: int = 255) -> list[Face]:
    """The visible faces of a rotated box (top and four sides).

    Args:
        cx, cy: Centre in the plan.
        w, d: Width and depth.
        rot: Rotation in degrees (clockwise, like the plan).
        z0, z1: Bottom and top height.
        color: Base colour.
        alpha: Opacity.

    Returns:
        Five faces.
    """
    th = math.radians(rot)
    c, s = math.cos(th), math.sin(th)
    loc = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
    pts = [(cx + x * c - y * s, cy + x * s + y * c) for x, y in loc]
    faces = [Face([(x, y, z1) for x, y in pts], color, (0.0, 0.0, 1.0), alpha)]
    for i in range(4):
        (ax, ay), (bx, by) = pts[i], pts[(i + 1) % 4]
        nx, ny = by - ay, -(bx - ax)
        ln = math.hypot(nx, ny) or 1.0
        mx, my = (ax + bx) / 2 - cx, (ay + by) / 2 - cy
        if nx * mx + ny * my < 0:
            nx, ny = -nx, -ny
        faces.append(Face([(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)], color,
                          (nx / ln, ny / ln, 0.0), alpha))
    return faces


def wall_piece(a: tuple[float, float], b: tuple[float, float], n: tuple[float, float], thickness: float,
               z0: float, z1: float, color: QColor) -> list[Face]:
    """A wall slab along segment a→b, extending ``thickness`` away from the room (opposite ``n``)."""
    length = math.hypot(b[0] - a[0], b[1] - a[1])
    if length < 0.5 or z1 - z0 < 0.5:
        return []
    cx = (a[0] + b[0]) / 2 - n[0] * thickness / 2
    cy = (a[1] + b[1]) / 2 - n[1] * thickness / 2
    rot = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    return box(cx, cy, length, thickness, rot, z0, z1, color)


def build_model(rooms: list[dict], openings: list[dict], furniture: list[dict], cutaway: bool) -> Model3D:
    """Turns plan data into 3D faces.

    Args:
        rooms: ``{'poly': [(x, y)…], 'edges': edge_info(poly), 'material': str, 'type': str}``.
        openings: ``{'room': index into rooms, 'edge': int, 'a': (x, y), 'b': (x, y), 'kind': str}``.
        furniture: ``{'cx', 'cy', 'w', 'd', 'rot', 'cat', 'color'}``.
        cutaway: Draw walls at 1 m so the rooms can be looked into.

    Returns:
        The model.
    """
    from styles import floor_material

    m = Model3D()
    top = CUTAWAY_HEIGHT if cutaway else WALL_HEIGHT
    wall_col = QColor('#eeeae3')
    for ri, r in enumerate(rooms):
        floor_col = QColor(FLOOR_COLOURS[floor_material(r.get('material', 'auto'), r.get('type', ''))])
        m.faces.append(Face([(x, y, 0.0) for x, y in r['poly']], floor_col, (0.0, 0.0, 1.0), layer=0))
        for ei, (p, q, t, length, n) in enumerate(r['edges']):
            cuts = sorted(((o['a'], o['b'], o['kind']) for o in openings
                           if o['room'] == ri and o['edge'] == ei and o['kind'] != 'outlet'),
                          key=lambda c: (c[0][0] - p[0]) * t[0] + (c[0][1] - p[1]) * t[1])
            pos = p
            for a, b, kind in cuts:
                sa = (a[0] - p[0]) * t[0] + (a[1] - p[1]) * t[1]
                sb = (b[0] - p[0]) * t[0] + (b[1] - p[1]) * t[1]
                a, b = (a, b) if sa <= sb else (b, a)
                m.faces += wall_piece(pos, a, n, 10, 0, top, wall_col)
                if kind == 'window':
                    m.faces += wall_piece(a, b, n, 10, 0, min(SILL, top), wall_col)
                    if top > SILL:
                        m.faces += wall_piece(a, b, n, 6, SILL, min(LINTEL, top), QColor(150, 200, 230))
                        m.faces[-5:] = [Face(f.pts, f.color, f.normal, 110) for f in m.faces[-5:]]
                if top > (DOOR_HEIGHT if kind != 'window' else LINTEL):
                    m.faces += wall_piece(a, b, n, 10, DOOR_HEIGHT if kind != 'window' else LINTEL, top, wall_col)
                pos = b
            m.faces += wall_piece(pos, q, n, 10, 0, top, wall_col)
    for f in furniture:
        h = HEIGHTS.get(f['cat'], 80)
        m.faces += box(f['cx'], f['cy'], f['w'], f['d'], f['rot'], 0.5 if f['cat'] == 'rug' else 0.0, h,
                       QColor(f['color']))
    return m


def build_scene(rooms: list[dict], openings: list[dict], pieces: list[dict], walls: str = 'open') -> Scene3D:
    """Turns plan data into the detailed 3D scene.

    Args:
        rooms: ``{'poly', 'edges', 'material', 'type'}`` as in :func:`build_model`.
        openings: As in :func:`build_model`, plus ``hinge`` (point) and ``swing`` for doors.
        pieces: ``{'uid', 'cx', 'cy', 'w', 'd', 'rot', 'cat', 'name', 'color'}``.
        walls: ``'low'`` (1 m), ``'open'`` or ``'full'`` (2.5 m).

    Returns:
        The scene for ``gl_view``.
    """
    from styles import floor_material

    top = CUTAWAY_HEIGHT if walls == 'low' else WALL_HEIGHT
    scene = Scene3D(parts=room_parts(rooms, openings, top))
    for r in rooms:
        scene.floors.append((r['poly'], FLOORS[floor_material(r.get('material', 'auto'), r.get('type', ''))]))
        for a, b, t, length, n in r['edges']:
            scene.blobs.append(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0.15, length, 8.0,
                                math.degrees(math.atan2(t[1], t[0])), 0.24))
    tall = top
    for f in pieces:
        shapes = place(furniture(f['cat'], f['name'], f['w'], f['d'], f['color'], f['uid']), f['cx'], f['cy'], f['rot'], f['uid'])
        scene.parts += shapes
        h = max(q.z + q.h / 2 for q in shapes)
        tall = max(tall, h)
        scene.picks.append((f['uid'], f['cx'], f['cy'], f['w'], f['d'], f['rot'], h))
        scene.blobs.append((f['cx'], f['cy'], 0.25, f['w'], f['d'], f['rot'], 0.14 if f['cat'] == 'rug' else 0.40))
    xs = [x for r in rooms for x, _ in r['poly']] or [0.0, 400.0]
    ys = [y for r in rooms for _, y in r['poly']] or [0.0, 300.0]
    scene.bounds, scene.top = (min(xs), min(ys), max(xs), max(ys)), top if pieces or rooms else tall
    return scene


class SimpleDrawing:
    """Draws a :class:`Model3D` without a graphics card."""

    def __init__(self):
        self.model = Model3D()
        self.yaw, self.pitch, self.zoom = 30.0, 38.0, 1.0

    def project(self, x: float, y: float, z: float, cx: float, cy: float) -> tuple[float, float, float]:
        """Plan point → (screen x, screen y, depth) before scaling; larger depth is nearer."""
        th, ph = math.radians(self.yaw), math.radians(self.pitch)
        x, y = x - cx, y - cy
        xr = x * math.cos(th) - y * math.sin(th)
        yr = x * math.sin(th) + y * math.cos(th)
        return xr, yr * math.sin(ph) - z * math.cos(ph), yr * math.cos(ph) + z * math.sin(ph)

    def render_to(self, p: QPainter, w: int, h: int) -> None:
        """Draws the model into a ``w × h`` area."""
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(0, 0, w, h, QColor('#1b1d22'))
        x0, y0, x1, y1 = self.model.bounds()
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        span = max(x1 - x0, y1 - y0, 100.0)
        scale = min(w, h) / (span * 1.25) * self.zoom
        th, ph = math.radians(self.yaw), math.radians(self.pitch)
        light = (-0.4, -0.6, 0.7)
        ln = math.sqrt(sum(c * c for c in light))
        light = tuple(c / ln for c in light)
        drawn = []
        for f in self.model.faces:
            if f.normal is not None:
                nx, ny, nz = f.normal
                nyr = nx * math.sin(th) + ny * math.cos(th)
                if nyr * math.cos(ph) + nz * math.sin(ph) < -1e-6:
                    continue                                      # facing away from the viewer
            proj = [self.project(*pt, cx, cy) for pt in f.pts]
            depth = sum(q[2] for q in proj) / len(proj)
            drawn.append((depth, f, proj))
        drawn.sort(key=lambda t: (t[1].layer, t[0]))
        for _, f, proj in drawn:
            col = QColor(f.color)
            if f.normal is not None:
                k = 0.62 + 0.38 * max(0.0, sum(a * b for a, b in zip(f.normal, light)))
                col = QColor(int(col.red() * k), int(col.green() * k), int(col.blue() * k))
            col.setAlpha(f.alpha)
            poly = QPolygonF([QPointF(w / 2 + q[0] * scale, h / 2 + q[1] * scale) for q in proj])
            p.setBrush(col)
            p.setPen(QPen(col.darker(125), 0.6))
            p.drawPolygon(poly)



class RoomView3D(QWidget):
    """The rooms in 3D. Drag to turn, scroll to zoom, right-drag to move, click furniture to choose it.

    While walking: drag to look around, W A S D or the arrow keys to walk.
    """

    picked = Signal(object)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(240, 200)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.camera = Camera()
        self.scene, self.simple = Scene3D(), SimpleDrawing()
        self.open_side, self.selected = True, None
        self._from, self._moved, self._keys = None, 0.0, set()
        self._timer, self._clock = QTimer(self), QElapsedTimer()
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._walk)

    @property
    def detailed(self) -> bool:
        """Whether the graphics card draws the picture."""
        return renderer() is not None

    def show_scene(self, scene: Scene3D, model: Model3D, open_side: bool) -> None:
        """Shows new content and keeps the camera where it is."""
        self.scene, self.simple.model, self.open_side = scene, model, open_side
        (x0, y0, x1, y1), (x, y) = scene.bounds, self.camera.at
        if self.camera.walking and not (x0 <= x <= x1 and y0 <= -y <= y1):      # another floor or home
            self.reset()
        if self.detailed:
            renderer().load(scene)
        self.update()

    def reset(self) -> None:
        """Back to the first point of view, from outside."""
        self.camera = Camera()
        self._keys.clear()
        self.update()

    def walk(self, x: float, y: float, yaw: float) -> None:
        """Puts the camera at eye height at a point in the plan."""
        self.camera = Camera(yaw=yaw, walking=True, at=(x, -y))
        self.setFocus()
        self.update()

    def image(self, w: int = 1400, h: int = 900, plain: bool = False) -> QImage:
        """The view as a picture. ``plain``: without marking the chosen piece."""
        if self.detailed:
            if renderer().scene is not self.scene:
                renderer().load(self.scene)
            return renderer().picture(self.camera, max(w, 8), max(h, 8), self.open_side, None if plain else self.selected)
        img = QImage(w, h, QImage.Format.Format_RGB32)
        p = QPainter(img)
        self.simple.yaw, self.simple.pitch, self.simple.zoom = -self.camera.yaw, self.camera.pitch, self.camera.zoom
        self.simple.render_to(p, w, h)
        p.end()
        return img

    def paintEvent(self, e):
        k = self.devicePixelRatioF()
        img = self.image(round(self.width() * k), round(self.height() * k))
        img.setDevicePixelRatio(k)
        p = QPainter(self)
        p.drawImage(0, 0, img)
        p.end()

    def mousePressEvent(self, e):
        self._from, self._moved = e.position(), 0.0
        self.setFocus()

    def mouseMoveEvent(self, e):
        if self._from is None:
            return
        d, cam = e.position() - self._from, self.camera
        self._from = e.position()
        self._moved += abs(d.x()) + abs(d.y())
        if self._moved < 4:
            return
        if cam.walking:
            cam.yaw = (cam.yaw - d.x() * 0.25) % 360
            cam.look = max(-70.0, min(60.0, cam.look + d.y() * 0.2))
        elif e.buttons() & (Qt.MouseButton.RightButton | Qt.MouseButton.MiddleButton) or \
                e.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            x0, y0, x1, y1 = self.scene.bounds
            k = max(x1 - x0, y1 - y0, 200) * 1.3 / max(self.height(), 1) / cam.zoom
            a = math.radians(cam.yaw)
            dx, dy = -d.x() * k, d.y() * k
            cam.shift = (cam.shift[0] + dx * math.cos(a) + dy * math.sin(a), cam.shift[1] - dx * math.sin(a) + dy * math.cos(a))
        else:
            cam.yaw = (cam.yaw + d.x() * 0.4) % 360
            cam.pitch = max(8.0, min(90.0, cam.pitch + d.y() * 0.3))
        self.update()

    def mouseReleaseEvent(self, e):
        if self._from is not None and self._moved < 4 and e.button() == Qt.MouseButton.LeftButton and self.detailed:
            self.picked.emit(pick(self.scene, self.camera, self.width(), self.height(), e.position().x(), e.position().y()))
        self._from = None

    def wheelEvent(self, e):
        up = e.angleDelta().y() > 0
        if self.camera.walking:
            self._step(28 if up else -28, 0)
        else:
            self.camera.zoom = max(0.4, min(9.0, self.camera.zoom * (1.12 if up else 1 / 1.12)))
        self.update()

    KEYS = {Qt.Key.Key_W: (1, 0), Qt.Key.Key_Up: (1, 0), Qt.Key.Key_S: (-1, 0), Qt.Key.Key_Down: (-1, 0),
            Qt.Key.Key_A: (0, -1), Qt.Key.Key_D: (0, 1), Qt.Key.Key_Left: (0, -1), Qt.Key.Key_Right: (0, 1)}

    def keyPressEvent(self, e):
        if self.camera.walking and e.key() in self.KEYS and not e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if not e.isAutoRepeat():
                self._keys.add(e.key())
                self._clock.restart()
                self._timer.start()
        else:
            super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        if not e.isAutoRepeat():
            self._keys.discard(e.key())
        super().keyReleaseEvent(e)

    def focusOutEvent(self, e):
        self._keys.clear()
        super().focusOutEvent(e)

    def _walk(self) -> None:
        if not self._keys or not self.camera.walking:
            self._timer.stop()
            return
        far = 170 * min(self._clock.restart(), 60) / 1000                 # 1.7 m a second
        self._step(far * sum(self.KEYS[k][0] for k in self._keys), far * sum(self.KEYS[k][1] for k in self._keys))
        self.update()

    def _step(self, ahead: float, aside: float) -> None:
        a, (x, y), (x0, y0, x1, y1) = math.radians(self.camera.yaw), self.camera.at, self.scene.bounds
        x += math.sin(a) * ahead + math.cos(a) * aside
        y += math.cos(a) * ahead - math.sin(a) * aside
        self.camera.at = (max(x0 + 15, min(x1 - 15, x)), max(-y1 + 15, min(-y0 - 15, y)))
