#!/usr/bin/env python3
"""
Room Planner - draw a floor of rooms, add furniture and let the app arrange it.

Run:  python room_planner.py        (needs PySide6:  pip install PySide6)
"""
from __future__ import annotations

import json
import math
import os
import sys
import traceback

from PySide6.QtCore import (Qt, QRectF, QPointF, QLineF, Signal, QThread, QVariantAnimation,
                            QEasingCurve, QSize, QTimer, QSettings, QStandardPaths)
from PySide6.QtGui import (QColor, QPen, QPainter, QPolygonF, QPainterPath, QFont,
                           QFontMetricsF, QAction, QKeySequence, QImage, QPixmap, QIcon,
                           QPainterPathStroker, QActionGroup, QTransform)
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QGraphicsScene, QGraphicsView, QGraphicsItem, QWidget,
    QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton, QToolButton, QFrame, QMenu,
    QListWidget, QListWidgetItem, QLineEdit, QComboBox, QButtonGroup,
    QDoubleSpinBox, QCheckBox, QStackedWidget, QTableWidget,
    QHeaderView, QMessageBox, QFileDialog, QColorDialog, QStyleOptionGraphicsItem, QSizePolicy,
    QSlider, QTabBar, QInputDialog)

from arranger import (CATEGORIES, RULES, ROOM_TYPES, Spec, Arranger, poly_from_sides, edge_info,
                      polygon_area, polygon_centroid, point_in_poly, opening_segment, opening_keepout,
                      find_link, same_layout, INT_WALL, EXT_WALL, OUTLET_DEPTH)
from styles import (THEMES, LABEL_MODES, FLOOR_MATERIALS, SWATCHES, RealisticOptions, qcolor, paint_floor,
                    paint_furniture, paint_furniture_label)
from ui import (ACCENT, BAD, FURNITURE_MIME, Page, Rail, Tiles, Toast, apply_look, button, fields, icon, label, row,
                show_field)

STYLE_LABELS = {'classic': 'full', 'realistic': 'none', 'blueprint': 'name', 'print': 'name'}
"""Default furniture labels per drawing style; the user's own choice per style is remembered."""

APP_NAME = 'Room Planner'
DEFAULT_TEMPLATE = 'My bedroom'   # opened on first start (file in templates/)


def resource_path(*parts):
    """Path to a bundled file, both when run from source and from the packaged app."""
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


def list_templates():
    d = resource_path('templates')
    if not os.path.isdir(d):
        return []
    return sorted(os.path.splitext(f)[0] for f in os.listdir(d) if f.endswith('.json'))


def plans_dir():
    docs = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation) or os.path.expanduser('~')
    d = os.path.join(docs, 'Room Planner')
    os.makedirs(d, exist_ok=True)
    return d

# ----------------------------------------------------------------- colours
BG = '#1b1d22'
GRID_MINOR = '#21242a'
GRID_MAJOR = '#292d35'
FLOOR = '#ece6da'
FLOOR_LINE = '#e1d9c9'
WALL = '#4a5262'
WINDOW = '#a6d8f0'
LABEL = '#7d7464'

PRESETS = [  # name, category, width, depth (cm)
    ('Single bed', 'bed', 90, 200), ('Double bed', 'bed', 140, 200),
    ('Queen bed', 'bed', 160, 200), ('King bed', 'bed', 180, 200),
    ('Nightstand', 'nightstand', 45, 40),
    ('Wardrobe', 'wardrobe', 100, 60), ('Wardrobe, large', 'wardrobe', 200, 60),
    ('Dresser', 'dresser', 100, 45),
    ('Desk', 'desk', 140, 70), ('Desk, large', 'desk', 160, 80),
    ('Office chair', 'chair', 55, 55), ('Dining chair', 'chair', 45, 50),
    ('Bookshelf', 'bookshelf', 80, 30), ('Bookshelf, wide', 'bookshelf', 120, 35),
    ('Sofa, 2-seat', 'sofa', 160, 90), ('Sofa, 3-seat', 'sofa', 220, 95),
    ('Armchair', 'armchair', 80, 85), ('Coffee table', 'coffee_table', 110, 60),
    ('TV stand', 'tv', 160, 40),
    ('Dining table (4)', 'dining_table', 140, 90), ('Dining table (6)', 'dining_table', 180, 95),
    ('Storage cabinet', 'storage', 80, 40), ('Shoe rack', 'storage', 80, 30),
    ('Kitchen counter 60', 'counter', 60, 60), ('Kitchen counter 120', 'counter', 120, 60),
    ('Fridge', 'appliance', 60, 65), ('Stove', 'appliance', 60, 60),
    ('Dishwasher', 'appliance', 60, 60), ('Washing machine', 'appliance', 60, 60),
    ('Toilet', 'toilet', 40, 65), ('Sink', 'sink', 60, 45),
    ('Shower', 'bath', 90, 90), ('Bathtub', 'bath', 170, 75),
    ('Rug', 'rug', 200, 140), ('Rug, large', 'rug', 240, 170),
    ('Plant, large', 'plant', 50, 50), ('Plant, small', 'plant', 35, 35), ('Floor lamp', 'lamp', 40, 40),
    ('Side table', 'side_table', 45, 45), ('Floor mirror', 'mirror', 60, 12),
    ('Laundry basket', 'basket', 45, 35),
]


# ------------------------------------------------------------------- units
class Units:
    def __init__(self):
        self.m = False

    def fmt(self, cm):
        return f'{cm / 100:.2f} m' if self.m else f'{cm:.0f} cm'

    def num(self, cm):
        return f'{cm / 100:.2f}' if self.m else f'{cm:.0f}'

    def pair(self, w, d):
        return f'{w / 100:.2f}×{d / 100:.2f} m' if self.m else f'{w:.0f}×{d:.0f} cm'

    @staticmethod
    def area(cm2):
        return f'{cm2 / 1e4:.1f} m²'


UNITS = Units()


class LenSpin(QDoubleSpinBox):
    """Spin box that shows a length in the current unit but stores centimetres."""

    def __init__(self, lo=1.0, hi=5000.0, value=100.0, parent=None):
        super().__init__(parent)
        self._lo, self._hi = lo, hi
        self._disp_m = None
        self.setKeyboardTracking(False)
        self.setAccelerated(True)
        self.apply_units(value)

    def cm(self):
        return self.value() * 100 if self._disp_m else self.value()

    def set_cm(self, v):
        self.blockSignals(True)
        self.setValue(v / 100 if self._disp_m else v)
        self.blockSignals(False)

    def apply_units(self, value=None):
        v = self.cm() if value is None else value
        self.blockSignals(True)
        self._disp_m = UNITS.m
        if UNITS.m:
            self.setDecimals(2)
            self.setSingleStep(0.05)
            self.setSuffix(' m')
            self.setRange(self._lo / 100, self._hi / 100)
            self.setValue(v / 100)
        else:
            self.setDecimals(0)
            self.setSingleStep(5)
            self.setSuffix(' cm')
            self.setRange(self._lo, self._hi)
            self.setValue(v)
        self.blockSignals(False)


# ----------------------------------------------------------------- helpers
def qpoly(pts):
    return QPolygonF([QPointF(x, y) for x, y in pts])


def qpoly_area(poly):
    n = poly.count()
    if n < 3:
        return 0.0
    a = 0.0
    for i in range(n):
        p, q = poly.at(i), poly.at((i + 1) % n)
        a += p.x() * q.y() - q.x() * p.y()
    return abs(a) / 2


def lod_of(painter):
    return QStyleOptionGraphicsItem.levelOfDetailFromTransform(painter.worldTransform())


def cat_label(cat):
    return CATEGORIES.get(cat, CATEGORIES['other'])[0]


def cat_color(cat):
    return CATEGORIES.get(cat, CATEGORIES['other'])[1]


# ===================================================================== items
class FloorItem(QGraphicsItem):
    """Draws all walls and floors (walls first, so shared walls look right)."""

    def __init__(self, scn):
        super().__init__()
        self.scn = scn
        self.setZValue(0)
        self.setAcceptedMouseButtons(Qt.MouseButton.NoButton)

    def boundingRect(self):
        return self.scn.floor_bounds().adjusted(-60, -60, 60, 60)

    def shape(self):
        return QPainterPath()

    def paint(self, p, opt, widget=None):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        theme = self.scn.theme
        wall = qcolor(theme.wall)
        pen = QPen(wall, 2 * EXT_WALL)
        pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        p.setPen(pen)
        p.setBrush(wall)
        polys = [(qpoly(r.global_poly()), r) for r in self.scn.active_rooms()]
        for poly, _ in polys:
            p.drawPolygon(poly)
        lod = lod_of(p)
        for poly, r in polys:
            paint_floor(p, theme, poly, r.rtype, r.rid, lod, r.material, self.scn.realistic)


class RoomItem(QGraphicsItem):
    """Interactive handle for a room (selection, dragging, labels)."""

    def __init__(self, scn, rid, name, rtype, sides, x=0.0, y=0.0):
        super().__init__()
        self.scn = scn
        self.rid = rid
        self.name = name
        self.rtype = rtype
        self.show_dims = False       # draw the wall lengths for this room
        self.level = scn.level       # index of the floor (storey) the room is on
        self.material = 'auto'       # floor material in the realistic style (see styles.FLOOR_MATERIALS)
        self.sides, self.poly, self._edges = [], [], None
        self.set_sides(sides)
        self.setPos(x, y)
        self._last = QPointF(x, y)
        self.setZValue(1)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.set_interactive(True)

    def set_interactive(self, on):
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, on)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, on)
        self.setAcceptedMouseButtons(Qt.MouseButton.AllButtons if on else Qt.MouseButton.NoButton)

    def set_sides(self, sides):
        poly, err = poly_from_sides(sides)
        if err:
            raise ValueError(err)
        self.prepareGeometryChange()
        self.sides = [[float(a), b] for a, b in sides]
        self.poly = poly
        self._edges = None

    def global_poly(self):
        x, y = self.pos().x(), self.pos().y()
        return [(px + x, py + y) for px, py in self.poly]

    def edges(self):
        if self._edges is None:
            self._edges = edge_info(self.global_poly())
        return self._edges

    def area(self):
        return polygon_area(self.poly)

    def boundingRect(self):
        return qpoly(self.poly).boundingRect().adjusted(-25, -25, 25, 25)

    def shape(self):
        path = QPainterPath()
        path.addPolygon(qpoly(self.poly))
        path.closeSubpath()
        return path

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange and self.scn.dragging_room is self:
            self.scn.request_undo()
            if self.scn.snap_rooms:
                return self.scn.snap_room(self, value)
        elif change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self._edges = None
            d = self.pos() - self._last
            self._last = QPointF(self.pos())
            self.scn.room_moved(self, d.x(), d.y())
        return super().itemChange(change, value)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.scn.dragging_room = self
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        self.scn.dragging_room = None

    def mouseDoubleClickEvent(self, e):
        self.scn.focus_requested.emit(self)

    def paint(self, p, opt, widget=None):
        if self.isSelected():
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            pen = QPen(QColor(ACCENT), 3)
            pen.setCosmetic(True)
            p.setPen(pen)
            p.setBrush(QColor(79, 156, 249, 28))
            p.drawPolygon(qpoly(self.poly))


class RoomLabel(QGraphicsItem):
    """Constant-size name tag drawn on a room's top wall."""

    def __init__(self, room):
        super().__init__()
        self.room = room
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations, True)
        self.setZValue(35)
        self.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.f1 = QFont()
        self.f1.setPixelSize(12)
        self.f1.setBold(True)
        self.f2 = QFont()
        self.f2.setPixelSize(11)
        self._w = 100.0

    def texts(self):
        r = self.room
        sub = UNITS.area(r.area()) if r.rtype == r.name else f'{r.rtype} · {UNITS.area(r.area())}'
        return r.name, sub

    def refresh(self):
        a, b = self.texts()
        w = QFontMetricsF(self.f1).horizontalAdvance(a) + QFontMetricsF(self.f2).horizontalAdvance(b) + 30
        self.prepareGeometryChange()
        self._w = w
        br = qpoly(self.room.global_poly()).boundingRect()
        self.setPos(br.left() + 4, br.top() - EXT_WALL / 2)
        self.update()

    def boundingRect(self):
        k = self.room.scn.text_scale
        return QRectF(0, -12 * k, self._w * k, 24 * k)

    def paint(self, p, opt, widget=None):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        k = self.room.scn.text_scale
        if k != 1.0:
            p.scale(k, k)
        theme = self.room.scn.theme
        p.setPen(QPen(qcolor(theme.label_border), 1))
        p.setBrush(qcolor(theme.label_bg))
        p.drawRoundedRect(QRectF(0.5, -11, self._w - 1, 22), 11, 11)
        a, b = self.texts()
        p.setFont(self.f1)
        p.setPen(qcolor(theme.label_fg))
        p.drawText(QPointF(10, 4.5), a)
        x = 10 + QFontMetricsF(self.f1).horizontalAdvance(a) + 8
        p.setFont(self.f2)
        p.setPen(qcolor(theme.label_sub))
        p.drawText(QPointF(x, 4.5), b)


class OpeningItem(QGraphicsItem):
    """Door, open doorway or window on a room wall. Drag it along the walls."""

    def __init__(self, scn, oid, room, edge, offset, width, kind='door', hinge='left', swing='in'):
        super().__init__()
        self.scn = scn
        self.oid = oid
        self.room = room
        self.edge = edge
        self.offset = offset
        self.width = width
        self.kind = kind
        self.hinge = hinge
        self.swing = swing
        self.setZValue(6)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setToolTip('Drag along a wall to move it')

    def seg(self):
        return opening_segment(self.room.edges(), self.edge, self.offset, self.width)

    def link(self):
        A, B, t, n, wd = self.seg()
        others = [(r.rid, r.edges()) for r in self.scn.rooms if r is not self.room and r.level == self.room.level]
        return find_link(A, B, n, others)

    def thickness(self):
        if self.kind == 'outlet':
            return INT_WALL
        lk = self.link()
        return lk[3] if lk else EXT_WALL

    def boundingRect(self):
        A, B, t, n, wd = self.seg()
        m = wd + EXT_WALL + 40
        return QRectF(QPointF(A[0], A[1]), QPointF(B[0], B[1])).normalized().adjusted(-m, -m, m, m)

    def _quad(self, th, inner=0.6):
        A, B, t, n, wd = self.seg()
        return QPolygonF([QPointF(A[0] + n[0] * inner, A[1] + n[1] * inner),
                          QPointF(B[0] + n[0] * inner, B[1] + n[1] * inner),
                          QPointF(B[0] - n[0] * (th + 0.6), B[1] - n[1] * (th + 0.6)),
                          QPointF(A[0] - n[0] * (th + 0.6), A[1] - n[1] * (th + 0.6))])

    def shape(self):
        path = QPainterPath()
        if self.kind == 'outlet':
            A, B, t, n, wd = self.seg()
            P0 = (A[0] - t[0] * 4, A[1] - t[1] * 4)
            P1 = (B[0] + t[0] * 4, B[1] + t[1] * 4)
            d = OUTLET_DEPTH + 4
            path.addPolygon(QPolygonF([QPointF(*P0), QPointF(*P1), QPointF(P1[0] + n[0] * d, P1[1] + n[1] * d),
                                       QPointF(P0[0] + n[0] * d, P0[1] + n[1] * d)]))
        else:
            path.addPolygon(self._quad(self.thickness(), inner=18))
        path.closeSubpath()
        return path

    def _paint_outlet(self, p, A, B, t, n, wd):
        def pt(base, a, b):
            return QPointF(base[0] + t[0] * a + n[0] * b, base[1] + t[1] * a + n[1] * b)
        z = OUTLET_DEPTH
        theme = self.scn.theme
        if theme.furniture == 'line':
            # plan symbol: a small half circle on the wall with two prongs
            fg = qcolor(theme.line_fg)
            p.setPen(QPen(fg, 1.1))
            p.setBrush(qcolor(theme.line_fill))
            c = pt(A, wd / 2, 0)
            r = max(4.0, min(7.0, wd / 2))
            path = QPainterPath()
            path.moveTo(pt(A, wd / 2 - r, 0))
            for k in range(0, 19):
                a = math.radians(k * 10)
                path.lineTo(QPointF(c.x() + (-math.cos(a) * t[0] + math.sin(a) * n[0]) * r,
                                    c.y() + (-math.cos(a) * t[1] + math.sin(a) * n[1]) * r))
            p.drawPath(path)
            p.drawLine(QLineF(pt(A, wd / 2 - r * 0.4, r), pt(A, wd / 2 - r * 0.4, r + 4)))
            p.drawLine(QLineF(pt(A, wd / 2 + r * 0.4, r), pt(A, wd / 2 + r * 0.4, r + 4)))
            if self.isSelected():
                pen = QPen(QColor(ACCENT), 2)
                pen.setCosmetic(True)
                p.setPen(pen)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPolygon(QPolygonF([pt(A, -4, 0), pt(A, wd + 4, 0), pt(A, wd + 4, z + 4), pt(A, -4, z + 4)]))
            return
        p.setPen(QPen(QColor(245, 166, 35, 170), 1, Qt.PenStyle.DashLine))
        p.setBrush(QColor(245, 166, 35, 45))
        p.drawPolygon(QPolygonF([pt(A, 0, 0), pt(A, wd, 0), pt(A, wd, z), pt(A, 0, z)]))
        # the plate is exactly as wide as the outlet (its Width), so it matches your measurement
        p.setPen(QPen(QColor('#7a4e00'), 0))
        p.setBrush(QColor('#f5a623'))
        p.drawPolygon(QPolygonF([pt(A, 0, 0), pt(A, wd, 0), pt(A, wd, 8), pt(A, 0, 8)]))
        if wd >= 14:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor('#4a2f00'))
            for f in (0.3, 0.7):
                p.drawEllipse(pt(A, wd * f, 4), 1.5, 1.5)
        if self.isSelected():
            pen = QPen(QColor(ACCENT), 2)
            pen.setCosmetic(True)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolygon(QPolygonF([pt(A, -4, 0), pt(A, wd + 4, 0), pt(A, wd + 4, z + 4), pt(A, -4, z + 4)]))

    def hinge_points(self):
        A, B, t, n, wd = self.seg()
        right = (n[1], -n[0])     # "right" as seen from inside the room, facing the wall
        da = A[0] * right[0] + A[1] * right[1]
        db = B[0] * right[0] + B[1] * right[1]
        if (self.hinge == 'right') == (da > db):
            return A, B
        return B, A

    def paint(self, p, opt, widget=None):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        A, B, t, n, wd = self.seg()
        if self.kind == 'outlet':
            self._paint_outlet(p, A, B, t, n, wd)
            return
        th = self.thickness()
        quad = self._quad(th)
        theme = self.scn.theme
        if self.kind == 'window':
            p.setPen(QPen(qcolor(theme.window_line), 1.2))
            p.setBrush(qcolor(theme.window_fill))
            p.drawPolygon(quad)
            for k in ((0.5,) if theme.furniture != 'line' else (0.35, 0.65)):
                mid = th * k
                p.drawLine(QLineF(A[0] - n[0] * mid, A[1] - n[1] * mid, B[0] - n[0] * mid, B[1] - n[1] * mid))
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(qcolor(theme.floor) if theme.floor_kind != 'material' else QColor('#cbb08a'))
            p.drawPolygon(quad)
            wall = qcolor(theme.wall)
            p.setPen(QPen(wall.darker(130) if wall.lightness() < 160 else wall, 2))
            for P in (A, B):
                p.drawLine(QLineF(P[0], P[1], P[0] - n[0] * th, P[1] - n[1] * th))
            if self.kind == 'door':
                H, O = self.hinge_points()
                u = ((O[0] - H[0]) / wd, (O[1] - H[1]) / wd)
                if self.swing == 'in':
                    base, nd = H, n
                else:
                    base, nd = (H[0] - n[0] * th, H[1] - n[1] * th), (-n[0], -n[1])
                pts = [QPointF(base[0], base[1])]
                for k in range(0, 19):
                    a = math.radians(k * 5)
                    pts.append(QPointF(base[0] + wd * (math.cos(a) * u[0] + math.sin(a) * nd[0]),
                                       base[1] + wd * (math.cos(a) * u[1] + math.sin(a) * nd[1])))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qcolor(theme.door_swing))
                p.drawPolygon(QPolygonF(pts))
                arc = QPen(qcolor(theme.door_arc), 1.2, Qt.PenStyle.DashLine)
                p.setPen(arc)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPolyline(QPolygonF(pts[1:]))
                leaf = QPen(qcolor(theme.door_leaf), 3.5 if theme.furniture != 'line' else 2.2)
                leaf.setCapStyle(Qt.PenCapStyle.RoundCap)
                p.setPen(leaf)
                p.drawLine(QLineF(base[0], base[1], base[0] + nd[0] * wd, base[1] + nd[1] * wd))
        if self.isSelected():
            pen = QPen(QColor(ACCENT), 2)
            pen.setCosmetic(True)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolygon(self._quad(th, inner=4))

    # dragging along walls (of any room)
    def mousePressEvent(self, e):
        super().mousePressEvent(e)
        e.accept()

    def mouseMoveEvent(self, e):
        pos = e.scenePos()
        best = None
        for r in self.scn.active_rooms():
            for i, (p0, q0, t, L, n) in enumerate(r.edges()):
                s = (pos.x() - p0[0]) * t[0] + (pos.y() - p0[1]) * t[1]
                sc = max(0.0, min(L, s))
                cx, cy = p0[0] + t[0] * sc, p0[1] + t[1] * sc
                dist = math.hypot(pos.x() - cx, pos.y() - cy)
                if best is None or dist < best[0]:
                    best = (dist, r, i, s, L)
        if best is None:
            return
        _, r, i, s, L = best
        off = max(0.0, min(L - min(self.width, L), s - self.width / 2))
        if self.scn.snap_grid:
            off = round(off / 5) * 5
            off = max(0.0, min(L - min(self.width, L), off))
        if (r, i, off) != (self.room, self.edge, self.offset):
            self.scn.request_undo()
            self.prepareGeometryChange()
            self.room, self.edge, self.offset = r, i, off
            self.scn.openings_changed()

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)


class FurnitureItem(QGraphicsItem):
    def __init__(self, scn, d):
        super().__init__()
        self.scn = scn
        self.uid = d['id']
        self.room_id = d.get('room')
        self.name = d.get('name', 'Item')
        self.cat = d.get('cat', 'other')
        self.w = float(d.get('w', 100))
        self.d = float(d.get('d', 60))
        self.color = d.get('color') or cat_color(self.cat)
        self.locked = bool(d.get('locked', False))
        self.front = d.get('front')      # clearance overrides (cm); None = category default
        self.side = d.get('side')
        self.around = d.get('around')
        self.reasons = []
        self._dragging = False
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, not self.locked)
        self.setZValue(8 if self.cat == 'rug' else 10)
        self.setAcceptHoverEvents(True)
        self.setPos(float(d.get('x', 0)), float(d.get('y', 0)))
        self.setRotation(float(d.get('rot', 0)))
        self.update_tooltip()

    def to_dict(self):
        return dict(id=self.uid, room=self.room_id, name=self.name, cat=self.cat, w=self.w, d=self.d,
                    x=round(self.x(), 2), y=round(self.y(), 2), rot=round(self.rotation() % 360, 2),
                    color=self.color, locked=self.locked,
                    **{k: getattr(self, k) for k in ('front', 'side', 'around') if getattr(self, k) is not None})

    def eff(self, key):
        """Effective clearance (cm): your override, else the category default."""
        v = getattr(self, key)
        return v if v is not None else RULES.get(self.cat, RULES['other']).get(key, 0)

    def set_clear(self, key, v):
        self.prepareGeometryChange()
        default = RULES.get(self.cat, RULES['other']).get(key, 0)
        setattr(self, key, None if abs(v - default) < 0.5 else v)
        self.update()

    def reset_clear(self):
        self.prepareGeometryChange()
        self.front = self.side = self.around = None
        self.update()

    def has_clear_override(self):
        return any(getattr(self, k) is not None for k in ('front', 'side', 'around'))

    def set_locked(self, v):
        self.locked = v
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, not v)
        self.update()

    def set_size(self, w, d):
        self.prepareGeometryChange()
        self.w, self.d = w, d
        self.update_tooltip()

    def set_reasons(self, reasons):
        if reasons != self.reasons:
            self.reasons = reasons
            self.update_tooltip()
            self.update()

    def update_tooltip(self):
        t = f'{self.name} ({cat_label(self.cat)})\n{UNITS.fmt(self.w)} × {UNITS.fmt(self.d)}'
        if self.locked:
            t += '\nLocked'
        if self.reasons:
            t += '\n⚠ ' + '\n⚠ '.join(self.reasons)
        self.setToolTip(t)

    def rect(self):
        return QRectF(-self.w / 2, -self.d / 2, self.w, self.d)

    def boundingRect(self):
        pad = max(175.0, max(self.eff('front'), self.eff('side'), self.eff('around')) + 10) if self.scn.show_clear else 4
        return self.rect().adjusted(-pad, -pad, pad, pad)

    def shape(self):
        path = QPainterPath()
        path.addRect(self.rect())
        return path

    def scene_poly(self, sh=0.6):
        return self.mapToScene(self.rect().adjusted(sh, sh, -sh, -sh))

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange and self._dragging:
            self.scn.request_undo()
            return self.scn.snap_furniture(self, value)
        if change in (QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged,
                      QGraphicsItem.GraphicsItemChange.ItemRotationHasChanged):
            self.scn.schedule_collisions()
        return super().itemChange(change, value)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        self._dragging = False

    # ------------------------------------------------------------ painting
    def paint(self, p, opt, widget=None):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, d = self.w, self.d
        r = self.rect()
        lod = lod_of(p)
        if self.scn.show_clear and self.cat != 'rug':
            self._paint_zones(p)
        theme = self.scn.theme
        if theme.furniture != 'classic':
            light = None
            if theme.furniture == 'realistic' and self.scn.realistic.window_light:
                light = self.scn.light_at(self)
                if light is not None:
                    a = math.radians(-self.rotation())
                    light = (light[0] * math.cos(a) - light[1] * math.sin(a),
                             light[0] * math.sin(a) + light[1] * math.cos(a))
            paint_furniture(p, theme, self, lod, self.scn.realistic, light)
            self._paint_overlays(p, r, lod)
            if lod > 0.22:
                paint_furniture_label(p, theme, self, self.scn.label_mode, self.rotation())
            self._paint_selection(p, r)
            return
        col = QColor(self.color)
        if self.cat == 'rug':
            fill = QColor(col)
            fill.setAlpha(150)
            p.setBrush(fill)
            pen = QPen(col.darker(140), 1.5, Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.drawRoundedRect(r, 4, 4)
            p.setPen(QPen(col.darker(115), 1))
            p.drawRoundedRect(r.adjusted(8, 8, -8, -8), 3, 3)
        else:
            p.setPen(QPen(col.darker(165), 1.6))
            p.setBrush(col)
            p.drawRoundedRect(r, 3, 3)
            if lod > 0.25:
                self._paint_details(p, col)
        self._paint_overlays(p, r, lod)
        if lod > 0.22 and self.scn.label_mode != 'none':
            self._paint_label(p)
        self._paint_selection(p, r)

    def size_text(self):
        """Width × depth in the current unit, e.g. '160 cm × 200 cm'."""
        return f'{UNITS.fmt(self.w)} × {UNITS.fmt(self.d)}'

    def _paint_overlays(self, p, r, lod):
        """Red warning tint and the lock badge (same in every style)."""
        if self.reasons:
            p.setPen(QPen(QColor(BAD), 2.5))
            p.setBrush(QColor(229, 72, 77, 70))
            p.drawRoundedRect(r, 3, 3)
        if self.locked and lod > 0.3:
            self._paint_lock(p, r)

    def _paint_selection(self, p, r):
        if self.isSelected():
            pen = QPen(QColor(ACCENT), 2.5, Qt.PenStyle.DashLine)
            pen.setCosmetic(True)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(r.adjusted(-3, -3, 3, 3))

    def _paint_zones(self, p):
        rule = RULES.get(self.cat, RULES['other'])
        w, d = self.w, self.d
        zones = []
        z = self.eff('front')
        if z:
            zones.append(QRectF(-w / 2, d / 2, w, z))
        s = self.eff('side')
        if s:
            span = rule.get('side_span', 1.0) * d
            zones.append(QRectF(-w / 2 - s, d / 2 - span, s, span))
            zones.append(QRectF(w / 2, d / 2 - span, s, span))
        a = self.eff('around')
        if a:
            zones.append(QRectF(-w / 2 - a, -d / 2 - a, w + 2 * a, d + 2 * a))
        pct = self.scn.clear_pct
        pen = QPen(QColor(79, 156, 249, 160 if pct > 0 else 0), 1, Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.setBrush(QColor(79, 156, 249, int(255 * pct / 100)))
        for zr in zones:
            p.drawRect(zr)

    def _paint_details(self, p, col):
        w, d = self.w, self.d
        light = col.lighter(125)
        dark = col.darker(150)
        c = self.cat
        p.setPen(QPen(dark, 1.2))
        if c == 'bed':
            p.setBrush(light)
            n = 2 if w >= 120 else 1
            pw = (w - 18 - (n - 1) * 8) / n
            for i in range(n):
                p.drawRoundedRect(QRectF(-w / 2 + 9 + i * (pw + 8), -d / 2 + 8, pw, min(30, d * 0.15)), 6, 6)
            p.setBrush(col.lighter(110))
            p.drawRoundedRect(QRectF(-w / 2 + 3, -d / 2 + d * 0.3, w - 6, d * 0.7 - 3), 4, 4)
        elif c in ('sofa', 'armchair'):
            p.setBrush(dark.lighter(130))
            back = min(22, d * 0.28)
            arm = min(16, w * 0.12)
            p.drawRoundedRect(QRectF(-w / 2, -d / 2, w, back), 4, 4)
            p.drawRoundedRect(QRectF(-w / 2, -d / 2, arm, d), 4, 4)
            p.drawRoundedRect(QRectF(w / 2 - arm, -d / 2, arm, d), 4, 4)
            if c == 'sofa':
                seats = 3 if w >= 200 else 2
                sw = (w - 2 * arm) / seats
                for i in range(1, seats):
                    x = -w / 2 + arm + i * sw
                    p.drawLine(QLineF(x, -d / 2 + back, x, d / 2 - 4))
        elif c == 'wardrobe':
            p.drawLine(QLineF(0, -d / 2 + 4, 0, d / 2 - 4))
            p.setBrush(dark)
            for sx in (-6, 6):
                p.drawEllipse(QPointF(sx, d / 2 - 8), 2.2, 2.2)
        elif c == 'tv':
            p.setBrush(QColor('#1e2127'))
            p.drawRoundedRect(QRectF(-w * 0.35, -d / 2 + 4, w * 0.7, 7), 2, 2)
        elif c == 'chair':
            p.setBrush(dark.lighter(120))
            p.drawRoundedRect(QRectF(-w / 2 + 3, -d / 2 + 2, w - 6, min(12, d * 0.25)), 4, 4)
        elif c in ('dining_table', 'coffee_table', 'desk'):
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(-w / 2 + 5, -d / 2 + 5, w - 10, d - 10), 2, 2)
        elif c == 'toilet':
            p.setBrush(light)
            p.drawRoundedRect(QRectF(-w / 2 + 2, -d / 2 + 2, w - 4, d * 0.28), 3, 3)
            p.drawEllipse(QRectF(-w / 2 + 5, -d / 2 + d * 0.32, w - 10, d * 0.64))
        elif c == 'sink':
            p.setBrush(light)
            p.drawEllipse(QRectF(-w / 2 + 8, -d / 2 + 8, w - 16, d - 14))
        elif c == 'bath':
            p.setBrush(light)
            p.drawRoundedRect(QRectF(-w / 2 + 7, -d / 2 + 7, w - 14, d - 14), 14, 14)
        elif c == 'counter':
            p.drawLine(QLineF(-w / 2 + 2, d / 2 - 6, w / 2 - 2, d / 2 - 6))
        elif c == 'appliance':
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(-w / 2 + 6, -d / 2 + 6, w - 12, d - 12), 3, 3)
        if c not in ('dining_table', 'coffee_table'):
            # back edge + small "front" marker
            p.setPen(QPen(dark, 3))
            p.drawLine(QLineF(-w / 2 + 2, -d / 2 + 1.5, w / 2 - 2, -d / 2 + 1.5))
            s = max(4.0, min(9.0, min(w, d) * 0.12))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(dark)
            p.drawPolygon(QPolygonF([QPointF(-s, d / 2 - s - 2), QPointF(s, d / 2 - s - 2),
                                     QPointF(0, d / 2 - 2)]))

    def _paint_lock(self, p, r):
        p.save()
        p.translate(r.right() - 11, r.top() + 11)
        p.rotate(-self.rotation())
        p.setPen(QPen(QColor('#2b2f37'), 1.5))
        p.setBrush(QColor('#f5c451'))
        p.drawRoundedRect(QRectF(-5, -2, 10, 8), 1.5, 1.5)
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        path.moveTo(-3, -2)
        path.cubicTo(-3, -8, 3, -8, 3, -2)
        p.drawPath(path)
        p.restore()

    def _paint_label(self, p):
        rot = self.rotation() % 180
        swap = 45 < rot < 135
        aw = (self.d if swap else self.w) - 8
        ah = (self.w if swap else self.d) - 8
        if aw < 12 or ah < 10:
            return
        p.save()
        p.rotate(-self.rotation())
        f = QFont()
        f.setPixelSize(14)
        f.setBold(True)
        fm = QFontMetricsF(f)
        tw = fm.horizontalAdvance(self.name) + 2
        px = max(6.0, min(14.0, 14 * aw / tw, ah * 0.42))
        f.setPixelSize(max(1, int(round(px))))
        p.setFont(f)
        dark_text = QColor(self.color).lightness() > 150
        p.setPen(QColor('#22252b') if dark_text else QColor('#ffffff'))
        two = ah > px * 2.4 and self.scn.label_mode == 'full'
        name_rect = QRectF(-aw / 2, -px * (1.15 if two else 0.6), aw, px * 1.2)
        p.drawText(name_rect, Qt.AlignmentFlag.AlignCenter, self.name)
        if two:
            f2 = QFont()
            f2.setPixelSize(max(1, int(px * 0.8)))
            p.setFont(f2)
            dims = f'{UNITS.fmt(self.w)} × {UNITS.fmt(self.d)}'
            p.drawText(QRectF(-aw / 2, px * 0.15, aw, px), Qt.AlignmentFlag.AlignCenter, dims)
        p.restore()


class FocusOverlay(QGraphicsItem):
    """Dims everything except the focused room."""

    def __init__(self, scn):
        super().__init__()
        self.scn = scn
        self.setZValue(40)
        self.setAcceptedMouseButtons(Qt.MouseButton.NoButton)

    def boundingRect(self):
        return self.scn.sceneRect()

    def shape(self):
        return QPainterPath()

    def paint(self, p, opt, widget=None):
        room = self.scn.focus
        if room is None:
            return
        path = QPainterPath()
        path.addPolygon(qpoly(room.global_poly()))
        path.closeSubpath()
        st = QPainterPathStroker()
        st.setWidth(2 * EXT_WALL + 2)
        st.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        grown = st.createStroke(path).united(path)
        big = QPainterPath()
        big.addRect(self.scn.sceneRect())
        p.fillPath(big.subtracted(grown), qcolor(self.scn.theme.overlay))


class DimItem(QGraphicsItem):
    """Small wall-length labels for every room that has 'Show wall lengths' switched on."""

    def __init__(self, scn):
        super().__init__()
        self.scn = scn
        self.setZValue(45)
        self.setAcceptedMouseButtons(Qt.MouseButton.NoButton)

    def boundingRect(self):
        return self.scn.floor_bounds().adjusted(-300, -300, 300, 300)

    def shape(self):
        return QPainterPath()

    def paint(self, p, opt, widget=None):
        rooms = [r for r in self.scn.active_rooms() if r.show_dims or self.scn.force_dims]
        if not rooms:
            return
        z = max(lod_of(p), 1e-6) / self.scn.text_scale
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        f = QFont()
        f.setPixelSize(11)
        fm = QFontMetricsF(f)
        leader = QPen(QColor('#7d8693'), 1)
        leader.setCosmetic(True)
        placed = []
        for r in rooms:
            for (a, b, t, L, n) in r.edges():
                txt = UNITS.num(L)
                tw, th = fm.horizontalAdvance(txt) + 8, 15.0
                mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                short = L * z < 60 or L <= 40
                half = (th if abs(n[1]) > 0.5 else tw) / 2
                off = EXT_WALL + (6 + half + (16 if short else 0)) / z
                best = None
                for k in range(0, 8):
                    for sg in ((1,) if k == 0 else (1, -1)):
                        sh = sg * k * 14 / z
                        cx = mid[0] - n[0] * off + t[0] * sh
                        cy = mid[1] - n[1] * off + t[1] * sh
                        rect = QRectF(cx - tw / 2 / z, cy - th / 2 / z, tw / z, th / z)
                        if not any(rect.intersects(q) for q in placed):
                            best = (cx, cy, rect, k)
                            break
                    if best:
                        break
                if best is None:
                    continue
                cx, cy, rect, k = best
                placed.append(rect.adjusted(-2 / z, -2 / z, 2 / z, 2 / z))
                if short or k > 0:
                    p.setPen(leader)
                    p.drawLine(QLineF(mid[0], mid[1], cx, cy))
                p.save()
                p.translate(cx, cy)
                p.scale(1 / z, 1 / z)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qcolor(self.scn.theme.dim_bg))
                p.drawRoundedRect(QRectF(-tw / 2, -th / 2, tw, th), 4, 4)
                p.setFont(f)
                p.setPen(qcolor(self.scn.theme.dim_fg))
                p.drawText(QRectF(-tw / 2, -th / 2, tw, th), Qt.AlignmentFlag.AlignCenter, txt)
                p.restore()


class MeasureItem(QGraphicsItem):
    """The measuring tape: a line between two points with its length in the middle."""

    def __init__(self):
        super().__init__()
        self.a = self.b = None
        self.setZValue(60)
        self.setAcceptedMouseButtons(Qt.MouseButton.NoButton)

    def set_points(self, a, b):
        """Shows the distance from ``a`` to ``b`` (scene points), or hides it when ``a`` is None."""
        self.prepareGeometryChange()
        self.a, self.b = a, b
        self.update()

    def length(self):
        """Distance in centimetres (0 when nothing is measured)."""
        if self.a is None or self.b is None:
            return 0.0
        return math.hypot(self.b.x() - self.a.x(), self.b.y() - self.a.y())

    def boundingRect(self):
        if self.a is None or self.b is None:
            return QRectF()
        return QRectF(self.a, self.b).normalized().adjusted(-400, -400, 400, 400)

    def paint(self, p, opt, widget=None):
        if self.a is None or self.b is None:
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        z = max(lod_of(p), 1e-6)
        pen = QPen(QColor('#ff5a5f'), 2)
        pen.setCosmetic(True)
        p.setPen(pen)
        p.drawLine(QLineF(self.a, self.b))
        ln = self.length()
        if ln > 0.1:
            nx, ny = -(self.b.y() - self.a.y()) / ln, (self.b.x() - self.a.x()) / ln
            for pt in (self.a, self.b):
                p.drawLine(QLineF(pt.x() - nx * 8 / z, pt.y() - ny * 8 / z, pt.x() + nx * 8 / z, pt.y() + ny * 8 / z))
        text = UNITS.fmt(ln)
        mid = (self.a + self.b) / 2
        p.save()
        p.translate(mid)
        p.scale(1 / z, 1 / z)
        f = QFont()
        f.setPixelSize(13)
        f.setBold(True)
        p.setFont(f)
        w = QFontMetricsF(f).horizontalAdvance(text) + 14
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#ff5a5f'))
        p.drawRoundedRect(QRectF(-w / 2, -24, w, 20), 10, 10)
        p.setPen(QColor('white'))
        p.drawText(QRectF(-w / 2, -24, w, 20), Qt.AlignmentFlag.AlignCenter, text)
        p.restore()


# ===================================================================== scene
class PlannerScene(QGraphicsScene):
    undo_needed = Signal()
    modified = Signal()
    focus_requested = Signal(object)

    def __init__(self):
        super().__init__()
        self.setItemIndexMethod(QGraphicsScene.ItemIndexMethod.NoIndex)
        self.setSceneRect(-20000, -20000, 40000, 40000)
        self.rooms, self.openings, self.furn = [], [], []
        self.focus = None
        self.show_clear = False
        self.clear_pct = 14          # opacity of the clearance zones (%)
        self.theme = THEMES['classic']
        self.label_mode = 'full'     # furniture labels: 'full', 'name' or 'none'
        self.realistic = RealisticOptions()
        self.levels = ['Ground floor']   # floor (storey) names; rooms refer to them by index
        self.level = 0                   # the floor that is shown and edited
        self.force_dims = False          # show every wall length (used while printing)
        self.text_scale = 1.0            # size factor for room tags and wall lengths (raised while printing)
        self.snap_grid = True
        self.snap_walls = True
        self.snap_rooms = True
        self.dragging_room = None
        self._undo_pushed = False
        self._next = 1
        self.floor = FloorItem(self)
        self.addItem(self.floor)
        self.overlay = FocusOverlay(self)
        self.addItem(self.overlay)
        self.dims = DimItem(self)
        self.addItem(self.dims)
        self.measure = MeasureItem()
        self.addItem(self.measure)
        self._coll_timer = QTimer()
        self._coll_timer.setSingleShot(True)
        self._coll_timer.timeout.connect(self.update_collisions)

    # ---------------------------------------------------------------- basics
    def new_id(self):
        self._next += 1
        return self._next - 1

    def room_by_id(self, rid):
        return next((r for r in self.rooms if r.rid == rid), None)

    def active_rooms(self):
        """Rooms on the floor that is currently shown."""
        return [r for r in self.rooms if r.level == self.level]

    def room_level(self, rid):
        """Floor index of a room (0 if unknown)."""
        r = self.room_by_id(rid)
        return r.level if r else 0

    def set_level(self, level):
        """Shows one floor and hides everything on the others."""
        self.level = max(0, min(level, len(self.levels) - 1))
        if self.focus is not None and self.focus.level != self.level:
            self.set_focus(None)
        self.clearSelection()
        self.apply_level_visibility()

    def apply_level_visibility(self):
        """Hides rooms, openings and furniture that are not on the current floor."""
        for r in self.rooms:
            on = r.level == self.level
            r.setVisible(on)
            r.label.setVisible(on)
        for o in self.openings:
            o.setVisible(o.room.level == self.level)
        levels = {r.rid: r.level for r in self.rooms}
        for f in self.furn:
            f.setVisible(levels.get(f.room_id, 0) == self.level)
        self.refresh_geometry()

    def light_at(self, f):
        """Direction light travels at a piece of furniture: from the nearest window of its room (unit vector)."""
        best = None
        for o in self.openings:
            if o.kind != 'window' or o.room.rid != f.room_id:
                continue
            A, B, t, n, wd = o.seg()
            mx, my = (A[0] + B[0]) / 2, (A[1] + B[1]) / 2
            dx, dy = f.x() - mx, f.y() - my
            d = math.hypot(dx, dy)
            if d > 1 and (best is None or d < best[0]):
                best = (d, dx / d, dy / d)
        return None if best is None else (best[1], best[2])

    def room_at(self, x, y):
        for r in reversed(self.active_rooms()):
            if point_in_poly(x, y, r.global_poly()):
                return r
        return None

    def floor_bounds(self):
        rooms = self.active_rooms()
        if not rooms:
            return QRectF(0, 0, 400, 300)
        br = QRectF()
        for r in rooms:
            br = br.united(qpoly(r.global_poly()).boundingRect())
        return br

    def room_bounds(self, room):
        return qpoly(room.global_poly()).boundingRect()

    def request_undo(self):
        if not self._undo_pushed:
            self._undo_pushed = True
            self.undo_needed.emit()

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        if self._undo_pushed:
            self.after_user_change()

    def after_user_change(self):
        self._undo_pushed = False
        for f in self.furn:
            if f.isSelected():
                r = self.room_at(f.x(), f.y())
                if r is not None:
                    f.room_id = r.rid
        self.update_collisions()
        self.refresh_geometry()
        self.modified.emit()

    def refresh_geometry(self):
        self.floor.prepareGeometryChange()
        for o in self.openings:
            o.prepareGeometryChange()
        for r in self.rooms:
            r.label.refresh()
        self.update()

    def schedule_collisions(self):
        self._coll_timer.start(0)

    # --------------------------------------------------------------- rooms
    def add_room(self, name, rtype, sides, x=None, y=None, rid=None):
        if x is None:
            if self.active_rooms():
                b = self.floor_bounds()
                x, y = b.right() + INT_WALL, b.top()
            else:
                x, y = 0.0, 0.0
        r = RoomItem(self, rid if rid is not None else self.new_id(), name, rtype, sides, x, y)
        r.set_interactive(self.focus is None)
        self.addItem(r)
        r.label = RoomLabel(r)
        self.addItem(r.label)
        self.rooms.append(r)
        r.setVisible(r.level == self.level)
        r.label.setVisible(r.level == self.level)
        self.refresh_geometry()
        return r

    def remove_room(self, room):
        for f in [f for f in self.furn if f.room_id == room.rid]:
            self.remove_furniture(f)
        for o in [o for o in self.openings if o.room is room]:
            self.remove_opening(o)
        if self.focus is room:
            self.set_focus(None)
        self.rooms.remove(room)
        self.removeItem(room.label)
        self.removeItem(room)
        self.refresh_geometry()

    def room_moved(self, room, dx, dy):
        for f in self.furn:
            if f.room_id == room.rid and not (f.isSelected() and self.dragging_room is not None):
                f.moveBy(dx, dy)
        self.refresh_geometry()

    def snap_room(self, room, pos):
        dx = pos.x() - room.pos().x()
        dy = pos.y() - room.pos().y()
        E = edge_info([(x + dx, y + dy) for x, y in room.global_poly()])
        thr = 25.0
        bx = by = None
        for other in self.rooms:
            if other is room or other.level != room.level:
                continue
            for (p, q, t, L, n) in E:
                hor = abs(t[1]) < 0.5
                for (p2, q2, t2, L2, n2) in other.edges():
                    if hor != (abs(t2[1]) < 0.5):
                        continue
                    a, b = (0, 1) if hor else (1, 0)   # a: along-wall axis, b: across
                    lo = max(min(p[a], q[a]), min(p2[a], q2[a]))
                    hi = min(max(p[a], q[a]), max(p2[a], q2[a]))
                    cands_b = []
                    if hi - lo > -thr:
                        if n[b] == -n2[b]:     # facing walls -> interior wall gap
                            cands_b.append(p2[b] - n2[b] * INT_WALL - p[b])
                        else:                  # same side -> align walls in a row
                            cands_b.append(p2[b] - p[b])
                    for c in cands_b:
                        if abs(c) < thr:
                            if hor and (by is None or abs(c) < abs(by)):
                                by = c
                            if not hor and (bx is None or abs(c) < abs(bx)):
                                bx = c
                    facing = n[b] == -n2[b] and abs(p[b] - (p2[b] - n2[b] * INT_WALL)) < thr
                    inline = n[b] == n2[b] and abs(p[b] - p2[b]) < thr
                    if facing or inline:
                        # facing walls: flush corners; walls in one line: leave an interior wall between
                        shifts = (0.0,) if facing else (INT_WALL, -INT_WALL)
                        for e1 in (p[a], q[a]):
                            for e2 in (p2[a], q2[a]):
                                for sh in shifts:
                                    c = e2 + sh - e1
                                    if abs(c) < 18:
                                        if hor and (bx is None or abs(c) < abs(bx)):
                                            bx = c
                                        if not hor and (by is None or abs(c) < abs(by)):
                                            by = c
        nx, ny = pos.x(), pos.y()
        nx = nx + bx if bx is not None else (round(nx / 5) * 5 if self.snap_grid else nx)
        ny = ny + by if by is not None else (round(ny / 5) * 5 if self.snap_grid else ny)
        return QPointF(nx, ny)

    def set_focus(self, room):
        self.focus = room
        for r in self.rooms:
            r.set_interactive(room is None)
            if room is not None:
                r.setSelected(False)
        self.overlay.update()
        self.update()

    # ------------------------------------------------------------ openings
    def add_opening(self, room, kind, edge=None, offset=None, width=None, hinge='left', swing='in', oid=None):
        edges = room.edges()
        if width is None:
            width = {'door': 90.0, 'doorway': 100.0, 'window': 120.0, 'outlet': 20.0}[kind]
        if edge is None:
            used = {o.edge for o in self.openings if o.room is room}
            order = sorted(range(len(edges)), key=lambda i: -edges[i][3])
            if kind in ('door', 'doorway'):
                order = sorted(range(len(edges)), key=lambda i: (i in used, -edges[i][3]))
            edge = next((i for i in order if edges[i][3] >= width + 10), order[0])
        if offset is None:
            L = edges[edge][3]
            offset = 20.0 if kind in ('door', 'doorway') else max(0.0, (L - width) / 2)
        o = OpeningItem(self, oid if oid is not None else self.new_id(), room, edge, offset, width,
                        kind, hinge, swing)
        self.addItem(o)
        self.openings.append(o)
        o.setVisible(room.level == self.level)
        self.update_collisions()
        return o

    def remove_opening(self, o):
        self.openings.remove(o)
        self.removeItem(o)

    def openings_changed(self):
        self.refresh_geometry()
        self.schedule_collisions()

    def openings_for(self, room):
        """Openings affecting a room, in arranger format (own + doors in shared walls)."""
        out = []
        for o in self.openings:
            if o.room is room:
                out.append(dict(kind=o.kind, edge=o.edge, offset=o.offset, width=o.width,
                                into=(o.swing == 'in')))
            elif o.kind in ('door', 'doorway'):
                lk = o.link()
                if lk and lk[0] == room.rid:
                    out.append(dict(kind=o.kind, edge=lk[1], offset=lk[2], width=o.seg()[4],
                                    into=(o.swing == 'out')))
        return out

    def keepouts_typed(self, room):
        edges = room.edges()
        out = []
        for op in self.openings_for(room):
            k = opening_keepout(edges, op)
            if k:
                out.append((k, op['kind']))
        return out

    def keepouts_for(self, room):
        return [k for k, _ in self.keepouts_typed(room)]

    def flip_selected_door(self, attr):
        ops = [o for o in self.openings if o.isSelected() and o.kind == 'door']
        if not ops:
            return
        self.undo_needed.emit()
        for o in ops:
            if attr == 'hinge':
                o.hinge = 'right' if o.hinge == 'left' else 'left'
            else:
                o.swing = 'out' if o.swing == 'in' else 'in'
            o.prepareGeometryChange()
        self.openings_changed()
        self.modified.emit()

    # ----------------------------------------------------------- furniture
    def add_furniture(self, d):
        d = dict(d)
        d.setdefault('id', self.new_id())
        self._next = max(self._next, d['id'] + 1)
        f = FurnitureItem(self, d)
        self.addItem(f)
        self.furn.append(f)
        f.setVisible(self.room_level(f.room_id) == self.level)
        self.schedule_collisions()
        return f

    def remove_furniture(self, f):
        self.furn.remove(f)
        self.removeItem(f)

    def selected_furniture(self):
        return [f for f in self.furn if f.isSelected()]

    def delete_selected(self):
        sel = [i for i in self.selectedItems() if isinstance(i, (FurnitureItem, OpeningItem))]
        if not sel:
            return
        self.undo_needed.emit()
        for i in sel:
            if isinstance(i, FurnitureItem):
                self.remove_furniture(i)
            else:
                self.remove_opening(i)
        self.update_collisions()
        self.refresh_geometry()
        self.modified.emit()

    def duplicate_selected(self):
        sel = self.selected_furniture()
        if not sel:
            return
        self.undo_needed.emit()
        self.clearSelection()
        for f in sel:
            d = f.to_dict()
            d.pop('id')
            d['x'] += 30
            d['y'] += 30
            d['locked'] = False
            self.add_furniture(d).setSelected(True)
        self.modified.emit()

    def rotate_selected(self, delta):
        sel = [f for f in self.selected_furniture() if not f.locked]
        if not sel:
            return
        self.undo_needed.emit()
        for f in sel:
            f.setRotation((round(f.rotation() / 90) * 90 + delta) % 360 if abs(delta) == 90
                          else (f.rotation() + delta) % 360)
        self.update_collisions()
        self.modified.emit()

    def nudge_selected(self, dx, dy):
        sel = [f for f in self.selected_furniture() if not f.locked]
        if not sel:
            return
        self.request_undo()
        for f in sel:
            f.moveBy(dx, dy)
        self._undo_pushed = False
        self.update_collisions()
        self.modified.emit()

    def snap_furniture(self, item, pos):
        x, y = pos.x(), pos.y()
        th = math.radians(item.rotation())
        c, s = abs(math.cos(th)), abs(math.sin(th))
        hx = (item.w * c + item.d * s) / 2
        hy = (item.w * s + item.d * c) / 2
        if self.snap_grid:
            x = round((x - hx) / 5) * 5 + hx
            y = round((y - hy) / 5) * 5 + hy
        if self.snap_walls:
            room = self.room_at(x, y)
            if room is not None:
                thr = 12.0
                for (p, q, t, L, n) in room.edges():
                    if abs(t[1]) < 0.5:
                        ey = p[1]
                        lo, hi = min(p[0], q[0]), max(p[0], q[0])
                        if x + hx > lo + 1 and x - hx < hi - 1:
                            if n[1] > 0 and abs((y - hy) - ey) < thr:
                                y = ey + hy
                            elif n[1] < 0 and abs((y + hy) - ey) < thr:
                                y = ey - hy
                    else:
                        ex = p[0]
                        lo, hi = min(p[1], q[1]), max(p[1], q[1])
                        if y + hy > lo + 1 and y - hy < hi - 1:
                            if n[0] > 0 and abs((x - hx) - ex) < thr:
                                x = ex + hx
                            elif n[0] < 0 and abs((x + hx) - ex) < thr:
                                x = ex - hx
        return QPointF(x, y)

    def update_collisions(self):
        rpolys = {r.rid: qpoly(r.global_poly()) for r in self.rooms}
        kos = {r.rid: [(QPolygonF(QRectF(QPointF(k[0], k[1]), QPointF(k[2], k[3]))), kind)
                       for k, kind in self.keepouts_typed(r)] for r in self.rooms}
        polys = [f.scene_poly() for f in self.furn]
        reasons = {f: [] for f in self.furn}
        for i, f in enumerate(self.furn):
            rp = rpolys.get(f.room_id)
            a = qpoly_area(polys[i])
            if rp is None or qpoly_area(rp.intersected(polys[i])) < a - 2:
                reasons[f].append('Outside the room')
            if f.cat == 'rug':
                continue
            for k, kind in kos.get(f.room_id, []):
                if qpoly_area(polys[i].intersected(k)) > 2:
                    reasons[f].append('Blocks a power outlet' if kind == 'outlet' else 'Blocks a door or doorway')
                    if kind != 'outlet':
                        break
        levels = {r.rid: r.level for r in self.rooms}
        for i, f in enumerate(self.furn):
            if f.cat == 'rug':
                continue
            bi = polys[i].boundingRect()
            for j in range(i + 1, len(self.furn)):
                g = self.furn[j]
                if g.cat == 'rug' or not bi.intersects(polys[j].boundingRect()):
                    continue
                if levels.get(f.room_id, 0) != levels.get(g.room_id, 0):
                    continue                     # furniture on different floors never collides
                if qpoly_area(polys[i].intersected(polys[j])) > 2:
                    reasons[f].append(f'Overlaps "{g.name}"')
                    reasons[g].append(f'Overlaps "{f.name}"')
        for f, rs in reasons.items():
            f.set_reasons(rs)

    def set_theme(self, key):
        """Switch the drawing style (see styles.THEMES); unknown keys fall back to Classic."""
        self.theme = THEMES.get(key, THEMES['classic'])
        for v in self.views():
            v.resetCachedContent()
        self.update()

    def set_label_mode(self, mode):
        """How much text is written on furniture: 'full', 'name' or 'none'."""
        self.label_mode = mode if mode in LABEL_MODES else 'full'
        self.update()

    def set_show_clear(self, on):
        for f in self.furn:
            f.prepareGeometryChange()
        self.show_clear = on
        self.update()

    # ---------------------------------------------------------- serialise
    def to_dict(self):
        return {
            'version': 3,
            'units': 'm' if UNITS.m else 'cm',
            'floors': list(self.levels),
            'rooms': [dict(id=r.rid, name=r.name, type=r.rtype, sides=r.sides, dims=r.show_dims,
                           x=round(r.x(), 2), y=round(r.y(), 2),
                           **({'floor': r.level} if r.level else {}),
                           **({'material': r.material} if r.material != 'auto' else {})) for r in self.rooms],
            'openings': [dict(id=o.oid, room=o.room.rid, edge=o.edge, offset=round(o.offset, 2),
                              width=o.width, kind=o.kind, hinge=o.hinge, swing=o.swing)
                         for o in self.openings],
            'furniture': [f.to_dict() for f in self.furn],
        }

    def load_dict(self, data):
        self.set_focus(None)
        for f in list(self.furn):
            self.remove_furniture(f)
        for o in list(self.openings):
            self.remove_opening(o)
        for r in list(self.rooms):
            self.rooms.remove(r)
            self.removeItem(r.label)
            self.removeItem(r)
        self._next = 1
        ids = [1]
        self.levels = list(data.get('floors') or ['Ground floor'])
        keep = self.level
        for rd in data.get('rooms', []):
            self.level = min(int(rd.get('floor', 0)), len(self.levels) - 1)
            rr = self.add_room(rd['name'], rd.get('type', 'Other'), rd['sides'], rd['x'], rd['y'], rid=rd['id'])
            rr.show_dims = bool(rd.get('dims', False))
            rr.material = rd.get('material', 'auto') if rd.get('material') in FLOOR_MATERIALS else 'auto'
            ids.append(rd['id'])
        self.level = min(keep, len(self.levels) - 1)
        for od in data.get('openings', []):
            room = self.room_by_id(od['room'])
            if room:
                self.add_opening(room, od['kind'], od['edge'], od['offset'], od['width'],
                                 od.get('hinge', 'left'), od.get('swing', 'in'), oid=od['id'])
                ids.append(od['id'])
        for fd in data.get('furniture', []):
            self.add_furniture(fd)
            ids.append(fd['id'])
        self._next = max(ids) + 1
        self.apply_level_visibility()
        self.update_collisions()
        self.refresh_geometry()


# ====================================================================== view
class PlannerView(QGraphicsView):
    mouse_moved = Signal(float, float)
    escape = Signal()
    measure_toggled = Signal()
    zoomed = Signal(float)
    released = Signal()
    dropped = Signal(dict, float, float)

    def __init__(self, scene):
        super().__init__(scene)
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setMouseTracking(True)
        self._pan = None
        self.measuring = False       # measure mode: drag to measure a distance
        self._measure_from = None
        self.covered = 0             # pixels at the right that a panel lies on top of
        self.setAcceptDrops(True)

    def zoom(self):
        return self.transform().m11()

    def wheelEvent(self, e):
        f = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        z = self.zoom() * f
        if 0.03 < z < 8:
            self.scale(f, f)
            self.zoomed.emit(self.zoom())

    def fit_rect(self, rect):
        """Shows ``rect`` as large as it fits, beside the panel on the right."""
        rect = rect.adjusted(-70, -70, 70, 70)
        w, h = max(self.viewport().width() - self.covered, 80), max(self.viewport().height(), 80)
        z = max(0.03, min(8.0, w / rect.width(), h / rect.height()))
        self.setTransform(QTransform.fromScale(z, z))
        self.centerOn(rect.center().x() + self.covered / 2 / z, rect.center().y())
        self.zoomed.emit(self.zoom())

    def uncover(self, rect):
        """Moves the plan just enough that ``rect`` is not under the panel on the right."""
        r = self.mapFromScene(rect).boundingRect()
        over = r.right() + 14 - (self.viewport().width() - self.covered)
        if self.covered and over > 0 and r.left() - over > 0:
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() + over)

    def dragEnterEvent(self, e):
        if e.mimeData().hasFormat(FURNITURE_MIME):
            e.acceptProposedAction()

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, e):
        if e.mimeData().hasFormat(FURNITURE_MIME):
            at = self.mapToScene(e.position().toPoint())
            self.dropped.emit(json.loads(bytes(e.mimeData().data(FURNITURE_MIME))), at.x(), at.y())
            e.acceptProposedAction()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.MiddleButton or (
                e.button() == Qt.MouseButton.LeftButton and e.modifiers() & Qt.KeyboardModifier.AltModifier):
            self._pan = e.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        if self.measuring and e.button() == Qt.MouseButton.LeftButton:
            self._measure_from = self._snap_measure(self.mapToScene(e.position().toPoint()))
            self.scene().measure.set_points(self._measure_from, self._measure_from)
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._pan is not None:
            d = e.position() - self._pan
            self._pan = e.position()
            self.horizontalScrollBar().setValue(int(self.horizontalScrollBar().value() - d.x()))
            self.verticalScrollBar().setValue(int(self.verticalScrollBar().value() - d.y()))
            return
        sp = self.mapToScene(e.position().toPoint())
        self.mouse_moved.emit(sp.x(), sp.y())
        if self.measuring:
            if self._measure_from is not None:
                end = self._snap_measure(sp)
                if e.modifiers() & Qt.KeyboardModifier.ShiftModifier:          # straight lines
                    d = end - self._measure_from
                    end = self._measure_from + (QPointF(d.x(), 0) if abs(d.x()) >= abs(d.y()) else QPointF(0, d.y()))
                self.scene().measure.set_points(self._measure_from, end)
            return
        super().mouseMoveEvent(e)

    def _snap_measure(self, pt):
        """Snaps a measuring point to the nearest room corner within 12 screen pixels."""
        best, lim = pt, 12 / max(self.zoom(), 1e-6)
        for r in self.scene().active_rooms():
            for x, y in r.global_poly():
                if math.hypot(x - pt.x(), y - pt.y()) < lim:
                    best, lim = QPointF(x, y), math.hypot(x - pt.x(), y - pt.y())
        return best

    def mouseReleaseEvent(self, e):
        if self._pan is not None:
            self._pan = None
            self.unsetCursor()
            return
        if self.measuring:
            self._measure_from = None
            return
        super().mouseReleaseEvent(e)
        self.released.emit()

    def keyPressEvent(self, e):
        scn = self.scene()
        k = e.key()
        shift = bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if k == Qt.Key.Key_R:
            scn.rotate_selected(-90 if shift else 90)
        elif k == Qt.Key.Key_E:
            scn.rotate_selected(-15 if shift else 15)
        elif k == Qt.Key.Key_H:
            scn.flip_selected_door('hinge')
        elif k == Qt.Key.Key_S and not (e.modifiers() & Qt.KeyboardModifier.ControlModifier):
            scn.flip_selected_door('swing')
        elif k in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            scn.delete_selected()
        elif k in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down):
            st = 1 if shift else 5
            dx = {Qt.Key.Key_Left: -st, Qt.Key.Key_Right: st}.get(k, 0)
            dy = {Qt.Key.Key_Up: -st, Qt.Key.Key_Down: st}.get(k, 0)
            scn.nudge_selected(dx, dy)
        elif k == Qt.Key.Key_M:
            self.measure_toggled.emit()
        elif k == Qt.Key.Key_Escape:
            if self.measuring or self.scene().measure.a is not None:
                self.scene().measure.set_points(None, None)
                self.measure_toggled.emit() if self.measuring else None
                return
            self.escape.emit()
        else:
            super().keyPressEvent(e)

    def drawBackground(self, p, rect):
        theme = self.scene().theme
        p.fillRect(rect, qcolor(theme.bg))
        z = self.zoom()
        for step, col in ((50, theme.grid_minor), (100, theme.grid_major)):
            if step * z < 7:
                continue
            p.setPen(QPen(QColor(col), 0))
            x = math.floor(rect.left() / step) * step
            while x < rect.right():
                p.drawLine(QLineF(x, rect.top(), x, rect.bottom()))
                x += step
            y = math.floor(rect.top() / step) * step
            while y < rect.bottom():
                p.drawLine(QLineF(rect.left(), y, rect.right(), y))
                y += step


# =============================================================== room dialog
class PolyPreview(QWidget):
    def __init__(self):
        super().__init__()
        self.poly, self.err = None, None
        self.numbers = False         # number the walls, as in the list of walls
        self.setMinimumSize(300, 230)

    def set_poly(self, poly, err):
        self.poly, self.err = poly, err
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(BG))
        if not self.poly:
            p.setPen(QColor(BAD))
            p.drawText(self.rect().adjusted(12, 12, -12, -12),
                       Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.err or '')
            return
        xs = [q[0] for q in self.poly]
        ys = [q[1] for q in self.poly]
        bw, bh = max(xs) - min(xs), max(ys) - min(ys)
        s = min((self.width() - 220) / (bw + 2 * EXT_WALL), (self.height() - 110) / (bh + 2 * EXT_WALL), 1.6)
        ox = (self.width() - bw * s) / 2 - min(xs) * s
        oy = (self.height() - bh * s) / 2 - min(ys) * s
        pts = [QPointF(ox + x * s, oy + y * s) for x, y in self.poly]
        pen = QPen(QColor(WALL), max(8.0, 2 * EXT_WALL * s))
        pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        p.setPen(pen)
        p.setBrush(QColor(FLOOR))
        p.drawPolygon(QPolygonF(pts))
        f = QFont()
        f.setPixelSize(15)
        p.setFont(f)
        cx, cy = polygon_centroid([(q.x(), q.y()) for q in pts])
        for i, a in enumerate(pts):
            b = pts[(i + 1) % len(pts)]
            m = QPointF((a.x() + b.x()) / 2, (a.y() + b.y()) / 2)
            L = math.hypot(self.poly[(i + 1) % len(pts)][0] - self.poly[i][0],
                           self.poly[(i + 1) % len(pts)][1] - self.poly[i][1])
            nrm = math.hypot(b.x() - a.x(), b.y() - a.y()) or 1
            off = EXT_WALL * s + 18                                       # outside the wall (the shape runs clockwise)
            tp = m + QPointF((b.y() - a.y()) / nrm * (off + 24), -(b.x() - a.x()) / nrm * off)
            p.setPen(QColor('#eef0f4'))
            p.drawText(QRectF(tp.x() - 60, tp.y() - 11, 120, 22), Qt.AlignmentFlag.AlignCenter,
                       f'{i + 1}:  {UNITS.fmt(L)}' if self.numbers else UNITS.fmt(L))
        f.setPixelSize(20)
        p.setFont(f)
        p.setPen(QColor('#5d5546'))
        p.drawText(QRectF(cx - 120, cy - 14, 240, 28), Qt.AlignmentFlag.AlignCenter,
                   UNITS.area(polygon_area(self.poly)))
        if not self.numbers:
            return
        p.setBrush(QColor(ACCENT))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(pts[0], 5, 5)


class RoomEditor(Page):
    """The panel for a new room or the shape of an existing one. The drawing beside it follows every change."""

    done = Signal(bool)

    def __init__(self, preview):
        super().__init__('New room')
        self.preview = preview
        self.name, self.rtype = QLineEdit(), QComboBox()
        self.rtype.addItems(list(ROOM_TYPES.keys()))
        self.add(fields(('Name', self.name, True), ('Room type', self.rtype, True)))

        self.preset = QComboBox()                       # the state; the three buttons show it
        self.preset.addItems(['Rectangle', 'L-shape', 'Custom'])
        self.shape_buttons = QButtonGroup(self)
        shapes = QHBoxLayout()
        shapes.setSpacing(8)
        for i, (key, text) in enumerate((('Rectangle', 'Rectangle'), ('L-shape', 'L-shape'), ('Custom', 'Own shape'))):
            b = QToolButton()
            b.setIcon(icon(key, size=34))
            b.setIconSize(QSize(34, 34))
            b.setText(text)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setCheckable(True)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            b.clicked.connect(lambda _=False, k=i: self.preset.setCurrentIndex(k))
            self.shape_buttons.addButton(b, i)
            shapes.addWidget(b)
        self.add(label('Shape', 'sub'), shapes)

        self.params, self.notch, self.own = QWidget(), QWidget(), QWidget()
        self.p_w, self.p_l = LenSpin(50, 5000, 400), LenSpin(50, 5000, 300)
        self.p_nw, self.p_nl = LenSpin(10, 5000, 150), LenSpin(10, 5000, 120)
        g = fields(('Width', self.p_w), ('Length', self.p_l))
        g.setContentsMargins(0, 0, 0, 0)
        self.params.setLayout(g)
        g = fields(('Cut-out width', self.p_nw), ('Cut-out length', self.p_nl))
        g.setContentsMargins(0, 0, 0, 0)
        self.notch.setLayout(g)
        own = QVBoxLayout(self.own)
        own.setContentsMargins(0, 0, 0, 0)
        own.addWidget(label('Walk around the room clockwise from the blue dot. The first wall goes to the right.', 'soft'))
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(['Length', 'Then turn'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setDefaultSectionSize(36)
        self.table.setMinimumHeight(290)
        own.addWidget(self.table)
        own.addLayout(row(button('+ Wall', lambda: (self.add_row(100, 'R'), self.to_custom())),
                          button('Remove last', self.del_row)))
        self.status = label()
        self.b_ok = button('Add room', lambda: self.done.emit(True), primary=True)
        self.add(self.params, self.notch, self.own, self.status, row(button('Cancel', lambda: self.done.emit(False)), self.b_ok))
        self.box.addStretch(1)

        self._filling = False
        self.preset.currentIndexChanged.connect(self.preset_changed)
        for sp in (self.p_w, self.p_l, self.p_nw, self.p_nl):
            sp.valueChanged.connect(self.fill_from_params)
        self.open('Room', 'Bedroom')

    def open(self, name, rtype, sides=None, title='New room'):
        """Starts with a new room, or with the ``sides`` of an existing one."""
        self.heading.setText(title)
        self.b_ok.setText('Save' if sides else 'Add room')
        sides = sides or [[400, 'R'], [300, 'R'], [400, 'R'], [300, 'R']]
        self.name.setText(name)
        self.rtype.setCurrentText(rtype)
        (a, b), turns = (sides[0][0], sides[1][0]), ''.join(t for _, t in sides[:-1])
        self._filling = True
        self.p_w.set_cm(a)
        if len(sides) == 4 and turns == 'RRR' and a == sides[2][0] and b == sides[3][0]:
            self.preset.setCurrentText('Rectangle')
            self.p_l.set_cm(b)
        elif len(sides) == 6 and turns == 'RRLRR' and abs(a - sides[2][0] - sides[4][0]) < 0.1 \
                and abs(sides[5][0] - b - sides[3][0]) < 0.1:
            self.preset.setCurrentText('L-shape')
            self.p_l.set_cm(sides[5][0])
            self.p_nw.set_cm(sides[2][0])
            self.p_nl.set_cm(sides[3][0])
        else:
            self.preset.setCurrentText('Custom')
        self._filling = False
        self.set_rows(sides)
        self.update_param_visibility()
        self.validate()

    def update_param_visibility(self):
        mode = self.preset.currentText()
        self.params.setVisible(mode != 'Custom')
        self.notch.setVisible(mode == 'L-shape')
        self.own.setVisible(mode == 'Custom')
        self.preview.numbers = mode == 'Custom'
        self.preview.update()
        self.shape_buttons.button(self.preset.currentIndex()).setChecked(True)

    def preset_changed(self):
        self.update_param_visibility()
        if not self._filling:
            self.fill_from_params()

    def fill_from_params(self):
        mode = self.preset.currentText()
        if self._filling or mode == 'Custom':
            return
        W, L = self.p_w.cm(), self.p_l.cm()
        if mode == 'Rectangle':
            sides = [[W, 'R'], [L, 'R'], [W, 'R'], [L, 'R']]
        else:
            nw = min(self.p_nw.cm(), W - 10)
            nl = min(self.p_nl.cm(), L - 10)
            sides = [[W, 'R'], [L - nl, 'R'], [nw, 'L'], [nl, 'R'], [W - nw, 'R'], [L, 'R']]
        self.set_rows(sides)

    def to_custom(self):
        if not self._filling and self.preset.currentText() != 'Custom':
            self._filling = True
            self.preset.setCurrentText('Custom')
            self.update_param_visibility()
            self._filling = False

    def set_rows(self, sides):
        self._filling = True
        self.table.setRowCount(0)
        for length, turn in sides:
            self.add_row(length, turn)
        self._filling = False
        self.validate()

    def add_row(self, length, turn):
        r = self.table.rowCount()
        self.table.insertRow(r)
        sp = LenSpin(1, 5000, length)
        cb = QComboBox()
        cb.addItems(['Right', 'Left'])
        cb.setCurrentIndex(0 if turn == 'R' else 1)
        sp.valueChanged.connect(lambda *_: (self.to_custom(), self.validate()))
        cb.currentIndexChanged.connect(lambda *_: (self.to_custom(), self.validate()))
        self.table.setCellWidget(r, 0, sp)
        self.table.setCellWidget(r, 1, cb)
        self.validate()

    def del_row(self):
        if self.table.rowCount() > 4:
            self.table.removeRow(self.table.rowCount() - 1)
            self.to_custom()
            self.validate()

    def sides(self):
        out = []
        for r in range(self.table.rowCount()):
            sp = self.table.cellWidget(r, 0)
            cb = self.table.cellWidget(r, 1)
            if sp is None or cb is None:
                continue
            out.append([round(sp.cm(), 2), 'R' if cb.currentIndex() == 0 else 'L'])
        return out

    def validate(self):
        if self._filling:
            return
        n = self.table.rowCount()
        for r in range(n):
            cb = self.table.cellWidget(r, 1)
            if cb:
                cb.setEnabled(r < n - 1)
        poly, err = poly_from_sides(self.sides())
        self.preview.set_poly(poly, err)
        ok = poly is not None
        self.b_ok.setEnabled(ok)
        if ok:
            self.status.setText(f'✓ Floor area {UNITS.area(polygon_area(poly))}')
            self.status.setStyleSheet('color:#7fd18b')
        else:
            self.status.setText(err)
            self.status.setStyleSheet(f'color:{BAD}')

    def result_data(self):
        return dict(name=self.name.text().strip() or 'Room', rtype=self.rtype.currentText(),
                    sides=self.sides())


# =========================================================== thumbnails etc.
class Piece:
    """What the furniture painters need to know about a piece that is not on the plan (tiles and layouts)."""

    def __init__(self, name, cat, w, d, color=None, uid=1):
        self.name, self.cat, self.w, self.d, self.uid = name, cat, w, d, uid
        self.color = color or cat_color(cat)


def furniture_picture(name, cat, w, d, size=QSize(76, 54)):
    """A small picture of a piece of furniture, for the library."""
    pm = QPixmap(size * 2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.translate(size.width(), size.height())
    k = min(2 * (size.width() - 6) / max(w, 1), 2 * (size.height() - 6) / max(d, 1), 1.1)
    p.scale(k, k)
    paint_furniture(p, THEMES['realistic'], Piece(name, cat, w, d), k)
    p.end()
    pm.setDevicePixelRatio(2)
    return QIcon(pm)


def render_layout(room_poly, rtype, keepouts, items, size=QSize(130, 130)):
    """A small plan of one suggested layout. items: list of (Piece, x, y, rotation)."""
    pm = QPixmap(size * 2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    xs = [q[0] for q in room_poly]
    ys = [q[1] for q in room_poly]
    bw, bh = max(xs) - min(xs) + 2 * EXT_WALL + 8, max(ys) - min(ys) + 2 * EXT_WALL + 8
    s = min(pm.width() / bw, pm.height() / bh)
    p.translate(pm.width() / 2, pm.height() / 2)
    p.scale(s, s)
    p.translate(-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2)
    poly, theme = qpoly(room_poly), THEMES['realistic']
    pen = QPen(QColor(WALL), 2 * EXT_WALL)
    pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
    p.setPen(pen)
    p.setBrush(QColor(FLOOR))
    p.drawPolygon(poly)
    p.save()
    paint_floor(p, theme, poly, rtype, 1, s)
    p.restore()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(90, 162, 255, 45))
    for k in keepouts:
        p.drawRect(QRectF(QPointF(k[0], k[1]), QPointF(k[2], k[3])))
    for piece, cx, cy, rot in sorted(items, key=lambda it: it[0].cat != 'rug'):
        p.save()
        p.translate(cx, cy)
        p.rotate(rot)
        paint_furniture(p, theme, piece, s)
        p.restore()
    p.end()
    pm.setDevicePixelRatio(2)
    return pm


class ArrangeWorker(QThread):
    produced = Signal(object)

    def __init__(self, poly, ops, specs, rtype, seeds, time_limit, want=1, any_angle=False):
        super().__init__()
        self.args = (poly, ops, specs, rtype)
        self.any_angle = any_angle
        self.seeds = seeds
        self.time_limit = time_limit
        self.want = want

    def run(self):
        poly, ops, specs, rtype = self.args
        found = []
        for s in self.seeds:
            if self.isInterruptionRequested():
                break
            try:
                r = Arranger(poly, ops, specs, rtype, seed=s, time_limit=self.time_limit,
                             any_angle=self.any_angle).run()
                if any(same_layout(r.placements, f.placements) for f in found):
                    continue
                found.append(r)
            except Exception:
                r = RuntimeError(traceback.format_exc())
            self.produced.emit(r)
            if len(found) >= self.want:
                break


# =============================================================== main window
def apply_dark(app):
    """Gives the program its look (see ``ui.py``)."""
    apply_look(app, resource_path)


PANEL_WIDTH, INSPECTOR_WIDTH = 344, 304


HINT = 'Double-click a room to work on it alone · R turns · Alt or middle-drag moves the plan · scroll zooms'


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.resize(1440, 900)
        self.scene = PlannerScene()
        self.view = PlannerView(self.scene)
        self.undo_stack, self.redo_stack = [], []
        self.path = None
        self._dirty, self._suggest = False, 'My floor'
        self.settings = QSettings('RoomPlanner', 'RoomPlanner')
        self._sync = False
        self._prop_pushed = False
        self.worker = None
        self.anim = None
        self.layout_results = []
        self.tool, self._editing, self.inspect = 'Rooms', None, False

        self._build_window()
        self._build_actions()
        self._build_pages()
        self._build_inspector()
        self.toast = Toast(self.stage)
        self.status_pos = QLabel()
        self.status_zoom = QLabel()
        self.statusBar().addPermanentWidget(self.status_pos)
        self.statusBar().addPermanentWidget(self.status_zoom)
        self.statusBar().showMessage(HINT, 0)

        self.scene.undo_needed.connect(self.push_undo)
        self.scene.modified.connect(self.on_modified)
        self.scene.selectionChanged.connect(self.refresh_inspector)
        self.scene.focus_requested.connect(self.focus_room)
        self.view.mouse_moved.connect(lambda x, y: self.status_pos.setText(
            f'x {UNITS.fmt(x)}   y {UNITS.fmt(y)}'))
        self.view.zoomed.connect(lambda z: self.status_zoom.setText(f'zoom {z * 100:.0f}%'))
        self.view.escape.connect(self.overview)
        self.view.released.connect(self.place_inspector)
        self.view.dropped.connect(self.drop_furniture)
        self.view.measure_toggled.connect(lambda: self.toggle_measure(not self.view.measuring))
        self.set_tool('Rooms')
        self.start_up()
        self.view.setFocus()

    # -------------------------------------------------------------- window
    def _build_window(self):
        """The frame: tools at the left, one panel, and the plan with a bar above it."""
        central = QWidget()
        lay = QHBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.rail = Rail([('Rooms', 'Rooms and floors'), ('Doors', 'Doors, windows and power outlets'),
                          ('Furniture', 'Add furniture'), ('Arrange', 'Let the program place the furniture'),
                          ('Measure', 'Measure a distance (M)'), ('3D', 'See the rooms in 3D (Ctrl+3)'),
                          ('Print', 'Print or save a picture (Ctrl+P)')], ('Look', 'Drawing style, labels, units and grid'))
        self.rail.chosen.connect(self.rail_clicked)
        self.panel = QFrame()
        self.panel.setObjectName('panel')
        self.panel.setFixedWidth(PANEL_WIDTH)
        pl = QVBoxLayout(self.panel)
        pl.setContentsMargins(0, 0, 0, 0)
        self.pages = QStackedWidget()
        pl.addWidget(self.pages)

        right = QVBoxLayout()
        right.setSpacing(0)
        top = QFrame()
        top.setObjectName('top')
        top.setFixedHeight(54)
        self.top = QHBoxLayout(top)
        self.top.setContentsMargins(16, 0, 12, 0)
        self.top.setSpacing(6)
        self.plan_name = label('', 'sub')
        self.plan_name.setWordWrap(False)
        self.plan_name.setStyleSheet('padding: 0 10px 0 0')
        self.floor_tabs = QTabBar()
        self.floor_tabs.setExpanding(False)
        self.floor_tabs.setDrawBase(False)
        self.floor_tabs.setToolTip('Floors of this plan. Double-click to rename.')
        self.floor_tabs.currentChanged.connect(self.switch_floor)
        self.floor_tabs.tabBarDoubleClicked.connect(lambda i: self.rename_floor(i))
        self.top.addWidget(self.plan_name)
        self.top.addWidget(self.floor_tabs, 0, Qt.AlignmentFlag.AlignVCenter)
        right.addWidget(top)

        self.stage = QStackedWidget()
        self.room_preview, self.paper = PolyPreview(), QLabel()
        self.paper.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.paper.setMinimumSize(200, 200)
        self.paper.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        for w in (self.view, self.room_preview, self.paper):
            self.stage.addWidget(w)
        self.view3d = None                                  # made the first time it is needed
        right.addWidget(self.stage, 1)
        lay.addWidget(self.rail)
        lay.addWidget(self.panel)
        lay.addLayout(right, 1)
        self.setCentralWidget(central)

    def rail_clicked(self, name):
        """A tool was clicked. Clicking the open one again hides its panel, for more room."""
        if name == 'Measure':
            if self.stage.currentWidget() is not self.view:
                self.set_tool('Rooms')
            self.toggle_measure(not self.view.measuring)
        elif name == self.tool and self.pages.currentWidget() is not self.editor:
            self.panel.setVisible(not self.panel.isVisible())
        else:
            self.set_tool(name)
        self.mark_rail()

    def set_tool(self, name):
        """Opens a tool: its panel, and the plan, the 3D view or the paper beside it."""
        if self._editing is not None:
            self.close_editor(False)
        self.tool = name
        self.panel.setVisible(True)
        self.pages.setCurrentWidget(self.tool_pages[name])
        if name in ('3D', 'Print') and self.view.measuring:
            self.toggle_measure(False)
        if name == '3D':
            self.update_3d()
        elif name == 'Print':
            self.stage.setCurrentWidget(self.paper)
            self.print_options.set_floors(len(self.scene.levels))
            QTimer.singleShot(0, self.update_paper)
        else:
            self.stage.setCurrentWidget(self.view)
        self.refresh_inspector()
        self.mark_rail()

    def mark_rail(self):
        """Shows which tool is open."""
        for n, b in self.rail.buttons.items():
            b.setChecked(self.view.measuring if n == 'Measure' else n == self.tool)

    @property
    def dirty(self):
        """Whether there are changes that are not saved."""
        return self._dirty

    @dirty.setter
    def dirty(self, on):
        self._dirty = on
        self.b_save.setText('Save' if on or not self.path else 'Saved')
        self.b_save.setObjectName('primary' if on else '')
        self.b_save.style().unpolish(self.b_save)
        self.b_save.style().polish(self.b_save)

    def show_name(self):
        """Writes the name of the plan above it."""
        name = os.path.splitext(os.path.basename(self.path))[0] if self.path else self._suggest
        self.plan_name.setText(name if len(name) <= 28 else name[:27] + '…')
        self.plan_name.setToolTip(self.path or 'Not saved yet')

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.place_inspector(settle=False)
        if self.stage.currentWidget() is self.paper:
            QTimer.singleShot(0, self.update_paper)

    # ------------------------------------------------------------- actions
    def _act(self, text, slot, shortcut=None, checkable=False, tip=None):
        a = QAction(text, self)
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
        a.setCheckable(checkable)
        if tip:
            a.setToolTip(tip)
        a.triggered.connect(slot)
        return a

    def _build_actions(self):
        self.a_new = self._act('New', lambda: self.new_project(), 'Ctrl+N')
        self.a_open = self._act('Open…', self.open_file, 'Ctrl+O')
        self.a_save = self._act('Save', self.save_file, 'Ctrl+S')
        self.a_saveas = self._act('Save as…', lambda: self.save_file(True), 'Ctrl+Shift+S')
        self.a_export = self._act('Save picture (PNG)…', self.export_png, 'Ctrl+E')
        self.a_pdf = self._act('Print or save PDF…', lambda: self.set_tool('Print'), 'Ctrl+P', tip='Print the plan, or save it as a PDF at a standard scale')
        self.a_3d = self._act('3D view', self.show_3d, 'Ctrl+3', tip='Look at the focused room or the floor in 3D')
        self.a_measure = self._act('Measure', self.toggle_measure, checkable=True,
                                   tip='Drag on the plan to measure a distance (M). Shift keeps the line straight.')
        self.a_textures = self._act('Textures', lambda v: self.set_realistic('textures', v), checkable=True,
                                    tip='Wood grain, fabric and stone textures in the Realistic style')
        self.a_light = self._act('Light from windows', lambda v: self.set_realistic('window_light', v),
                                 checkable=True, tip='Shadows fall away from the nearest window (Realistic style)')
        self.a_add_floor = self._act('Add floor', self.add_floor)
        self.a_rename_floor = self._act('Rename floor…', lambda: self.rename_floor(self.scene.level))
        self.a_delete_floor = self._act('Delete floor…', self.delete_floor)
        self.a_example = self._act('Load example floor', self.load_example)
        self.a_quit = self._act('Quit', self.close, 'Ctrl+Q')
        self.a_undo = self._act('Undo', self.undo, 'Ctrl+Z')
        self.a_redo = self._act('Redo', self.redo, 'Ctrl+Shift+Z')
        self.a_dup = self._act('Duplicate', self.scene.duplicate_selected, 'Ctrl+D')
        self.a_rot = self._act('Rotate 90°', lambda: self.scene.rotate_selected(90), tip='Rotate selection (R)')
        self.a_del = self._act('Delete', self.scene.delete_selected, tip='Delete selection (Del)')
        self.a_room = self._act('New room', self.new_room, 'Ctrl+R')
        self.a_overview = self._act('Floor overview', self.overview, tip='Show the whole floor (Esc)')
        self.a_focus = self._act('Focus room', self.focus_target, tip='Zoom in on the selected room')
        self.a_clear = self._act('Clearances', self.toggle_clear, checkable=True,
                                 tip='Show the free space each item needs')
        self.a_snap = self._act('Snap', self.toggle_snap, checkable=True, tip='Snap to grid, walls and rooms')
        self.a_snap.setChecked(True)
        self.a_arrange = self._act('Auto-arrange', lambda: self.run_arrange(False), 'Ctrl+Shift+A')
        self.a_layouts = self._act('Suggest layouts', lambda: self.run_arrange(True), 'Ctrl+L')

        m = self.menuBar().addMenu('&File')
        for a in (self.a_new, self.a_open, self.a_save, self.a_saveas):
            m.addAction(a)
        tm = m.addMenu('New from template')
        for name in list_templates():
            tm.addAction(name, lambda n=name: self.open_template(n))
        for a in (None, self.a_example, self.a_export, self.a_pdf, None, self.a_quit):
            m.addSeparator() if a is None else m.addAction(a)
        m = self.menuBar().addMenu('&Edit')
        for a in (self.a_undo, self.a_redo, None, self.a_dup, self.a_rot, self.a_del):
            m.addSeparator() if a is None else m.addAction(a)
        m = self.menuBar().addMenu('&View')
        for a in (self.a_overview, self.a_focus, self.a_3d, None, self.a_clear, self.a_snap, self.a_measure, None):
            m.addSeparator() if a is None else m.addAction(a)
        sm = m.addMenu('Drawing style')
        self.style_group = QActionGroup(self)
        self.style_actions = {}
        for key, theme in THEMES.items():
            a = self._act(theme.name, lambda _=False, k=key: self.set_style(k), checkable=True)
            self.style_group.addAction(a)
            sm.addAction(a)
            self.style_actions[key] = a
        lm = m.addMenu('Furniture labels')
        self.label_group = QActionGroup(self)
        self.label_actions = {}
        for key, text in LABEL_MODES.items():
            a = self._act(text, lambda _=False, k=key: self.set_label_mode(k), checkable=True)
            self.label_group.addAction(a)
            lm.addAction(a)
            self.label_actions[key] = a
        rm = m.addMenu('Realistic options')
        rm.addAction(self.a_textures)
        rm.addAction(self.a_light)
        rm.addSeparator()
        hint = rm.addAction('Floor material: per room, in the inspector')
        hint.setEnabled(False)
        m = self.menuBar().addMenu('F&loors')
        for a in (self.a_add_floor, self.a_rename_floor, self.a_delete_floor):
            m.addAction(a)
        m = self.menuBar().addMenu('&Room')
        m.addAction(self.a_room)
        m.addAction(self.a_arrange)
        m.addAction(self.a_layouts)
        m = self.menuBar().addMenu('&Help')
        m.addAction(self._act('Shortcuts', self.show_help, 'F1'))

        for name, a in (('Undo', self.a_undo), ('Redo', self.a_redo)):
            b = QToolButton()
            b.setObjectName('plain')
            b.setIcon(icon(name))
            b.setIconSize(QSize(22, 22))
            b.setToolTip(f'{name} ({a.shortcut().toString()})')
            b.clicked.connect(a.trigger)
            setattr(self, f'b_{name.lower()}', b)
        self.b_floor = QToolButton()
        self.b_floor.setObjectName('plain')
        self.b_floor.setText('+ Floor')
        self.b_floor.setToolTip('Add a floor above')
        self.b_floor.clicked.connect(lambda: self.add_floor())
        self.b_whole = button('Whole floor', self.overview, tip='Back to all rooms (Esc)')
        self.b_save = button('Save', self.save_file, tip='Save the plan (Ctrl+S)')
        self.top.addWidget(self.b_floor)
        self.top.addStretch(1)
        for w in (self.b_whole, self.b_undo, self.b_redo, self.b_save):
            self.top.addWidget(w)

    def set_style(self, key):
        """Apply a drawing style everywhere (canvas, export) and remember it, with that style's labels."""
        key = key if key in THEMES else 'classic'
        self.scene.set_theme(key)
        self.settings.setValue('style', key)
        self.style_actions[key].setChecked(True)
        self.style_buttons[key].setChecked(True)
        self.set_label_mode(self.settings.value(f'labels/{key}', STYLE_LABELS.get(key, 'full')))

    def set_label_mode(self, mode):
        """Choose how much text is written on furniture; remembered separately for each style."""
        mode = mode if mode in LABEL_MODES else 'full'
        self.scene.set_label_mode(mode)
        self.settings.setValue(f'labels/{self.scene.theme.key}', mode)
        self.label_actions[mode].setChecked(True)
        self.label_box.blockSignals(True)
        self.label_box.setCurrentIndex(self.label_box.findData(mode))
        self.label_box.blockSignals(False)

    def set_realistic(self, key, on):
        """Switch a Realistic-style option (textures, light from windows) and remember it."""
        setattr(self.scene.realistic, key, bool(on))
        self.settings.setValue(f'realistic/{key}', bool(on))
        for v in self.scene.views():
            v.resetCachedContent()
        self.scene.update()

    # -------------------------------------------------------------- floors
    def refresh_floor_tabs(self):
        """Rebuilds the floor tabs from the plan."""
        self.floor_tabs.blockSignals(True)
        while self.floor_tabs.count():
            self.floor_tabs.removeTab(0)
        for name in self.scene.levels:
            self.floor_tabs.addTab(name)
        self.floor_tabs.setCurrentIndex(self.scene.level)
        self.floor_tabs.setVisible(len(self.scene.levels) > 1)
        self.floor_tabs.blockSignals(False)
        self.a_delete_floor.setEnabled(len(self.scene.levels) > 1)
        self.b_floor.setVisible(self.scene.focus is None)

    def switch_floor(self, index):
        """Shows another floor."""
        if index < 0 or index == self.scene.level:
            return
        self.scene.set_level(index)
        self.refresh_floor_tabs()
        self.refresh_rooms()
        self.overview()

    def add_floor(self):
        """Adds an empty floor above the others and switches to it."""
        self.push_undo()
        n = len(self.scene.levels)
        self.scene.levels.append('First floor' if n == 1 else f'Floor {n}')
        self.scene.set_level(n)
        self.refresh_floor_tabs()
        self.refresh_rooms()
        self.overview()
        self.info(f'Added "{self.scene.levels[-1]}". Double-click its name to rename it.')

    def rename_floor(self, index):
        """Asks for a new name for a floor."""
        if not 0 <= index < len(self.scene.levels):
            return
        name, ok = QInputDialog.getText(self, 'Rename floor', 'Name', text=self.scene.levels[index])
        if ok and name.strip():
            self.push_undo()
            self.scene.levels[index] = name.strip()
            self.refresh_floor_tabs()

    def delete_floor(self):
        """Deletes the current floor with its rooms and furniture (after asking)."""
        if len(self.scene.levels) < 2:
            return
        lvl = self.scene.level
        rooms = self.scene.active_rooms()
        if QMessageBox.question(self, 'Delete floor', f'Delete "{self.scene.levels[lvl]}" and its {len(rooms)} '
                                'room(s) with all their furniture?') != QMessageBox.StandardButton.Yes:
            return
        self.push_undo()
        for r in rooms:
            self.scene.remove_room(r)
        for r in self.scene.rooms:
            if r.level > lvl:
                r.level -= 1
        del self.scene.levels[lvl]
        self.scene.set_level(max(0, lvl - 1))
        self.refresh_floor_tabs()
        self.on_modified()
        self.overview()

    # ------------------------------------------------------------ measure, 3D, PDF
    def toggle_measure(self, on=None):
        """Turns the measuring tape on or off (M)."""
        if on is None or isinstance(on, bool) is False:
            on = not self.view.measuring
        self.view.measuring = on
        self.a_measure.setChecked(on)
        self.mark_rail()
        self.view.setDragMode(QGraphicsView.DragMode.NoDrag if on else QGraphicsView.DragMode.RubberBandDrag)
        self.view.viewport().setCursor(Qt.CursorShape.CrossCursor if on else Qt.CursorShape.ArrowCursor)
        if on:
            self.toast.say('Drag from one point to another to measure')
            self.statusBar().showMessage('Measure: drag from one point to another. Shift: straight line. '
                                         'Corners snap. Esc or M: stop.', 0)
        else:
            self.toast.hide()
            self.scene.measure.set_points(None, None)
            self.statusBar().showMessage(HINT, 0)

    def _data_3d(self):
        """The focused room, or every room on this floor, as plain data for the 3D view."""
        rooms = [self.scene.focus] if self.scene.focus else self.scene.active_rooms()
        idx = {r.rid: i for i, r in enumerate(rooms)}
        rdata = [dict(poly=r.global_poly(), edges=r.edges(), material=r.material, type=r.rtype) for r in rooms]
        odata = []
        for o in self.scene.openings:
            if o.room.rid in idx:
                A, B, t, n, wd = o.seg()
                door = dict(hinge=tuple(o.hinge_points()[0]), swing=o.swing) if o.kind == 'door' else {}
                odata.append(dict(room=idx[o.room.rid], edge=o.edge, a=A, b=B, kind=o.kind, **door))
                link = o.link()
                if link and link[0] in idx and o.kind != 'outlet':       # the wall of the neighbour gets the same hole
                    other = rooms[idx[link[0]]]
                    p, q, t2, length, _ = other.edges()[link[1]]
                    a2, b2 = [max(0.0, min(length, (e[0] - p[0]) * t2[0] + (e[1] - p[1]) * t2[1])) for e in (A, B)]
                    at = [(p[0] + t2[0] * v, p[1] + t2[1] * v) for v in (a2, b2)]
                    odata.append(dict(room=idx[link[0]], edge=link[1], a=at[0], b=at[1],
                                      kind='doorway' if o.kind == 'door' else o.kind))
        fdata = [dict(uid=f.uid, name=f.name, cx=f.x(), cy=f.y(), w=f.w, d=f.d, rot=f.rotation(), cat=f.cat, color=f.color)
                 for f in self.scene.furn if f.room_id in idx]
        return rdata, odata, fdata

    def model_3d(self, cutaway):
        """The simple 3D model, for computers without OpenGL."""
        from view3d import build_model
        return build_model(*self._data_3d(), cutaway)

    def show_3d(self):
        """Opens the 3D view."""
        self.set_tool('3D')

    def update_3d(self, *_):
        """Shows the rooms as they are now in the 3D view."""
        from view3d import RoomView3D, build_scene
        if self.view3d is None:
            self.view3d = RoomView3D()
            self.view3d.picked.connect(self.picked_3d)
            self.stage.addWidget(self.view3d)
        self.stage.setCurrentWidget(self.view3d)
        rooms, openings, pieces = self._data_3d()
        if not self.show_furniture.isChecked():
            pieces = []
        walking = self.view3d.camera.walking
        walls = 'full' if walking else self.walls_box.currentData()
        what = self.scene.focus.name if self.scene.focus else self.scene.levels[self.scene.level]
        self.what_3d.setText(what if rooms else 'There are no rooms on this floor yet.')
        self.b_walk.setText('Stop walking' if walking else 'Walk through the rooms')
        self.b_walk.setEnabled(bool(rooms) and self.view3d.detailed)
        self.walls_box.setEnabled(not walking)
        self.help_3d.setText('Drag to look around. Walk with W A S D, the arrow keys or the scroll wheel.' if walking else
                             'Drag to turn, scroll to zoom, right-drag to move. Click furniture to change it.'
                             if self.view3d.detailed else
                             'Drag to turn, scroll to zoom. This computer shows the simple drawing, because its graphics '
                             'driver has no OpenGL 3.3.')
        self.view3d.selected = next((f.uid for f in self.scene.selected_furniture()), None)
        self.view3d.show_scene(build_scene(rooms, openings, pieces, walls), self.model_3d(walls == 'low'), walls == 'open')
        if walking and not self.view3d.camera.walking:                  # the place where you stood is gone
            self.update_3d()

    def toggle_walk(self):
        """Walks inside the rooms at eye height, or goes back outside."""
        if self.view3d.camera.walking:
            self.view3d.reset()
        else:
            rooms = [self.scene.focus] if self.scene.focus else self.scene.active_rooms()
            r = max(rooms, key=lambda q: q.area())
            x, y = polygon_centroid(r.global_poly())
            b = self.scene.room_bounds(r)
            yaw = 0.0 if b.height() >= b.width() else 90.0               # look along the room, from near one end
            back = max(b.width(), b.height()) * 0.36
            spot = (x, y + back) if yaw == 0 else (x - back, y)
            if not point_in_poly(*spot, r.global_poly()):
                spot = (x, y)
            self.view3d.walk(*spot, yaw)
        self.update_3d()

    def picked_3d(self, uid):
        """A piece of furniture was clicked in 3D: choose it, as in the plan."""
        self.scene.clearSelection()
        for f in self.scene.furn:
            if f.uid == uid:
                f.setSelected(True)

    def save_3d(self):
        """Saves the 3D view as a picture."""
        path, _ = QFileDialog.getSaveFileName(self, 'Save 3D picture', '3d-view.png', 'PNG image (*.png)')
        if path:
            k = 2400 / max(self.view3d.width(), 1)
            self.view3d.image(2400, round(self.view3d.height() * k), plain=True).save(path)
            self.toast.say(f'Saved {os.path.basename(path)}')

    def refresh_stage(self):
        """Draws the 3D view or the paper again after a change."""
        if self.stage.currentWidget() is self.paper:
            self.update_paper()
        elif self.view3d is not None and self.stage.currentWidget() is self.view3d:
            self.update_3d()

    def update_paper(self, *_):
        """Shows the page as it will be printed."""
        from pdf_export import preview
        if self.stage.currentWidget() is not self.paper:
            return
        if not self.scene.active_rooms():
            self.paper.setText('There are no rooms on this floor yet.')
            self.scale_label.setText('')
            return
        opt, k, found = self.print_options.values(), self.devicePixelRatioF(), []

        def draw(pages, title):
            i = next((j for j, pg in enumerate(pages) if pg[0] == self.scene.levels[level]), 0)
            self.scene.prepare_page(i)
            found.extend(preview(self.scene, *pages[i], title, opt['paper']))
        level = self.scene.level
        self._for_print(opt, self.plan_title(), draw)
        pm = QPixmap.fromImage(found[0]).scaled(self.paper.size() * k - QSize(56, 56), Qt.AspectRatioMode.KeepAspectRatio,
                                                Qt.TransformationMode.SmoothTransformation)
        pm.setDevicePixelRatio(k)
        self.paper.setPixmap(pm)
        self.scale_label.setText(f'Scale 1:{found[1]}. The largest standard scale that fits the paper.')

    def plan_title(self):
        """The name of the plan, for the title block and file names."""
        return os.path.splitext(os.path.basename(self.path))[0] if self.path else self._suggest

    def export_pdf(self):
        """Saves the plan as a PDF file, one page per floor, at a standard scale."""
        path, _ = QFileDialog.getSaveFileName(self, 'Save PDF', self.plan_title() + '.pdf', 'PDF (*.pdf)')
        if path:
            self.write_pdf(path, self.print_options.values(), self.plan_title())
            self.toast.say(f'Saved {os.path.basename(path)}')

    def write_pdf(self, path, opt, title):
        """Writes the PDF with the given options (see PrintOptions.values)."""
        from pdf_export import export_pdf
        self._for_print(opt, title, lambda pages, name: export_pdf(path, self.scene, pages, name, opt['paper']))

    def _for_print(self, opt, title, draw):
        """Dresses the plan for paper, calls ``draw(pages, title)``, and puts everything back."""
        keep = (self.scene.theme.key, self.scene.label_mode, self.scene.level, self.scene.focus)
        levels = list(range(len(self.scene.levels))) if opt['all_floors'] else [self.scene.level]
        sel = self.scene.selectedItems()
        self.scene.blockSignals(True)
        self.view.setUpdatesEnabled(False)
        try:
            self.scene.clearSelection()
            self.scene.set_focus(None)
            self.scene.set_theme(opt['style'])
            self.scene.set_label_mode(self.settings.value(f'labels/{opt["style"]}',
                                                          STYLE_LABELS.get(opt['style'], 'full')))
            self.scene.force_dims = opt['dims']
            pages = []
            for lvl in levels:
                self.scene.set_level(lvl)
                if self.scene.active_rooms():
                    pages.append((self.scene.levels[lvl], self.scene.floor_bounds().adjusted(-110, -110, 110, 110), lvl))
            self.scene.prepare_page = lambda i: self.scene.set_level(pages[i][2])
            if pages:
                draw([pg[:2] for pg in pages], title)
        finally:
            self.scene.force_dims = False
            self.scene.set_theme(keep[0])
            self.scene.set_label_mode(keep[1])
            self.scene.set_level(keep[2])
            if keep[3] is not None:
                self.scene.set_focus(keep[3])
            for i in sel:
                i.setSelected(True)
            self.scene.blockSignals(False)
            self.view.setUpdatesEnabled(True)

    # ---------------------------------------------------------- left panel
    def _build_pages(self):
        """One page per tool."""
        self.pickers = []
        self.tool_pages = {'Rooms': self._rooms_page(), 'Doors': self._doors_page(), 'Furniture': self._library_page(),
                           'Arrange': self._arrange_page(), '3D': self._page_3d(), 'Print': self._print_page(),
                           'Look': self._look_page()}
        self.editor = RoomEditor(self.room_preview)
        self.editor.done.connect(self.close_editor)
        for w in (*self.tool_pages.values(), self.editor):
            self.pages.addWidget(w)
        self.fill_library()

    def _picker(self):
        """A box that shows, and changes, which room things are done to."""
        box = QComboBox()
        box.activated.connect(lambda i, b=box: self.pick_room(b.itemData(i)))
        self.pickers.append(box)
        return fields(('Room', box, True))

    def _rooms_page(self):
        page = Page('Rooms')
        page.head.addWidget(button('+ Room', self.new_room, primary=True, tip='New room (Ctrl+R)'))
        self.room_list = QListWidget()
        self.room_list.setMinimumHeight(120)
        self.room_list.itemClicked.connect(self.room_list_clicked)
        self.room_list.itemDoubleClicked.connect(lambda it: self.focus_room(
            self.scene.room_by_id(it.data(Qt.ItemDataRole.UserRole))))
        page.box.addWidget(self.room_list, 1)
        page.add(row(button('Change shape', self.edit_room), button('Delete', self.delete_room)),
                 button('Work on this room alone', self.focus_target, tip='The same as double-clicking it'),
                 label('Drag a room to move it. It snaps to the walls of the others.', 'soft'))
        ready = QPushButton('Start from a ready home')
        menu = QMenu(ready)
        for name in list_templates():
            menu.addAction(name, lambda n=name: self.open_template(n))
        ready.setMenu(menu)
        page.add(ready)
        return page

    def _doors_page(self):
        page = Page('Doors and windows')
        page.add(self._picker())
        grid = QGridLayout()
        grid.setSpacing(8)
        for i, (text, kind) in enumerate((('Door', 'door'), ('Open doorway', 'doorway'), ('Window', 'window'),
                                          ('Power outlet', 'outlet'))):
            b = QToolButton()
            b.setIcon(icon(kind, size=38))
            b.setIconSize(QSize(38, 38))
            b.setText(text)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            b.setMinimumHeight(86)
            b.clicked.connect(lambda _=False, k=kind: self.add_opening(k))
            grid.addWidget(b, i // 2, i % 2)
        page.add(grid, label('Click one to add it, then drag it along the walls. Choose it on the plan to change its width, '
                             'hinge side and which way it opens.', 'soft'))
        page.box.addStretch(1)
        return page

    def _library_page(self):
        page = Page('Furniture')
        self.search = QLineEdit()
        self.search.setPlaceholderText('Search furniture')
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName('Search furniture')
        self.search.textChanged.connect(self.filter_library)
        self.lib = Tiles()
        self.lib.setMinimumHeight(250)
        self.lib.chosen.connect(lambda d: self._add_item(d['name'], d['cat'], d['w'], d['d']))
        page.add(self._picker(), self.search)
        page.box.addWidget(self.lib, 1)
        self.c_name = QLineEdit('My item')
        self.c_cat = QComboBox()
        for k, (text, _) in CATEGORIES.items():
            self.c_cat.addItem(text, k)
        self.c_cat.setCurrentIndex(self.c_cat.findData('other'))
        self.c_w = LenSpin(5, 2000, 100)
        self.c_d = LenSpin(5, 2000, 60)
        self.own = QWidget()
        g = QVBoxLayout(self.own)
        g.setContentsMargins(0, 0, 0, 0)
        g.addLayout(fields(('Name', self.c_name), ('Kind', self.c_cat), ('Width', self.c_w), ('Depth', self.c_d)))
        g.addWidget(button('Add it', self.add_custom, primary=True))
        self.own.hide()
        self.b_own = button('+ Own size', lambda: None)
        self.b_own.setCheckable(True)
        self.b_own.toggled.connect(self.own.setVisible)
        page.add(self.b_own, self.own)
        return page

    def fill_library(self):
        """Fills the furniture tiles (again after changing units)."""
        self.lib.clear()
        for name, cat, w, d in PRESETS:
            self.lib.add(dict(name=name, cat=cat, w=w, d=d), furniture_picture(name, cat, w, d), f'{name.replace(", ", "," + chr(10))}\n{UNITS.pair(w, d).rsplit(" ", 1)[0]}')
        self.filter_library(self.search.text())

    def filter_library(self, text):
        t = text.lower().strip()
        for i in range(self.lib.count()):
            it = self.lib.item(i)
            d = it.data(Qt.ItemDataRole.UserRole)
            it.setHidden(bool(t) and t not in f'{d["name"]} {cat_label(d["cat"])}'.lower())
        self.lib.doItemsLayout()

    def _arrange_page(self):
        page = Page('Auto-arrange')
        page.add(self._picker())
        self.arr_target = label('', 'soft')
        self.b_layouts = button('Suggest layouts', lambda: self.run_arrange(True), primary=True, tip='Ctrl+L')
        self.b_arrange = button('Just arrange it', lambda: self.run_arrange(False), tip='Ctrl+Shift+A')
        self.any_angle = QCheckBox('Also try diagonal places (45°)')
        self.any_angle.setToolTip('Armchairs, TV stands, desks, plants, lamps, rugs and coffee tables may stand '
                                  'diagonally, e.g. across a corner')
        self.any_angle.setChecked(self.settings.value('arrange/any_angle', False, type=bool))
        self.any_angle.toggled.connect(lambda v: self.settings.setValue('arrange/any_angle', v))
        self.thumb_area = QWidget()
        self.thumb_grid = QGridLayout(self.thumb_area)
        self.thumb_grid.setContentsMargins(0, 0, 0, 0)
        self.thumb_grid.setSpacing(8)
        self.thumb_area.setVisible(False)
        self.thumb_group = QButtonGroup(self)
        self.thumb_hint = label('Up to six different layouts are drawn here. Click one to use it, and undo if you change '
                                'your mind. Locked furniture stays where it is.', 'soft')
        self.msgs = QListWidget()
        self.msgs.setObjectName('messages')
        self.msgs.setWordWrap(True)
        self.msgs.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.msgs.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.msgs.setMinimumHeight(110)
        page.add(self.arr_target, row(self.b_layouts, self.b_arrange), self.any_angle, self.thumb_hint, self.thumb_area)
        page.box.addWidget(self.msgs, 1)
        return page

    def _page_3d(self):
        page = Page('3D view')
        self.what_3d, self.help_3d = label('', 'soft'), label('', 'soft')
        self.walls_box = QComboBox()
        for text, key in (('Open towards you', 'open'), ('Low, 1 m', 'low'), ('Full height', 'full')):
            self.walls_box.addItem(text, key)
        self.show_furniture = QCheckBox('Furniture')
        self.show_furniture.setChecked(True)
        self.b_walk = button('Walk through the rooms', self.toggle_walk)
        self.walls_box.currentIndexChanged.connect(self.update_3d)
        self.show_furniture.toggled.connect(self.update_3d)
        page.add(self.what_3d, fields(('Walls', self.walls_box, True)), self.show_furniture, self.b_walk,
                 button('Turn back to the start', lambda: (self.view3d.reset(), self.update_3d())),
                 button('Save picture', self.save_3d, primary=True), self.help_3d)
        page.box.addStretch(1)
        return page

    def _print_page(self):
        from pdf_export import PrintOptions
        page = Page('Print or save')
        self.print_options = PrintOptions({k: t.name for k, t in THEMES.items()})
        self.print_options.changed.connect(self.update_paper)
        self.scale_label = label('', 'soft')
        page.add(self.print_options, self.scale_label, button('Save PDF', self.export_pdf, primary=True),
                 label('A picture without paper around it, in the style of the plan:', 'soft'),
                 button('Save picture (PNG)', self.export_png, tip='Ctrl+E'))
        page.box.addStretch(1)
        return page

    def _look_page(self):
        page = Page('Look')
        grid, self.style_buttons, group = QGridLayout(), {}, QButtonGroup(self)
        grid.setSpacing(8)
        for i, (key, theme) in enumerate(THEMES.items()):
            b = button(theme.name, lambda k=key: self.set_style(k))
            b.setCheckable(True)
            b.setMinimumHeight(44)
            group.addButton(b)
            grid.addWidget(b, i // 2, i % 2)
            self.style_buttons[key] = b
        self.label_box = QComboBox()
        for key, text in LABEL_MODES.items():
            self.label_box.addItem(text, key)
        self.label_box.activated.connect(lambda i: self.set_label_mode(self.label_box.itemData(i)))
        self.units_box = QComboBox()
        self.units_box.addItems(['cm', 'm'])
        self.units_box.currentTextChanged.connect(self.set_units)

        def tick(action, text):
            c = QCheckBox(text)
            c.setToolTip(action.toolTip())
            c.setChecked(action.isChecked())
            c.clicked.connect(lambda _=False: action.trigger())
            action.toggled.connect(c.setChecked)
            return c
        self.op_slider = QSlider(Qt.Orientation.Horizontal)
        self.op_slider.setRange(0, 80)
        self.op_slider.setValue(self.scene.clear_pct)
        self.op_slider.setToolTip('How dark the grey zones are (0 hides them)')
        self.op_slider.valueChanged.connect(self.set_clear_opacity)
        self.op_label = label(f'{self.scene.clear_pct}%', 'soft')
        self.op_label.setMinimumWidth(38)
        zone = QHBoxLayout()
        zone.addWidget(self.op_slider, 1)
        zone.addWidget(self.op_label)
        page.add(label('Drawing style', 'soft'), grid, fields(('Text on furniture', self.label_box), ('Units', self.units_box)),
                 label('Realistic style', 'sub'), tick(self.a_textures, 'Wood grain and fabric'),
                 tick(self.a_light, 'Light from the windows'),
                 label('Floor material: click a room and choose it there.', 'soft'), label('Help lines', 'sub'),
                 tick(self.a_snap, 'Snap to grid, walls and rooms'), tick(self.a_clear, 'Show the free space furniture needs'), zone)
        page.box.addStretch(1)
        self.a_textures.setChecked(self.settings.value('realistic/textures', False, type=bool))
        self.a_light.setChecked(self.settings.value('realistic/window_light', False, type=bool))
        self.scene.realistic.textures = self.a_textures.isChecked()
        self.scene.realistic.window_light = self.a_light.isChecked()
        self.set_style(self.settings.value('style', 'classic'))
        return page

    # ----------------------------------------------------------- inspector
    def _build_inspector(self):
        """The panel for the chosen thing. It lies on top of the plan and is only there when something is chosen."""
        self.inspector = QFrame(self.stage)
        self.inspector.setObjectName('inspector')
        lay = QVBoxLayout(self.inspector)
        lay.setContentsMargins(0, 0, 0, 0)
        self.inspector_page = Page('', 14)
        self.inspector_page.heading.setStyleSheet('font-size: 17px')
        self.inspector_page.heading.setWordWrap(True)
        close = QToolButton()
        close.setObjectName('plain')
        close.setIcon(icon('Close', '#a5adba'))
        close.setIconSize(QSize(18, 18))
        close.setToolTip('Close')
        close.clicked.connect(self.close_inspector)
        self.inspector_page.head.addWidget(close, 0, Qt.AlignmentFlag.AlignTop)
        self.stack = QStackedWidget()
        self.multi_label = label()
        many = QWidget()
        ml = QVBoxLayout(many)
        ml.setContentsMargins(0, 0, 0, 0)
        ml.addWidget(self.multi_label)
        ml.addLayout(self._piece_buttons())
        for w in (QWidget(), self._furniture_page(), self._opening_page(), self._room_page(), many):
            self.stack.addWidget(w)
        self.inspector_page.add(self.stack)
        self.inspector_page.box.addStretch(1)
        lay.addWidget(self.inspector_page)
        self.inspector.hide()

    def close_inspector(self):
        """Puts the inspector away, until something is chosen again."""
        self.scene.clearSelection()
        self.inspect = False
        self.place_inspector()

    def _piece_buttons(self):
        """Turn, copy and delete."""
        lay = QHBoxLayout()
        lay.setSpacing(6)
        for name, angle, tip in (('TurnLeft', -90, 'Turn left (Shift+R)'), ('TurnRight', 90, 'Turn right (R)')):
            b = QToolButton()
            b.setIcon(icon(name))
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, a=angle: self.scene.rotate_selected(a))
            lay.addWidget(b)
        lay.addWidget(button('Copy', self.scene.duplicate_selected, tip='Ctrl+D'), 1)
        lay.addWidget(button('Delete', self.scene.delete_selected, tip='Del'), 1)
        return lay

    def place_inspector(self, *_, settle=True):
        """Shows the inspector beside what is chosen. While the mouse is down it waits, so nothing jumps under it."""
        if self.stage.currentWidget() is self.view and QApplication.mouseButtons() != Qt.MouseButton.NoButton and settle:
            return
        on = self.inspect and self.stage.currentWidget() in (self.view, self.view3d)
        self.view.covered = INSPECTOR_WIDTH + 24 if on else 0
        if on:
            shown = self.stack.currentWidget().layout()             # only the page that is shown decides the height
            shown.activate()
            self.stack.setFixedHeight(max(shown.totalHeightForWidth(INSPECTOR_WIDTH - 30), shown.totalSizeHint().height()))
            inner = self.inspector_page.widget()
            inner.layout().activate()
            h = min(inner.layout().totalHeightForWidth(INSPECTOR_WIDTH - 4) + 6, self.stage.height() - 24)
            self.inspector.setGeometry(self.stage.width() - INSPECTOR_WIDTH - 12, 12, INSPECTOR_WIDTH, h)
            self.inspector.raise_()
        self.inspector.setVisible(on)
        if on and settle and self.stage.currentWidget() is self.view:
            picked = [i for i in self.scene.selectedItems() if not isinstance(i, RoomItem)]
            if picked:
                self.view.uncover(picked[0].sceneBoundingRect())

    def _furniture_page(self):
        w = QWidget()
        fl = QVBoxLayout(w)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.setSpacing(9)
        self.f_name = QLineEdit()
        self.f_cat = QComboBox()
        for k, (text, _) in CATEGORIES.items():
            self.f_cat.addItem(text, k)
        self.f_w, self.f_d = LenSpin(5, 2000), LenSpin(5, 2000)
        self.f_x, self.f_y = LenSpin(-50000, 50000), LenSpin(-50000, 50000)
        self.f_rot = QDoubleSpinBox()
        self.f_rot.setRange(0, 359.9)
        self.f_rot.setDecimals(1)
        self.f_rot.setWrapping(True)
        self.f_rot.setSingleStep(15)
        self.f_rot.setSuffix('°')
        self.f_rot.setKeyboardTracking(False)
        self.f_color = QPushButton()
        self.f_color.setToolTip('Choose any colour')
        self.f_front, self.f_side, self.f_around = LenSpin(0, 500, 0), LenSpin(0, 500, 0), LenSpin(0, 500, 0)
        self.f_front.setToolTip('Free space kept in front of the item (the grey zone)')
        self.f_side.setToolTip('Free space kept beside the item (for a bed: on at least one side)')
        self.f_around.setToolTip('Free space kept on all four sides of a free-standing item')
        self.f_reset = QPushButton('Back to the usual free space')
        self.f_lock = QCheckBox('Locked in place')
        self.f_lock.setToolTip('Auto-arrange leaves it where it is, and it cannot be dragged')
        self.f_status = label()
        self.f_status.setStyleSheet(f'color:{BAD}')
        fl.addWidget(self.f_status)
        fl.addLayout(fields(('Width', self.f_w), ('Depth', self.f_d), ('Turned', self.f_rot), ('Colour', self.f_color)))
        sw = QHBoxLayout()
        sw.setSpacing(4)
        for name, hexcol in SWATCHES.items():
            b = QToolButton()
            b.setFixedSize(22, 22)
            b.setToolTip(name)
            b.setAccessibleName(name)
            b.setStyleSheet(f'background:{hexcol}; border:1px solid #5a606c; border-radius:11px; padding:0')
            b.clicked.connect(lambda _=False, c=hexcol: self.set_prop('color', c))
            sw.addWidget(b)
        sw.addStretch(1)
        fl.addLayout(sw)
        fl.addWidget(self.f_lock)
        fl.addLayout(self._piece_buttons())
        self.b_more = QPushButton('Name, exact place, free space')
        self.b_more.setCheckable(True)
        self.b_more.setChecked(self.settings.value('inspector/more', False, type=bool))
        more = QWidget()
        ml = QVBoxLayout(more)
        ml.setContentsMargins(0, 0, 0, 0)
        ml.addLayout(fields(('Name', self.f_name), ('Kind', self.f_cat), ('Middle, from the left', self.f_x),
                            ('Middle, from the top', self.f_y), ('Free in front', self.f_front), ('Free at the sides', self.f_side),
                            ('Free all around', self.f_around)))
        ml.addWidget(self.f_reset)
        more.setVisible(self.b_more.isChecked())
        self.b_more.toggled.connect(lambda v: (more.setVisible(v), self.settings.setValue('inspector/more', v),
                                               self.place_inspector()))
        fl.addWidget(self.b_more)
        fl.addWidget(more)

        self.f_name.editingFinished.connect(lambda: self.set_prop('name', self.f_name.text()))
        self.f_cat.currentIndexChanged.connect(lambda: self.set_prop('cat', self.f_cat.currentData()))
        self.f_w.valueChanged.connect(lambda: self.set_prop('size', None))
        self.f_d.valueChanged.connect(lambda: self.set_prop('size', None))
        self.f_x.valueChanged.connect(lambda: self.set_prop('pos', None))
        self.f_y.valueChanged.connect(lambda: self.set_prop('pos', None))
        self.f_rot.valueChanged.connect(lambda v: self.set_prop('rot', v))
        self.f_lock.toggled.connect(lambda v: self.set_prop('locked', v))
        self.f_color.clicked.connect(self.pick_color)
        self.f_front.valueChanged.connect(lambda: self.set_prop('clear_front', None))
        self.f_side.valueChanged.connect(lambda: self.set_prop('clear_side', None))
        self.f_around.valueChanged.connect(lambda: self.set_prop('clear_around', None))
        self.f_reset.clicked.connect(lambda: self.set_prop('clear_reset', None))
        return w

    def _opening_page(self):
        w = QWidget()
        fl = QVBoxLayout(w)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.setSpacing(9)
        self.o_kind, self.o_hinge, self.o_swing = QComboBox(), QComboBox(), QComboBox()
        for text, key in (('Door', 'door'), ('Open doorway', 'doorway'), ('Window', 'window'), ('Power outlet', 'outlet')):
            self.o_kind.addItem(text, key)
        self.o_width = LenSpin(5, 600, 90)
        self.o_hinge.addItem('Left', 'left')
        self.o_hinge.addItem('Right', 'right')
        self.o_swing.addItem('Into this room', 'in')
        self.o_swing.addItem('Out of this room', 'out')
        self.o_info = label('', 'soft')
        fl.addLayout(fields(('Type', self.o_kind), ('Width', self.o_width), ('Hinges', self.o_hinge), ('Opens', self.o_swing)))
        fl.addWidget(self.o_info)
        fl.addWidget(button('Delete', self.scene.delete_selected, tip='Del'))
        self.o_kind.currentIndexChanged.connect(lambda: self.set_oprop('kind', self.o_kind.currentData()))
        self.o_width.valueChanged.connect(lambda: self.set_oprop('width', self.o_width.cm()))
        self.o_hinge.currentIndexChanged.connect(lambda: self.set_oprop('hinge', self.o_hinge.currentData()))
        self.o_swing.currentIndexChanged.connect(lambda: self.set_oprop('swing', self.o_swing.currentData()))
        return w

    def _room_page(self):
        w = QWidget()
        fl = QVBoxLayout(w)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.setSpacing(9)
        self.r_name, self.r_type, self.r_floor, self.r_material = QLineEdit(), QComboBox(), QComboBox(), QComboBox()
        self.r_type.addItems(list(ROOM_TYPES.keys()))
        self.r_floor.setToolTip('Move this room (with its furniture) to another floor')
        for k, text in FLOOR_MATERIALS.items():
            self.r_material.addItem(text, k)
        self.r_material.setToolTip('Shown in the Realistic style and in 3D')
        self.r_dims = QCheckBox('Show wall lengths')
        self.r_dims.setToolTip('Draw the length of every wall of this room next to it')
        self.r_info = label('', 'soft')
        fl.addLayout(fields(('Name', self.r_name, True), ('Room type', self.r_type, True),
                            ('Floor material', self.r_material, True), ('On floor', self.r_floor, True)))
        fl.addWidget(self.r_dims)
        fl.addWidget(self.r_info)
        fl.addLayout(row(button('Change shape', self.edit_room), button('Work on it', self.focus_target)))
        self.r_name.editingFinished.connect(lambda: self.set_rprop('name', self.r_name.text().strip() or 'Room'))
        self.r_type.currentTextChanged.connect(lambda t: self.set_rprop('rtype', t))
        self.r_dims.toggled.connect(lambda v: self.set_rprop('show_dims', v))
        self.r_material.currentIndexChanged.connect(lambda: self.set_rprop('material', self.r_material.currentData()))
        self.r_floor.currentIndexChanged.connect(lambda i: self.move_room_to_floor(i))
        return w

    # ------------------------------------------------------- inspector sync
    def current_room_for_inspector(self):
        sel = self.scene.selectedItems()
        rooms = [i for i in sel if isinstance(i, RoomItem)]
        if rooms:
            return rooms[0]
        if not sel and self.scene.focus is not None and self.tool == 'Rooms':
            return self.scene.focus
        return None

    def refresh_inspector(self):
        try:
            sel = self.scene.selectedItems()
        except RuntimeError:
            return
        self._prop_pushed = False
        self._sync = True
        furn = [i for i in sel if isinstance(i, FurnitureItem)]
        ops = [i for i in sel if isinstance(i, OpeningItem)]
        room = self.current_room_for_inspector()
        if len(sel) > 1:
            self.inspector_page.heading.setText(f'{len(sel)} things chosen')
            self.multi_label.setText('The arrow keys move them 5 cm, or 1 cm with Shift.')
            self.stack.setCurrentIndex(4)
        elif furn:
            f = furn[0]
            self.inspector_page.heading.setText(f.name)
            self.f_name.setText(f.name)
            self.f_cat.setCurrentIndex(max(0, self.f_cat.findData(f.cat)))
            self.f_w.set_cm(f.w)
            self.f_d.set_cm(f.d)
            self.f_x.set_cm(f.x())
            self.f_y.set_cm(f.y())
            self.f_rot.setValue(f.rotation() % 360)
            self.f_color.setStyleSheet(f'background:{f.color}; border-radius:7px; min-height:20px')
            self.f_lock.setChecked(f.locked)
            self.f_front.set_cm(f.eff('front'))
            self.f_side.set_cm(f.eff('side'))
            self.f_around.set_cm(f.eff('around'))
            show_field(self.f_around, f.eff('around') > 0)
            self.f_front.setEnabled(f.cat != 'rug')
            self.f_side.setEnabled(f.cat != 'rug')
            self.f_reset.setEnabled(f.has_clear_override())
            self.f_status.setText('⚠ ' + '\n⚠ '.join(f.reasons) if f.reasons else '')
            self.f_status.setVisible(bool(f.reasons))
            self.stack.setCurrentIndex(1)
        elif ops:
            o = ops[0]
            self.inspector_page.heading.setText(self.o_kind.itemText(self.o_kind.findData(o.kind)))
            self.o_kind.setCurrentIndex(self.o_kind.findData(o.kind))
            self.o_width.set_cm(o.width)
            self.o_hinge.setCurrentIndex(self.o_hinge.findData(o.hinge))
            self.o_swing.setCurrentIndex(self.o_swing.findData(o.swing))
            show_field(self.o_hinge, o.kind == 'door')
            show_field(self.o_swing, o.kind == 'door')
            if o.kind == 'outlet':
                self.o_info.setText(f'On a wall of "{o.room.name}". Width = the keep-clear zone: furniture '
                                    'standing in the orange strip turns red and auto-arrange avoids it.'
                                    '\nDrag it to move it along the walls.')
            else:
                lk = o.link()
                other = self.scene.room_by_id(lk[0]).name if lk else None
                self.o_info.setText(f'On a wall of "{o.room.name}".' +
                                    (f' Connects to "{other}".' if other else ' Exterior wall.') +
                                    '\nDrag it along the walls to move it.' +
                                    (' H and S change hinges and direction.' if o.kind == 'door' else ''))
            self.stack.setCurrentIndex(2)
        elif room is not None:
            self.inspector_page.heading.setText(room.name)
            self.r_name.setText(room.name)
            self.r_type.setCurrentText(room.rtype)
            self.r_dims.setChecked(room.show_dims)
            self.r_material.setCurrentIndex(max(0, self.r_material.findData(room.material)))
            self.r_floor.clear()
            self.r_floor.addItems(self.scene.levels)
            self.r_floor.setCurrentIndex(room.level)
            show_field(self.r_floor, len(self.scene.levels) > 1)
            n = sum(1 for f in self.scene.furn if f.room_id == room.rid)
            self.r_info.setText(f'Floor area {UNITS.area(room.area())} · {len(room.sides)} walls · '
                                f'{n} furniture item(s)')
            self.stack.setCurrentIndex(3)
        else:
            self.stack.setCurrentIndex(0)
        # In the other tools a room is chosen to put things in, so its settings would only be in the way
        self.inspect = bool(furn or ops) or room is not None and self.tool in ('Rooms', 'Look')
        self._sync = False
        self.b_whole.setVisible(self.scene.focus is not None)
        self.b_floor.setVisible(self.scene.focus is None)
        self.update_target_label()
        self.place_inspector()
        if self.view3d is not None and self.stage.currentWidget() is self.view3d:
            self.view3d.selected = furn[0].uid if len(furn) == 1 else None
            self.view3d.update()

    def update_target_label(self):
        r = self.target_room()
        for box in self.pickers:
            box.blockSignals(True)
            box.clear()
            for q in self.scene.active_rooms():
                box.addItem(q.name, q.rid)
            box.setPlaceholderText('Choose a room' if self.scene.active_rooms() else 'No rooms yet')
            box.setCurrentIndex(box.findData(r.rid) if r else -1)
            box.blockSignals(False)
        if r is None:
            self.arr_target.setText('Choose the room to arrange.')
        else:
            n = sum(1 for f in self.scene.furn if f.room_id == r.rid)
            locked = sum(1 for f in self.scene.furn if f.room_id == r.rid and f.locked)
            self.arr_target.setText((f'{n} piece{"" if n == 1 else "s"} of furniture' if n else 'No furniture in it yet')
                                    + (f', {locked} locked' if locked else ''))

    def pick_room(self, rid):
        """A room was chosen in one of the boxes."""
        r = self.scene.room_by_id(rid)
        if r is None:
            return
        for i in range(self.room_list.count()):
            if self.room_list.item(i).data(Qt.ItemDataRole.UserRole) == rid:
                self.room_list.setCurrentRow(i)
        if self.scene.focus is not None:
            self.focus_room(r)
        else:
            self.scene.clearSelection()
            r.setSelected(True)

    def _prop_undo(self):
        if not self._prop_pushed:
            self.push_undo()
            self._prop_pushed = True

    def set_prop(self, key, value):
        if self._sync:
            return
        furn = self.scene.selected_furniture()
        if len(furn) != 1:
            return
        f = furn[0]
        self._prop_undo()
        if key == 'name':
            f.name = value or 'Item'
        elif key == 'cat':
            if value != f.cat:
                f.cat = value
                f.reset_clear()
                f.color = cat_color(value)
                f.setZValue(8 if value == 'rug' else 10)
        elif key == 'size':
            f.set_size(self.f_w.cm(), self.f_d.cm())
        elif key == 'pos':
            f.setPos(self.f_x.cm(), self.f_y.cm())
            r = self.scene.room_at(f.x(), f.y())
            if r:
                f.room_id = r.rid
        elif key == 'rot':
            f.setRotation(value)
        elif key == 'locked':
            f.set_locked(value)
        elif key == 'color':
            f.color = value
        elif key == 'clear_reset':
            f.reset_clear()
        elif key.startswith('clear_'):
            name = key[6:]
            f.set_clear(name, {'front': self.f_front, 'side': self.f_side, 'around': self.f_around}[name].cm())
        f.update_tooltip()
        f.update()
        self.scene.update_collisions()
        self.refresh_inspector()
        self._prop_pushed = True

    def set_oprop(self, key, value):
        if self._sync:
            return
        ops = [i for i in self.scene.selectedItems() if isinstance(i, OpeningItem)]
        if len(ops) != 1:
            return
        o = ops[0]
        self._prop_undo()
        o.prepareGeometryChange()
        setattr(o, key, value)
        if key == 'kind':
            if value == 'outlet' and o.width > 40:
                o.width = 20.0
            elif value != 'outlet' and o.width < 40:
                o.width = 90.0
        self.scene.openings_changed()
        self.refresh_inspector()
        self._prop_pushed = True

    def set_rprop(self, key, value):
        if self._sync:
            return
        r = self.current_room_for_inspector()
        if r is None:
            return
        self._prop_undo()
        setattr(r, key, value)
        r.update()
        r.label.refresh()
        self.scene.update()
        self.refresh_rooms()
        self.update_target_label()
        self._prop_pushed = True

    def move_room_to_floor(self, level):
        """Moves the inspected room, its openings and furniture to another floor."""
        if self._sync or level < 0:
            return
        r = self.current_room_for_inspector()
        if r is None or level == r.level:
            return
        self.push_undo()
        r.level = level
        self.scene.set_focus(None)
        self.scene.apply_level_visibility()
        self.scene.set_level(level)
        self.refresh_floor_tabs()
        self.on_modified()
        self.overview()

    def pick_color(self):
        furn = self.scene.selected_furniture()
        if len(furn) != 1:
            return
        c = QColorDialog.getColor(QColor(furn[0].color), self, 'Furniture colour')
        if c.isValid():
            self.push_undo()
            furn[0].color = c.name()
            furn[0].update()
            self.refresh_inspector()

    # --------------------------------------------------------- undo / redo
    def push_undo(self):
        self.dirty = True
        self.undo_stack.append(self.scene.to_dict())
        if len(self.undo_stack) > 150:
            self.undo_stack.pop(0)
        self.redo_stack.clear()

    def _restore(self, data):
        focus = self.scene.focus.rid if self.scene.focus else None
        self.close_editor(False)
        self.scene.load_dict(data)
        if focus is not None and self.scene.room_by_id(focus):
            self.scene.set_focus(self.scene.room_by_id(focus))
        self.on_modified()
        self.refresh_inspector()

    def undo(self):
        if self.undo_stack:
            self.redo_stack.append(self.scene.to_dict())
            self._restore(self.undo_stack.pop())
            self.dirty = True

    def redo(self):
        if self.redo_stack:
            self.undo_stack.append(self.scene.to_dict())
            self._restore(self.redo_stack.pop())
            self.dirty = True

    def on_modified(self):
        self.refresh_floor_tabs()
        self.refresh_rooms()
        if not self._sync:
            self.refresh_inspector()
        self.refresh_stage()

    # --------------------------------------------------------------- rooms
    def refresh_rooms(self):
        cur = self.room_list.currentItem()
        cur_id = cur.data(Qt.ItemDataRole.UserRole) if cur else None
        self.room_list.blockSignals(True)
        self.room_list.clear()
        for r in self.scene.active_rooms():
            extra = '' if r.rtype == r.name else f'  ({r.rtype})'
            it = QListWidgetItem(f'{r.name}{extra}  ·  {UNITS.area(r.area())}')
            it.setData(Qt.ItemDataRole.UserRole, r.rid)
            self.room_list.addItem(it)
            if r.rid == cur_id:
                self.room_list.setCurrentItem(it)
        self.room_list.blockSignals(False)

    def room_list_clicked(self, it):
        r = self.scene.room_by_id(it.data(Qt.ItemDataRole.UserRole))
        if r is None:
            return
        if self.scene.focus is not None:
            self.focus_room(r)
        else:
            self.scene.clearSelection()
            r.setSelected(True)

    def target_room(self):
        if self.scene.focus is not None:
            return self.scene.focus
        try:
            sel = self.scene.selectedItems()
        except RuntimeError:
            sel = []
        for i in sel:
            if isinstance(i, RoomItem):
                return i
        for i in sel:
            if isinstance(i, FurnitureItem):
                return self.scene.room_by_id(i.room_id)
            if isinstance(i, OpeningItem):
                return i.room
        cur = self.room_list.currentItem()
        if cur:
            return self.scene.room_by_id(cur.data(Qt.ItemDataRole.UserRole))
        rooms = self.scene.active_rooms()
        if len(rooms) == 1:
            return rooms[0]
        return None

    def new_room(self):
        """Opens the room editor for a new room."""
        self._open_editor('new', f'Room {len(self.scene.rooms) + 1}', 'Bedroom')

    def edit_room(self):
        """Opens the room editor with the shape of the chosen room."""
        r = self.target_room()
        if r is None:
            self.info('Choose a room first.')
            return
        self._open_editor(r, r.name, r.rtype, r.sides, f'Change {r.name}')

    def _open_editor(self, what, *start):
        if self.view.measuring:
            self.toggle_measure(False)
        self.set_tool('Rooms')
        self._editing = what
        self.editor.open(*start)
        self.pages.setCurrentWidget(self.editor)
        self.stage.setCurrentWidget(self.room_preview)
        self.place_inspector()
        self.editor.name.setFocus()
        self.editor.name.selectAll()

    def close_editor(self, ok):
        """Leaves the room editor, with or without keeping the changes."""
        what, self._editing = self._editing, None
        if what is None or ok and self.editor.preview.poly is None:
            self._editing = what
            return
        d = self.editor.result_data()
        self.pages.setCurrentWidget(self.tool_pages[self.tool])
        self.stage.setCurrentWidget(self.view)
        if ok and what == 'new':
            self.push_undo()
            r = self.scene.add_room(d['name'], d['rtype'], d['sides'])
            self.scene.clearSelection()
            self.scene.set_focus(None)
            r.setSelected(True)
            self.on_modified()
            self.view.fit_rect(self.scene.floor_bounds())
        elif ok:
            self.push_undo()
            what.set_sides(d['sides'])
            what.name, what.rtype = d['name'], d['rtype']
            for o in self.scene.openings:
                if o.room is what:
                    o.edge = min(o.edge, len(what.sides) - 1)
            what.label.refresh()
            self.scene.refresh_geometry()
            self.scene.update_collisions()
            self.on_modified()
        self.refresh_inspector()

    def delete_room(self):
        r = self.target_room()
        if r is None:
            return
        n = sum(1 for f in self.scene.furn if f.room_id == r.rid)
        if QMessageBox.question(self, 'Delete room',
                                f'Delete "{r.name}" and its {n} furniture item(s)?') != \
                QMessageBox.StandardButton.Yes:
            return
        self.push_undo()
        self.scene.remove_room(r)
        self.on_modified()

    def add_opening(self, kind):
        r = self.target_room()
        if r is None:
            self.info('Select or focus a room first.')
            return
        self.push_undo()
        o = self.scene.add_opening(r, kind)
        self.scene.clearSelection()
        o.setSelected(True)

    def focus_room(self, r):
        if r is None:
            return
        self.scene.set_focus(r)
        self.refresh_inspector()
        self.view.fit_rect(self.scene.room_bounds(r))         # beside the inspector
        self.refresh_stage()

    def focus_target(self):
        self.focus_room(self.target_room())

    def overview(self):
        self.scene.set_focus(None)
        self.refresh_inspector()
        self.view.fit_rect(self.scene.floor_bounds())
        self.refresh_stage()

    # ----------------------------------------------------------- furniture
    def drop_point(self, room):
        c = polygon_centroid(room.global_poly())
        k = sum(1 for f in self.scene.furn if f.room_id == room.rid) % 6
        return c[0] + k * 15, c[1] + k * 15

    def drop_furniture(self, d, x, y):
        """Furniture was dragged from the library onto the plan."""
        r = self.scene.room_at(x, y)
        if r is None or r not in self.scene.active_rooms():
            self.info('Drop it inside a room.')
            return
        self._add_item(d['name'], d['cat'], d['w'], d['d'], (r, x, y))

    def add_custom(self):
        self._add_item(self.c_name.text().strip() or 'Item', self.c_cat.currentData(), self.c_w.cm(), self.c_d.cm())

    def _add_item(self, name, cat, w, d, at=None):
        r, x, y = at or (self.target_room(), 0, 0)
        if r is None:
            self.info('Choose a room first.')
            return
        self.push_undo()
        if at is None:
            x, y = self.drop_point(r)
        f = self.scene.add_furniture(dict(room=r.rid, name=name, cat=cat, w=w, d=d, x=x, y=y, rot=0))
        self.scene.clearSelection()
        f.setSelected(True)
        self.on_modified()

    # ------------------------------------------------------------ arrange
    def run_arrange(self, layouts):
        if self.worker is not None:
            return
        r = self.target_room()
        if r is None:
            self.set_tool('Arrange')
            self.info('Choose a room first.')
            return
        furn = [f for f in self.scene.furn if f.room_id == r.rid]
        if not furn:
            self.info(f'"{r.name}" has no furniture yet. Add some first.')
            return
        specs = [Spec(f.uid, f.name, f.cat, f.w, f.d, (f.x(), f.y(), f.rotation()) if f.locked else None,
                      f.front, f.side, f.around) for f in furn]
        ops = self.scene.openings_for(r)
        if self.tool != 'Arrange':
            self.set_tool('Arrange')
        self._arr_room = r
        self._arr_layouts = layouts
        self.layout_results = []
        self.clear_thumbs()
        self.msgs.clear()
        self.msg('Working…')
        self.thumb_area.setVisible(layouts)
        self.thumb_hint.setVisible(not layouts)
        seeds = list(range(0, 14)) if layouts else [0]
        self.worker = ArrangeWorker(r.global_poly(), ops, specs, r.rtype, seeds,
                                    1.6 if layouts else 4.0, want=6 if layouts else 1,
                                    any_angle=self.any_angle.isChecked())
        self.worker.produced.connect(self.on_arrange_result)
        self.worker.finished.connect(self.on_arrange_done)
        self.b_arrange.setEnabled(False)
        self.b_layouts.setEnabled(False)
        self.statusBar().showMessage(f'Arranging "{r.name}"…')
        QApplication.setOverrideCursor(Qt.CursorShape.BusyCursor)
        self.worker.start()

    def on_arrange_result(self, res):
        if isinstance(res, Exception):
            self.msg(f'Error while arranging:\n{res}', 'error')
            return
        if not self._arr_layouts:
            self.apply_result(self._arr_room, res)
            return
        self.layout_results.append(res)
        self.add_thumb(len(self.layout_results) - 1, res)

    def on_arrange_done(self):
        QApplication.restoreOverrideCursor()
        self.worker.deleteLater()
        self.worker = None
        self.b_arrange.setEnabled(True)
        self.b_layouts.setEnabled(True)
        self.statusBar().showMessage(HINT, 0)
        if self._arr_layouts:
            self.msgs.clear()
            n = len(self.layout_results)
            if n:
                self.msg(f'{n} different layout(s) found. Click one to use it.', 'info')
                if any(r.unplaced for r in self.layout_results):
                    self.msg('Some layouts could not fit every item (see the tooltips).', 'warn')
            else:
                self.msg('No layout found.', 'warn')

    def clear_thumbs(self):
        while self.thumb_grid.count():
            w = self.thumb_grid.takeAt(0).widget()
            if w:
                w.deleteLater()

    def _items_for_render(self, room, res):
        out = []
        for f in self.scene.furn:
            if f.room_id != room.rid:
                continue
            if f.uid in res.placements:
                cx, cy, rot = res.placements[f.uid]
            elif f.locked:
                cx, cy, rot = f.x(), f.y(), f.rotation()
            else:
                continue
            out.append((Piece(f.name, f.cat, f.w, f.d, f.color, f.uid), cx, cy, rot))
        return out

    def add_thumb(self, idx, res):
        room = self._arr_room
        pm = render_layout(room.global_poly(), room.rtype, self.scene.keepouts_for(room), self._items_for_render(room, res))
        b = QToolButton()
        b.setIcon(QIcon(pm))
        b.setIconSize(QSize(116, 116))
        b.setCheckable(True)
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        good = res.quality == 'comfortable' and not res.unplaced
        b.setText(f'Layout {idx + 1}' + ('' if good else '  ⚠'))
        self.thumb_group.addButton(b)
        tip = '\n'.join([res.quality.capitalize()] + res.info + ['⚠ ' + w for w in res.warnings])
        b.setToolTip(tip)
        b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        b.clicked.connect(lambda _=False, r=res: self.apply_result(self._arr_room, r))
        self.thumb_grid.addWidget(b, idx // 2, idx % 2)

    def apply_result(self, room, res):
        self.push_undo()
        targets = {}
        b = self.scene.room_bounds(room)
        park_y = b.top()
        for f in self.scene.furn:
            if f.room_id != room.rid or f.locked:
                continue
            if f.uid in res.placements:
                targets[f] = res.placements[f.uid]
            elif f.uid in res.unplaced:
                targets[f] = (b.right() + EXT_WALL + 40 + max(f.w, f.d) / 2, park_y + f.d / 2, 0)
                park_y += f.d + 20
        self.animate(targets)
        self.msgs.clear()
        for s in res.info:
            self.msg(s, 'info')
        for s in res.warnings:
            self.msg(s, 'warn')
        if res.unplaced:
            self.msg('Items that did not fit are parked to the right of the room (shown in red).', 'warn')

    def animate(self, targets):
        if self.anim is not None:
            self.anim.stop()
        starts = {f: (f.x(), f.y(), f.rotation()) for f in targets}
        anim = QVariantAnimation(self)
        anim.setDuration(450)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        def step(v):
            for f, (x, y, r) in targets.items():
                sx, sy, sr = starts[f]
                dr = ((r - sr + 180) % 360) - 180
                f.setPos(sx + (x - sx) * v, sy + (y - sy) * v)
                f.setRotation((sr + dr * v) % 360)

        def done():
            step(1.0)
            self.scene.update_collisions()
            self.refresh_inspector()

        anim.valueChanged.connect(step)
        anim.finished.connect(done)
        self.anim = anim
        anim.start()

    # ------------------------------------------------------------ messages
    def msg(self, text, kind='info'):
        icon = {'info': '✓', 'warn': '⚠', 'error': '✖'}[kind]
        it = QListWidgetItem(f'{icon}  {text}')
        it.setForeground(QColor({'info': '#9fd6a9', 'warn': '#f5c451', 'error': BAD}[kind]))
        self.msgs.addItem(it)

    def info(self, text):
        self.toast.say(text)

    # --------------------------------------------------------------- view
    def toggle_clear(self, on):
        self.scene.set_show_clear(on)

    def set_clear_opacity(self, v):
        self.scene.clear_pct = v
        self.op_label.setText(f'{v}%')
        if not self.a_clear.isChecked():
            self.a_clear.setChecked(True)
            self.scene.set_show_clear(True)
        self.scene.update()

    def toggle_snap(self, on):
        self.scene.snap_grid = self.scene.snap_walls = self.scene.snap_rooms = on

    def set_units(self, text):
        UNITS.m = (text == 'm')
        for sp in self.findChildren(LenSpin):
            sp.apply_units()
        self.fill_library()
        for f in self.scene.furn:
            f.update_tooltip()
        self.scene.update()
        self.refresh_rooms()
        self.refresh_inspector()
        self.room_preview.update()

    def show_help(self):
        QMessageBox.information(self, 'Shortcuts', (
            'Mouse\n'
            '  Drag: move furniture / rooms (rooms move in the floor overview)\n'
            '  Double-click a room: work on it alone\n'
            '  Drag furniture from the library onto the plan, or click it to add it\n'
            '  Scroll: zoom      Middle-drag or Alt+drag: pan\n'
            '  Drag a door, window or outlet: slide it along the walls\n\n'
            'Keys (canvas focused)\n'
            '  R / Shift+R: rotate 90°     E / Shift+E: rotate 15°\n'
            '  H / S: with a door selected, flip hinge side / swing in-out\n'
            '  Arrows: nudge 5 cm (Shift: 1 cm)\n'
            '  M: measure (drag; Shift = straight)     Ctrl+3: 3D preview\n'
            '  Del: delete     Ctrl+D: duplicate\n'
            '  Esc: floor overview\n'
            '  Ctrl+Z / Ctrl+Shift+Z: undo / redo\n'
            '  Ctrl+R: new room     Ctrl+L: suggest layouts     Ctrl+Shift+A: just arrange\n'
            '  Ctrl+E: save picture     Ctrl+P: print or save PDF\n\n'
            '3D view\n'
            '  Drag: turn     Scroll: zoom     Right-drag: move     Click furniture: choose it\n'
            '  Walking: drag to look, W A S D or arrow keys to walk'))

    # ---------------------------------------------------------- files
    def start_up(self):
        """Reopen the last plan; on the very first start open the default template."""
        last = self.settings.value('last_file', '')
        if last and os.path.exists(last) and self.open_file(last, quiet=True):
            return
        if DEFAULT_TEMPLATE in list_templates():
            self.open_template(DEFAULT_TEMPLATE, confirm=False)
        else:
            self.new_project(confirm=False)

    def maybe_save(self):
        """Ask to save unsaved changes. Returns False if the user cancels."""
        if not self.dirty:
            return True
        b = QMessageBox.question(self, 'Unsaved changes', 'Save your changes first?',
                                 QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard |
                                 QMessageBox.StandardButton.Cancel)
        if b == QMessageBox.StandardButton.Cancel:
            return False
        if b == QMessageBox.StandardButton.Save:
            return self.save_file()
        return True

    def closeEvent(self, e):
        if self.maybe_save():
            e.accept()
        else:
            e.ignore()

    def open_template(self, name, confirm=True):
        if confirm and not self.maybe_save():
            return
        with open(resource_path('templates', name + '.json'), encoding='utf-8') as fh:
            data = json.load(fh)
        self.close_editor(False)
        self.scene.load_dict(data)
        self.units_box.setCurrentText(data.get('units', 'cm'))
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.path = None                 # templates are read-only: Save asks for a new name
        self.dirty = False
        self._suggest = name
        self.setWindowTitle(f'{APP_NAME} – {name} (new, not saved yet)')
        self.show_name()
        self.on_modified()
        QTimer.singleShot(0, self.overview)

    def new_project(self, confirm=True):
        if confirm and not self.maybe_save():
            return
        self._suggest = 'My floor'
        self.close_editor(False)
        self.scene.load_dict({'rooms': [], 'openings': [], 'furniture': []})
        r = self.scene.add_room('Bedroom', 'Bedroom', [[400, 'R'], [350, 'R'], [400, 'R'], [350, 'R']], 0, 0)
        self.scene.add_opening(r, 'door', 2, 280, 90)
        self.scene.add_opening(r, 'window', 0, 140, 120)
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.path = None
        self.dirty = False
        self.setWindowTitle(APP_NAME)
        self.show_name()
        self.on_modified()
        QTimer.singleShot(0, self.overview)

    def save_file(self, ask=False):
        if ask or not self.path:
            start = self.path or os.path.join(plans_dir(), getattr(self, '_suggest', 'My floor') + '.json')
            path, _ = QFileDialog.getSaveFileName(self, 'Save floor plan', start, 'Room plans (*.json)')
            if not path:
                return False
            if not path.lower().endswith('.json'):
                path += '.json'
            self.path = path
        try:
            with open(self.path, 'w', encoding='utf-8') as fh:
                json.dump(self.scene.to_dict(), fh, indent=1)
        except OSError as ex:
            QMessageBox.warning(self, 'Save failed', str(ex))
            return False
        self.dirty = False
        self.show_name()
        self.settings.setValue('last_file', self.path)
        self.setWindowTitle(f'{APP_NAME} – {os.path.basename(self.path)}')
        self.toast.say(f'Saved {os.path.basename(self.path)}')
        return True

    def open_file(self, path=None, quiet=False):
        if not path:
            if not self.maybe_save():
                return False
            path, _ = QFileDialog.getOpenFileName(self, 'Open floor plan', plans_dir(), 'Room plans (*.json)')
            if not path:
                return False
        try:
            with open(path, encoding='utf-8') as fh:
                data = json.load(fh)
            self.close_editor(False)
            self.scene.load_dict(data)
            self.units_box.setCurrentText(data.get('units', 'cm'))
        except Exception as ex:
            if not quiet:
                QMessageBox.warning(self, 'Open failed', str(ex))
            return False
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.dirty = False
        self.settings.setValue('last_file', path)
        self.path = path
        self.dirty = False
        self.show_name()
        self.setWindowTitle(f'{APP_NAME} – {os.path.basename(path)}')
        self.on_modified()
        self.overview()
        return True

    def export_png(self):
        path, _ = QFileDialog.getSaveFileName(self, 'Save picture', self.plan_title() + '.png', 'PNG image (*.png)')
        if path:
            self.render_png(path)
            self.toast.say(f'Saved {os.path.basename(path)}')

    def render_png(self, path, scale=2.0):
        room = self.scene.focus
        rect = (self.scene.room_bounds(room) if room else self.scene.floor_bounds()).adjusted(-80, -80, 80, 80)
        img = QImage(int(rect.width() * scale), int(rect.height() * scale), QImage.Format.Format_ARGB32)
        img.fill(qcolor(self.scene.theme.bg))
        sel = self.scene.selectedItems()
        self.scene.clearSelection()
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.scene.render(p, QRectF(img.rect()), rect)
        p.end()
        for i in sel:
            i.setSelected(True)
        img.save(path)

    def load_example(self):
        self.push_undo()
        self.close_editor(False)
        self.scene.load_dict(example_floor())
        for r in self.scene.rooms:
            furn = [f for f in self.scene.furn if f.room_id == r.rid]
            specs = [Spec(f.uid, f.name, f.cat, f.w, f.d) for f in furn]
            res = Arranger(r.global_poly(), self.scene.openings_for(r), specs, r.rtype, time_limit=2.0).run()
            for f in furn:
                if f.uid in res.placements:
                    x, y, rot = res.placements[f.uid]
                    f.setPos(x, y)
                    f.setRotation(rot)
        self.scene.update_collisions()
        self.on_modified()
        self.overview()


def example_floor():
    rooms = [
        dict(id=1, name='Bedroom', type='Bedroom', sides=[[420, 'R'], [380, 'R'], [420, 'R'], [380, 'R']], x=0, y=0),
        dict(id=2, name='Office', type='Office', sides=[[300, 'R'], [380, 'R'], [300, 'R'], [380, 'R']], x=430, y=0),
        dict(id=3, name='Hallway', type='Hallway', sides=[[730, 'R'], [160, 'R'], [730, 'R'], [160, 'R']], x=0, y=390),
        dict(id=4, name='Living room', type='Living room',
             sides=[[730, 'R'], [300, 'R'], [250, 'L'], [160, 'R'], [480, 'R'], [460, 'R']], x=0, y=560),
        dict(id=5, name='Bathroom', type='Bathroom', sides=[[240, 'R'], [150, 'R'], [240, 'R'], [150, 'R']], x=490, y=870),
    ]
    openings = [
        dict(id=10, room=1, edge=2, offset=290, width=90, kind='door', hinge='left', swing='in'),
        dict(id=11, room=1, edge=0, offset=150, width=120, kind='window'),
        dict(id=12, room=2, edge=2, offset=190, width=90, kind='door', hinge='right', swing='in'),
        dict(id=13, room=2, edge=0, offset=90, width=120, kind='window'),
        dict(id=14, room=3, edge=3, offset=30, width=100, kind='door', hinge='right', swing='in'),
        dict(id=15, room=4, edge=0, offset=300, width=100, kind='doorway'),
        dict(id=16, room=4, edge=5, offset=120, width=180, kind='window'),
        dict(id=17, room=4, edge=4, offset=150, width=150, kind='window'),
        dict(id=18, room=5, edge=0, offset=20, width=80, kind='door', hinge='left', swing='in'),
        dict(id=19, room=1, edge=1, offset=100, width=20, kind='outlet'),
        dict(id=20, room=1, edge=3, offset=150, width=20, kind='outlet'),
        dict(id=21, room=1, edge=0, offset=330, width=20, kind='outlet'),
        dict(id=22, room=2, edge=1, offset=150, width=20, kind='outlet'),
        dict(id=23, room=4, edge=1, offset=150, width=20, kind='outlet'),
        dict(id=24, room=4, edge=5, offset=380, width=20, kind='outlet'),
    ]
    F = []

    def add(room, name, cat, w, d):
        F.append(dict(id=100 + len(F), room=room, name=name, cat=cat, w=w, d=d, x=0, y=0, rot=0))

    add(1, 'Double bed', 'bed', 160, 200)
    add(1, 'Nightstand', 'nightstand', 45, 40)
    add(1, 'Nightstand', 'nightstand', 45, 40)
    add(1, 'Wardrobe', 'wardrobe', 150, 60)
    add(1, 'Dresser', 'dresser', 100, 45)
    add(1, 'Rug', 'rug', 200, 140)
    add(2, 'Desk', 'desk', 160, 80)
    add(2, 'Office chair', 'chair', 55, 55)
    add(2, 'Bookshelf', 'bookshelf', 80, 30)
    add(2, 'Bookshelf', 'bookshelf', 80, 30)
    add(2, 'Armchair', 'armchair', 80, 85)
    add(3, 'Shoe rack', 'storage', 80, 30)
    add(3, 'Coat closet', 'wardrobe', 100, 50)
    add(4, 'Sofa', 'sofa', 220, 95)
    add(4, 'TV stand', 'tv', 160, 40)
    add(4, 'Coffee table', 'coffee_table', 110, 60)
    add(4, 'Rug', 'rug', 240, 170)
    add(4, 'Armchair', 'armchair', 80, 85)
    add(4, 'Dining table', 'dining_table', 160, 90)
    for _ in range(4):
        add(4, 'Dining chair', 'chair', 45, 50)
    add(4, 'Bookshelf', 'bookshelf', 120, 35)
    add(5, 'Shower', 'bath', 90, 90)
    add(5, 'Toilet', 'toilet', 40, 65)
    add(5, 'Sink', 'sink', 60, 45)
    return dict(version=2, units='cm', rooms=rooms, openings=openings, furniture=F)


def main():
    if '--selftest' in sys.argv:          # used by the build scripts to check the packaged app starts
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    if '--selftest' in sys.argv:
        apply_dark(app)
        win = MainWindow()
        tpl = list_templates()
        for n in tpl:
            win.open_template(n, confirm=False)
        r = win.scene.rooms[0]
        res = Arranger(r.global_poly(), win.scene.openings_for(r),
                       [Spec(1, 'Bed', 'bed', 140, 200), Spec(2, 'Desk', 'desk', 120, 60)], r.rtype).run()
        import pdf_export  # noqa: F401 - loaded lazily by the program; make sure it is bundled
        import gl_view
        win.set_tool('3D')
        faces, parts = len(win.model_3d(True).faces), len(win.view3d.scene.parts)
        win.view3d.image(300, 200)
        print(f'selftest ok: templates={tpl} arranged={len(res.placements)} 3d-faces={faces} parts={parts} '
              f'opengl={gl_view.available()}')
        sys.exit(0)
    app.setApplicationName(APP_NAME)
    apply_dark(app)
    win = MainWindow()
    # Always open on the main screen, never off-screen (e.g. on a monitor that is no longer connected).
    avail = app.primaryScreen().availableGeometry()
    win.resize(min(win.width(), avail.width() - 40), min(win.height(), avail.height() - 40))
    win.move(avail.center() - win.rect().center())
    win.show()
    if len(sys.argv) > 1 and os.path.exists(sys.argv[1]):
        win.open_file(sys.argv[1])         # e.g. double-clicking a plan file
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
