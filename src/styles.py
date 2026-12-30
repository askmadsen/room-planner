"""Drawing styles for Room Planner: colours, floors and furniture.

A *theme* decides how the whole plan looks: background, walls, floors, doors, windows, labels and
furniture. ``room_planner.py`` asks the current theme for every colour it draws, so adding a theme
only touches this file.

Furniture is drawn in a local coordinate system: the item's centre is (0, 0), its width runs along
x and its depth along y. The *back* of the item is at ``-d / 2`` (top) and the *front* at ``+d / 2``
(bottom); Qt applies the item's rotation afterwards.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPolygonF, QRadialGradient, QTransform)


@dataclass(frozen=True)
class Theme:
    """All colours and drawing modes of one style.

    Attributes:
        key: Identifier stored in the settings (``'classic'``, ``'realistic'``, ...).
        name: Name shown in the menu and the toolbar.
        bg: Canvas and export background.
        grid_minor: Colour of the 50 cm canvas grid lines.
        grid_major: Colour of the 1 m canvas grid lines.
        wall: Wall fill colour.
        floor: Plain floor colour (also used to fill door gaps in the wall).
        floor_line: Colour of the 50 cm floor grid, if the floor shows one.
        floor_kind: ``'grid'`` (plain with grid), ``'material'`` (wood and tiles) or ``'plain'``.
        window_fill: Window glass colour.
        window_line: Window frame colour.
        door_leaf: Colour of the door leaf.
        door_arc: Colour of the dashed swing arc.
        door_swing: Fill of the swing area (RGBA hex, e.g. ``'#4f9cf91e'``).
        label_bg: Background of the room name tag.
        label_fg: Room name colour.
        label_sub: Colour of the room type and area text.
        label_border: Border of the room name tag.
        dim_bg: Background of the wall-length labels.
        dim_fg: Text colour of the wall-length labels.
        overlay: Colour that dims the other rooms while one room is focused (RGBA hex).
        furniture: Furniture painter: ``'classic'``, ``'realistic'`` or ``'line'``.
        line_fg: Line colour for the ``'line'`` furniture painter and line-style outlets.
        line_fill: Fill colour for the ``'line'`` furniture painter.
    """

    key: str
    name: str
    bg: str
    grid_minor: str
    grid_major: str
    wall: str
    floor: str
    floor_line: str
    floor_kind: str
    window_fill: str
    window_line: str
    door_leaf: str
    door_arc: str
    door_swing: str
    label_bg: str
    label_fg: str
    label_sub: str
    label_border: str
    dim_bg: str
    dim_fg: str
    overlay: str
    furniture: str
    line_fg: str = '#000000'
    line_fill: str = '#ffffff'


THEMES: dict[str, Theme] = {
    'classic': Theme(
        key='classic', name='Classic', bg='#1b1d22', grid_minor='#21242a', grid_major='#292d35',
        wall='#4a5262', floor='#ece6da', floor_line='#e1d9c9', floor_kind='grid',
        window_fill='#a6d8f0', window_line='#5b8fb0', door_leaf='#353a45', door_arc='#8b909a',
        door_swing='#4f9cf91e', label_bg='#21242beb', label_fg='#e8ebf0', label_sub='#98a1ae',
        label_border='#555d6c', dim_bg='#1b1d22d7', dim_fg='#d7dbe2', overlay='#0e0f13a5',
        furniture='classic'),
    'realistic': Theme(
        key='realistic', name='Realistic', bg='#1b1d22', grid_minor='#21242a', grid_major='#292d35',
        wall='#3d4048', floor='#d9c3a0', floor_line='#cdb48d', floor_kind='material',
        window_fill='#bfe3f5', window_line='#6d9bb8', door_leaf='#6b4f37', door_arc='#9a8b7a',
        door_swing='#ffffff00', label_bg='#21242beb', label_fg='#e8ebf0', label_sub='#98a1ae',
        label_border='#555d6c', dim_bg='#1b1d22d7', dim_fg='#d7dbe2', overlay='#0e0f13a5',
        furniture='realistic'),
    'blueprint': Theme(
        key='blueprint', name='Blueprint', bg='#163a6b', grid_minor='#1b4277', grid_major='#22508f',
        wall='#e8f0ff', floor='#1d4a85', floor_line='#24548f', floor_kind='grid',
        window_fill='#1d4a85', window_line='#e8f0ff', door_leaf='#e8f0ff', door_arc='#a9c2e6',
        door_swing='#ffffff00', label_bg='#163a6bf0', label_fg='#ffffff', label_sub='#a9c2e6',
        label_border='#a9c2e6', dim_bg='#163a6be6', dim_fg='#e8f0ff', overlay='#0b1f3bb0',
        furniture='line', line_fg='#e8f0ff', line_fill='#1d4a85'),
    'print': Theme(
        key='print', name='Print', bg='#ffffff', grid_minor='#f4f4f4', grid_major='#e9e9e9',
        wall='#2b2b2b', floor='#ffffff', floor_line='#ffffff', floor_kind='plain',
        window_fill='#ffffff', window_line='#2b2b2b', door_leaf='#2b2b2b', door_arc='#8a8a8a',
        door_swing='#ffffff00', label_bg='#fffffff0', label_fg='#111111', label_sub='#666666',
        label_border='#2b2b2b', dim_bg='#ffffffe6', dim_fg='#222222', overlay='#ffffffb0',
        furniture='line', line_fg='#2b2b2b', line_fill='#ffffff'),
}
"""Available themes, in menu order."""

LABEL_MODES: dict[str, str] = {'full': 'Name and size', 'name': 'Name only', 'none': 'No labels'}
"""How much text is written on furniture: key -> menu text."""

TILED_ROOMS = ('Bathroom', 'Kitchen')
"""Room types that get tiles instead of wood when a room's floor material is 'auto'."""

FLOOR_MATERIALS: dict[str, str] = {
    'auto': 'Automatic (by room type)',
    'oak': 'Oak planks',
    'walnut': 'Dark wood planks',
    'chevron': 'Chevron parquet',
    'tiles': 'Light tiles',
    'slate': 'Dark slate tiles',
    'carpet': 'Carpet',
    'concrete': 'Polished concrete',
}
"""Floor materials a room can have in the realistic style: key -> inspector text."""

SWATCHES: dict[str, str] = {
    'Oak': '#c49a6c', 'Walnut': '#6b4a33', 'White': '#eceae4', 'Charcoal': '#3a3b3f',
    'Grey linen': '#9a9b98', 'Navy': '#33507a', 'Sage': '#8aa483', 'Terracotta': '#c0704f',
    'Mustard': '#d0a63f', 'Blush': '#d9a5a0',
}
"""Colour presets offered in the furniture inspector (name -> hex)."""


@dataclass
class RealisticOptions:
    """Switches for the realistic style (View → Realistic options).

    Attributes:
        textures: Draw generated wood grain, fabric weave and stone textures.
        window_light: Let shadows fall away from the nearest window instead of to the bottom right.
    """

    textures: bool = False
    window_light: bool = False


def floor_material(material: str, room_type: str) -> str:
    """Resolves 'auto' to the material used for this room type."""
    if material and material != 'auto':
        return material
    return 'tiles' if room_type in TILED_ROOMS else 'oak'


# ------------------------------------------------------------------ textures
_TEXTURES: dict[str, QImage] = {}


def texture(kind: str) -> QImage:
    """A seamless, generated texture tile (cached), used as a semi-transparent overlay.

    Args:
        kind: ``'grain'`` (wood), ``'weave'`` (fabric), ``'speckle'`` (carpet) or ``'stone'`` (concrete/slate).

    Returns:
        An ARGB image; dark details on transparent ground.
    """
    if kind in _TEXTURES:
        return _TEXTURES[kind]
    rng = random.Random(kind)
    if kind == 'grain':
        img = QImage(256, 64, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for _ in range(28):
            y = rng.uniform(0, 64)
            amp, ph, fr = rng.uniform(0.5, 2.5), rng.uniform(0, 6.3), rng.uniform(0.02, 0.06)
            p.setPen(QPen(QColor(90, 60, 30, rng.randint(25, 60)), rng.uniform(0.4, 1.1)))
            path = QPainterPath(QPointF(0, y))
            for x in range(4, 257, 4):
                path.lineTo(x, y + amp * math.sin(x * fr * 2 * math.pi / 8 + ph))
            p.drawPath(path)
        p.end()
    elif kind == 'weave':
        img = QImage(8, 8, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setPen(QPen(QColor(0, 0, 0, 40), 1))
        for i in range(0, 8, 2):
            p.drawLine(i, 0, i, 3)
            p.drawLine(0, i + 1, 3, i + 1)
            p.drawLine(i + 1, 4, i + 1, 8)
            p.drawLine(4, i, 8, i)
        p.end()
    else:
        img = QImage(64, 64, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        n, a = (900, (10, 35)) if kind == 'speckle' else (500, (6, 22))
        for _ in range(n):
            c = rng.randint(0, 255) if kind == 'stone' else 0
            p.setPen(QColor(c, c, c, rng.randint(*a)))
            p.drawPoint(rng.randint(0, 63), rng.randint(0, 63))
        p.end()
    _TEXTURES[kind] = img
    return img


def texture_brush(kind: str, scale: float = 0.5) -> QBrush:
    """A brush that tiles ``texture(kind)``; ``scale`` is centimetres per texture pixel."""
    b = QBrush(texture(kind))
    t = QTransform()
    t.scale(scale, scale)
    b.setTransform(t)
    return b


def qcolor(spec: str) -> QColor:
    """Turns ``'#rrggbb'`` or ``'#rrggbbaa'`` into a QColor.

    Qt reads 8-digit hex as ``#aarrggbb``; the themes use the CSS order ``#rrggbbaa``.

    Args:
        spec: Colour as 6- or 8-digit hex with a leading ``#``.

    Returns:
        The colour, including its alpha channel.
    """
    if len(spec) == 9:
        c = QColor(spec[:7])
        c.setAlpha(int(spec[7:], 16))
        return c
    return QColor(spec)


# ===================================================================== floors
def paint_floor(p: QPainter, theme: Theme, poly: QPolygonF, room_type: str, seed: int, lod: float,
                material: str = 'auto', options: RealisticOptions | None = None) -> None:
    """Fills one room's floor.

    Args:
        p: Painter in scene coordinates (centimetres).
        theme: Current theme.
        poly: Room outline in scene coordinates.
        room_type: Room type, e.g. ``'Bathroom'``; decides the material when it is ``'auto'``.
        seed: Number that keeps the random plank colours stable for this room.
        lod: Level of detail (screen pixels per centimetre); fine detail is skipped when small.
        material: One of ``FLOOR_MATERIALS``; only used by the realistic style.
        options: Realistic-style switches (textures).
    """
    path = QPainterPath()
    path.addPolygon(poly)
    path.closeSubpath()
    br = poly.boundingRect()
    p.save()
    p.setClipPath(path)
    p.setPen(Qt.PenStyle.NoPen)
    if theme.floor_kind == 'material':
        textured = bool(options and options.textures) and lod > 0.3
        m = floor_material(material, room_type)
        if m in ('oak', 'walnut'):
            _planks(p, br, seed, lod, br.height() > br.width(), '#d6b98f' if m == 'oak' else '#7a5538')
            if textured:
                _overlay(p, br, 'grain', 0.6, rotate=br.height() > br.width())
        elif m == 'chevron':
            _chevron(p, br, seed, lod)
            if textured:
                _overlay(p, br, 'grain', 0.5)
        elif m in ('tiles', 'slate'):
            _tiles(p, br, lod, dark=m == 'slate')
            if textured:
                _overlay(p, br, 'stone', 0.8)
        elif m == 'carpet':
            p.setBrush(QColor('#b9ad9c'))
            p.drawRect(br)
            if textured:
                _overlay(p, br, 'speckle', 0.5)
        else:                                           # concrete
            p.setBrush(QColor('#bfbdb8'))
            p.drawRect(br)
            rng = random.Random(seed)
            for _ in range(int(br.width() * br.height() / 40000) + 3):
                c = QPointF(rng.uniform(br.left(), br.right()), rng.uniform(br.top(), br.bottom()))
                g = QRadialGradient(c, rng.uniform(60, 160))
                g.setColorAt(0, QColor(150, 148, 143, 50))
                g.setColorAt(1, QColor(150, 148, 143, 0))
                p.setBrush(QBrush(g))
                p.drawRect(br)
            if textured:
                _overlay(p, br, 'stone', 0.9)
    else:
        p.setBrush(qcolor(theme.floor))
        p.drawRect(br)
        if theme.floor_kind == 'grid' and lod > 0.3:
            p.setPen(QPen(qcolor(theme.floor_line), 0))
            x = math.floor(br.left() / 50) * 50
            while x < br.right():
                p.drawLine(QLineF(x, br.top(), x, br.bottom()))
                x += 50
            y = math.floor(br.top() / 50) * 50
            while y < br.bottom():
                p.drawLine(QLineF(br.left(), y, br.right(), y))
                y += 50
    p.restore()


def _overlay(p: QPainter, br: QRectF, kind: str, scale: float, rotate: bool = False) -> None:
    """Covers ``br`` with a tiled texture (see ``texture``)."""
    brush = texture_brush(kind, scale)
    if rotate:
        t = brush.transform()
        t.rotate(90)
        brush.setTransform(t)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(brush)
    p.drawRect(br)


def _planks(p: QPainter, br: QRectF, seed: int, lod: float, vertical: bool, base_hex: str) -> None:
    """Draws a plank floor with staggered joints and slight colour variation."""
    rng = random.Random(seed)
    base = QColor(base_hex)
    plank, length = 18.0, 140.0
    across = br.width() if vertical else br.height()
    along = br.height() if vertical else br.width()
    start_a = br.left() if vertical else br.top()
    start_l = br.top() if vertical else br.left()
    rows = int(across / plank) + 2
    seam = QPen(QColor(base.darker(150).red(), base.darker(150).green(), base.darker(150).blue(), 85), 0.7)
    for i in range(rows):
        a = start_a + i * plank
        offset = rng.uniform(0, length)
        l = start_l - offset
        while l < start_l + along:
            c = QColor(base)
            c = c.lighter(rng.randint(100, 104)) if rng.random() < 0.5 else c.darker(rng.randint(100, 104))
            rect = QRectF(a, l, plank, length) if vertical else QRectF(l, a, length, plank)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            p.drawRect(rect)
            if lod > 0.35:
                p.setPen(seam)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRect(rect)
            l += length


def _chevron(p: QPainter, br: QRectF, seed: int, lod: float) -> None:
    """Draws chevron parquet: columns of short planks at ±45°."""
    rng = random.Random(seed)
    base = QColor('#c9a477')
    col_w, plank = 40.0, 12.0
    seam = QPen(QColor(120, 90, 55, 90), 0.7)
    x = math.floor(br.left() / col_w) * col_w
    k = 0
    while x < br.right():
        sgn = 1 if k % 2 == 0 else -1
        y = br.top() - col_w
        while y < br.bottom() + col_w:
            c = base.lighter(rng.randint(98, 106))
            poly = QPolygonF([QPointF(x, y), QPointF(x + col_w, y + sgn * col_w * 0 + col_w),
                              QPointF(x + col_w, y + col_w + plank * 1.414), QPointF(x, y + plank * 1.414)]) \
                if sgn > 0 else \
                QPolygonF([QPointF(x, y + col_w), QPointF(x + col_w, y),
                           QPointF(x + col_w, y + plank * 1.414), QPointF(x, y + col_w + plank * 1.414)])
            p.setBrush(c)
            p.setPen(seam if lod > 0.35 else Qt.PenStyle.NoPen)
            p.drawPolygon(poly)
            y += plank * 1.414
        x += col_w
        k += 1


def _tiles(p: QPainter, br: QRectF, lod: float, dark: bool = False) -> None:
    """Draws ceramic tiles with grout lines: 30 cm light squares, or 60 × 30 cm dark slate."""
    p.setBrush(QColor('#4b5058' if dark else '#e9ebee'))
    p.drawRect(br)
    if lod < 0.25:
        return
    p.setPen(QPen(QColor('#353940' if dark else '#c9ced5'), 0.9))
    w, h = (60.0, 30.0) if dark else (30.0, 30.0)
    y = math.floor(br.top() / h) * h
    row = 0
    while y < br.bottom():
        p.drawLine(QLineF(br.left(), y, br.right(), y))
        x = math.floor(br.left() / w) * w + (w / 2 if dark and row % 2 else 0)
        while x < br.right():
            p.drawLine(QLineF(x, y, x, y + h))
            x += w
        y += h
        row += 1


# ================================================================== furniture
def paint_furniture(p: QPainter, theme: Theme, item, lod: float, options: RealisticOptions | None = None,
                    light: tuple[float, float] | None = None) -> None:
    """Draws one piece of furniture in the theme's furniture style.

    Only used for the ``'realistic'`` and ``'line'`` painters; the classic look is drawn by
    ``FurnitureItem`` itself.

    Args:
        p: Painter in the item's local coordinates (see the module docstring).
        theme: Current theme.
        item: The furniture item. Reads ``w``, ``d``, ``cat``, ``name``, ``color`` and ``uid``.
        lod: Level of detail (screen pixels per centimetre).
        options: Realistic-style switches (textures).
        light: Direction the light travels, in the item's local coordinates (unit vector), when
            "light from windows" is on; ``None`` gives the default shadow to the bottom right.
    """
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    if theme.furniture == 'line':
        _LinePainter(p, item, qcolor(theme.line_fg), qcolor(theme.line_fill)).paint()
    else:
        _RealisticPainter(p, item, lod, options or RealisticOptions(), light).paint()


def paint_furniture_label(p: QPainter, theme: Theme, item, mode: str, rotation: float) -> None:
    """Writes the item's name (and optionally its size) in the middle of it.

    Args:
        p: Painter in the item's local coordinates.
        theme: Current theme; decides the text colours.
        item: The furniture item. Reads ``w``, ``d``, ``name`` and ``size_text()``.
        mode: One of ``LABEL_MODES``.
        rotation: The item's rotation in degrees, so the text can stay upright.
    """
    if mode == 'none':
        return
    rot = rotation % 180
    swap = 45 < rot < 135
    aw = (item.d if swap else item.w) - 8
    ah = (item.w if swap else item.d) - 8
    if aw < 14 or ah < 10:
        return
    p.save()
    p.rotate(-rotation)
    f = QFont()
    f.setPixelSize(13)
    f.setBold(theme.furniture != 'line')
    fm = QFontMetricsF(f)
    tw = fm.horizontalAdvance(item.name) + 2
    px = max(6.0, min(13.0, 13 * aw / tw, ah * 0.38))
    f.setPixelSize(max(1, int(round(px))))
    p.setFont(f)
    fm = QFontMetricsF(f)
    small = QFont(f)
    small.setBold(False)
    small.setPixelSize(max(1, int(px * 0.82)))
    two = (mode == 'full' and ah > px * 2.6
           and QFontMetricsF(small).horizontalAdvance(item.size_text()) + 6 <= aw)
    lines = [item.name] + ([item.size_text()] if two else [])
    width = min(aw, max(fm.horizontalAdvance(t) for t in lines) + 8)
    height = px * (1.3 if not two else 2.35) + 2
    box = QRectF(-width / 2, -height / 2, width, height)
    if theme.furniture == 'realistic':
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 205))
        p.drawRoundedRect(box, 3, 3)
        p.setPen(QColor('#24272d'))
    else:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(qcolor(theme.line_fill))
        p.drawRect(box.adjusted(1, 1, -1, -1))
        p.setPen(qcolor(theme.line_fg))
    if two:
        p.drawText(QRectF(box.left(), box.top() + 1, width, px * 1.2), Qt.AlignmentFlag.AlignCenter, item.name)
        f2 = QFont(f)
        f2.setBold(False)
        f2.setPixelSize(max(1, int(px * 0.82)))
        p.setFont(f2)
        p.drawText(QRectF(box.left(), box.top() + px * 1.2, width, px * 1.05), Qt.AlignmentFlag.AlignCenter,
                   item.size_text())
    else:
        p.drawText(box, Qt.AlignmentFlag.AlignCenter, item.name)
    p.restore()


class _RealisticPainter:
    """Top-down illustrations with soft shadows, fabrics, wood grain and ceramics."""

    def __init__(self, p: QPainter, item, lod: float, options: RealisticOptions,
                 light: tuple[float, float] | None):
        self.p = p
        self.w, self.d = item.w, item.d
        self.cat = item.cat
        self.name = item.name.lower()
        self.col = QColor(item.color)
        self.lod = lod
        self.rng = random.Random(item.uid)
        self.textured = options.textures and lod > 0.3
        self.light = light

    # ------------------------------------------------------------ helpers
    def rect(self, inset: float = 0.0) -> QRectF:
        """Item outline shrunk by ``inset`` centimetres on every side."""
        return QRectF(-self.w / 2 + inset, -self.d / 2 + inset, self.w - 2 * inset, self.d - 2 * inset)

    def shadow(self, rect: QRectF, radius: float = 4.0) -> None:
        """Soft drop shadow: to the bottom right, or away from the window when light is given."""
        p = self.p
        p.setPen(Qt.PenStyle.NoPen)
        if self.light is None:
            dx, dy, layers = 3.0, 4.0, ((4.0, 22), (2.0, 34))
        else:
            dx, dy = self.light[0] * 9, self.light[1] * 9
            layers = ((6.0, 14), (3.5, 22), (1.5, 30))
        for grow, alpha in layers:
            p.setBrush(QColor(0, 0, 0, alpha))
            p.drawRoundedRect(rect.adjusted(-grow + dx, -grow + dy, grow + dx, grow + dy), radius + grow, radius + grow)

    def overlay(self, rect: QRectF, kind: str, radius: float = 2.0, ellipse: bool = False) -> None:
        """Lays a texture over ``rect`` when textures are switched on."""
        if not self.textured:
            return
        self.p.setPen(Qt.PenStyle.NoPen)
        self.p.setBrush(texture_brush(kind, 0.45 if kind == 'weave' else 0.35))
        if ellipse:
            self.p.drawEllipse(rect)
        else:
            self.p.drawRoundedRect(rect, radius, radius)

    def fabric(self, rect: QRectF, color: QColor, radius: float, outline: bool = True) -> None:
        """Rounded cushion-like shape with a soft highlight in the middle."""
        g = QRadialGradient(rect.center() - QPointF(rect.width() * 0.15, rect.height() * 0.2),
                            max(rect.width(), rect.height()) * 0.75)
        g.setColorAt(0.0, color.lighter(118))
        g.setColorAt(1.0, color.darker(112))
        self.p.setBrush(QBrush(g))
        self.p.setPen(QPen(color.darker(135), 0.9) if outline else Qt.PenStyle.NoPen)
        self.p.drawRoundedRect(rect, radius, radius)
        self.overlay(rect, 'weave', radius)

    def wood(self, rect: QRectF, color: QColor, radius: float = 2.0, grain: bool = True) -> None:
        """Wooden surface: subtle gradient plus grain lines along the longer side."""
        p = self.p
        g = QLinearGradient(rect.topLeft(), rect.bottomRight())
        g.setColorAt(0.0, color.lighter(112))
        g.setColorAt(1.0, color.darker(108))
        p.setBrush(QBrush(g))
        p.setPen(QPen(color.darker(150), 1.0))
        p.drawRoundedRect(rect, radius, radius)
        if grain and self.textured:
            self.overlay(rect, 'grain', radius)
        elif grain and self.lod > 0.45:
            p.save()
            clip = QPainterPath()
            clip.addRoundedRect(rect, radius, radius)
            p.setClipPath(clip)
            p.setPen(QPen(QColor(color.darker(135).red(), color.darker(135).green(), color.darker(135).blue(), 70), 0.7))
            horizontal = rect.width() >= rect.height()
            span = rect.height() if horizontal else rect.width()
            n = max(3, int(span / 6))
            for i in range(n):
                t = (i + self.rng.uniform(0.2, 0.8)) / n
                wob = self.rng.uniform(-1.5, 1.5)
                if horizontal:
                    y = rect.top() + span * t
                    path = QPainterPath(QPointF(rect.left(), y))
                    path.cubicTo(rect.left() + rect.width() * 0.33, y + wob, rect.left() + rect.width() * 0.66,
                                 y - wob, rect.right(), y + wob * 0.5)
                else:
                    x = rect.left() + span * t
                    path = QPainterPath(QPointF(x, rect.top()))
                    path.cubicTo(x + wob, rect.top() + rect.height() * 0.33, x - wob,
                                 rect.top() + rect.height() * 0.66, x + wob * 0.5, rect.bottom())
                p.drawPath(path)
            p.restore()

    def ceramic(self, rect: QRectF, radius: float, ellipse: bool = False) -> None:
        """White glossy ceramic (toilets, basins, tubs)."""
        g = QRadialGradient(rect.center() - QPointF(rect.width() * 0.2, rect.height() * 0.2),
                            max(rect.width(), rect.height()) * 0.8)
        g.setColorAt(0.0, QColor('#ffffff'))
        g.setColorAt(1.0, QColor('#d9dee4'))
        self.p.setBrush(QBrush(g))
        self.p.setPen(QPen(QColor('#9aa3ad'), 0.9))
        if ellipse:
            self.p.drawEllipse(rect)
        else:
            self.p.drawRoundedRect(rect, radius, radius)

    def metal(self, rect: QRectF, radius: float = 2.0) -> None:
        """Brushed steel surface (fridge, dishwasher, washing machine)."""
        g = QLinearGradient(rect.topLeft(), rect.topRight())
        for t, c in ((0.0, '#c9cdd2'), (0.5, '#eef0f2'), (1.0, '#b8bdc3')):
            g.setColorAt(t, QColor(c))
        self.p.setBrush(QBrush(g))
        self.p.setPen(QPen(QColor('#80868e'), 0.9))
        self.p.drawRoundedRect(rect, radius, radius)

    # ----------------------------------------------------------- dispatch
    def paint(self) -> None:
        """Draws the item according to its category (falls back to a plain box)."""
        if self.cat != 'rug':
            self.shadow(self.rect(), 4)
        getattr(self, f'_{self.cat}', self._other)()

    # ------------------------------------------------------------ pieces
    def _bed(self) -> None:
        p, w, d = self.p, self.w, self.d
        frame = QColor('#7a5a3f')
        self.wood(self.rect(), frame, 4, grain=False)
        self.wood(QRectF(-w / 2, -d / 2, w, min(10, d * 0.06)), frame.darker(120), 2)      # headboard
        mattress = self.rect(4).adjusted(0, min(8, d * 0.05), 0, 0)
        p.setPen(QPen(QColor('#c9c4ba'), 0.8))
        p.setBrush(QColor('#f4f1ea'))
        p.drawRoundedRect(mattress, 6, 6)
        n = 2 if w >= 120 else 1
        pw = (mattress.width() - 10 - (n - 1) * 6) / n
        ph = min(34, d * 0.17)
        for i in range(n):
            self.fabric(QRectF(mattress.left() + 5 + i * (pw + 6), mattress.top() + 5, pw, ph), QColor('#fbfaf6'), 8)
        duvet = QRectF(mattress.left() - 1, mattress.top() + ph + 14, mattress.width() + 2,
                       mattress.bottom() - (mattress.top() + ph + 14) + 1)
        self.fabric(duvet, self.col, 5)
        fold = QRectF(duvet.left(), duvet.top(), duvet.width(), min(16, duvet.height() * 0.14))
        self.fabric(fold, QColor('#f7f5f0'), 4)                                               # turned-back sheet
        if self.lod > 0.4:
            p.setPen(QPen(self.col.darker(125), 0.7))
            for k in (0.45, 0.72):
                y = duvet.top() + duvet.height() * k
                p.drawLine(QLineF(duvet.left() + 6, y, duvet.right() - 6, y + 2))
            throw = QRectF(duvet.left() + 2, duvet.bottom() - duvet.height() * 0.22, duvet.width() - 4,
                           duvet.height() * 0.18)
            self.fabric(throw, self.col.darker(135), 3, outline=False)

    def _nightstand(self) -> None:
        self.wood(self.rect(), self.col, 3)
        r = min(self.w, self.d) * 0.22
        g = QRadialGradient(QPointF(0, -self.d * 0.05), r * 1.6)
        g.setColorAt(0.0, QColor('#fff6d6'))
        g.setColorAt(1.0, QColor('#e8c77a'))
        self.p.setBrush(QBrush(g))
        self.p.setPen(QPen(QColor('#b0904a'), 0.8))
        self.p.drawEllipse(QPointF(0, -self.d * 0.05), r, r)

    def _wardrobe(self) -> None:
        p, w, d = self.p, self.w, self.d
        self.wood(self.rect(), self.col, 2)
        doors = max(2, round(w / 50))
        p.setPen(QPen(self.col.darker(160), 1.0))
        for i in range(1, doors):
            x = -w / 2 + w * i / doors
            p.drawLine(QLineF(x, -d / 2 + 3, x, d / 2 - 2))
        p.setPen(QPen(self.col.darker(130), 0.8))
        p.drawLine(QLineF(-w / 2 + 3, d / 2 - 4, w / 2 - 3, d / 2 - 4))                     # door edge
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#d9d3c7'))
        for i in range(doors):
            cx = -w / 2 + w * (i + 0.5) / doors + (w / doors * 0.32 * (1 if i % 2 == 0 else -1))
            p.drawRoundedRect(QRectF(cx - 4, d / 2 - 3.2, 8, 2.2), 1, 1)

    def _dresser(self) -> None:
        self.wood(self.rect(), self.col, 2)
        p = self.p
        if self.w > 60:
            g = QRadialGradient(QPointF(self.w * 0.3, -self.d * 0.1), 9)
            g.setColorAt(0, QColor('#9ed59c'))
            g.setColorAt(1, QColor('#3f7f45'))
            p.setBrush(QBrush(g))
            p.setPen(QPen(QColor('#2f5f33'), 0.7))
            p.drawEllipse(QPointF(self.w * 0.3, -self.d * 0.1), 8, 8)                         # small plant
        p.setPen(QPen(self.col.darker(135), 0.8))
        p.drawLine(QLineF(-self.w / 2 + 3, self.d / 2 - 4, self.w / 2 - 3, self.d / 2 - 4))

    _storage = _dresser

    def _desk(self) -> None:
        p, w, d = self.p, self.w, self.d
        self.wood(self.rect(), self.col, 2)
        mw = min(60, w * 0.45)
        p.setPen(QPen(QColor('#111318'), 0.8))
        p.setBrush(QColor('#2a2e36'))
        p.drawRoundedRect(QRectF(-mw / 2, -d / 2 + 6, mw, 4), 1.5, 1.5)                     # monitor
        p.setBrush(QColor('#3a3f48'))
        p.drawRoundedRect(QRectF(-7, -d / 2 + 10, 14, 6), 2, 2)                              # stand
        p.setBrush(QColor('#e4e6ea'))
        p.setPen(QPen(QColor('#9ca2aa'), 0.7))
        p.drawRoundedRect(QRectF(-22, d * 0.1, 44, 13), 2, 2)                               # keyboard
        p.drawRoundedRect(QRectF(28, d * 0.12, 7, 10), 3.5, 3.5)                             # mouse

    def _chair(self) -> None:
        p, w, d = self.p, self.w, self.d
        office = 'office' in self.name
        if office:
            p.setPen(QPen(QColor('#30343b'), 2.2))
            for k in range(5):
                a = math.radians(90 + k * 72)
                p.drawLine(QLineF(0, 2, math.cos(a) * w * 0.45, 2 + math.sin(a) * d * 0.45))
            self.fabric(QRectF(-w * 0.38, -d * 0.3, w * 0.76, d * 0.68), QColor('#3b4049'), 9)
            self.fabric(QRectF(-w * 0.36, -d / 2 + 1, w * 0.72, d * 0.18), QColor('#2d3138'), 5)
        else:
            self.wood(self.rect(2), self.col.darker(110), 3, grain=False)
            self.fabric(self.rect(5).adjusted(0, d * 0.12, 0, 0), self.col.lighter(120), 4)
            self.wood(QRectF(-w / 2 + 2, -d / 2 + 2, w - 4, min(7, d * 0.16)), self.col.darker(130), 2, grain=False)

    def _bookshelf(self) -> None:
        p, w, d = self.p, self.w, self.d
        self.wood(self.rect(), self.col, 1.5, grain=False)
        inner = self.rect(2.5)
        p.setPen(Qt.PenStyle.NoPen)
        colors = ['#8c3b3b', '#2f5d8a', '#c79a3b', '#3f6b4a', '#6b4a7a', '#d0cbbf', '#3a3a3a', '#a65f2e']
        x = inner.left()
        while x < inner.right() - 1:
            bw = self.rng.uniform(2.0, 4.5)
            bw = min(bw, inner.right() - x)
            depth = inner.height() * self.rng.uniform(0.7, 1.0)
            p.setBrush(QColor(self.rng.choice(colors)))
            p.drawRect(QRectF(x, inner.bottom() - depth, bw - 0.4, depth))
            x += bw

    def _sofa(self) -> None:
        p, w, d = self.p, self.w, self.d
        fab = self.col
        back = min(20, d * 0.24)
        arm = min(17, w * 0.12)
        self.fabric(self.rect(), fab.darker(118), 7)
        seats = 1 if self.cat == 'armchair' else (3 if w >= 200 else 2)
        sw = (w - 2 * arm) / seats
        for i in range(seats):
            self.fabric(QRectF(-w / 2 + arm + i * sw + 1, -d / 2 + back - 2, sw - 2, d - back), fab, 6)
        for i in range(seats):
            self.fabric(QRectF(-w / 2 + arm + i * sw + 1, -d / 2 + 2, sw - 2, back), fab.darker(108), 6)
        for sx in (-1, 1):
            x = -w / 2 if sx < 0 else w / 2 - arm
            self.fabric(QRectF(x, -d / 2 + 1, arm, d - 1), fab.darker(112), 7)
        if self.cat == 'sofa' and self.lod > 0.4:
            for sx in (-1, 1):
                cx = sx * (w / 2 - arm - 16)
                self.fabric(QRectF(cx - 12, -d / 2 + back - 6, 24, 16), QColor('#efe6d2'), 5)

    _armchair = _sofa

    def _coffee_table(self) -> None:
        p = self.p
        self.wood(self.rect(), self.col, 6)
        p.setPen(QPen(QColor('#7b5a3a'), 0.8))
        p.setBrush(QColor('#e9e2d4'))
        p.drawRoundedRect(QRectF(-self.w * 0.32, -self.d * 0.18, 26, 18), 1.5, 1.5)          # book
        p.setBrush(QColor('#f7f7f7'))
        p.drawEllipse(QPointF(self.w * 0.22, self.d * 0.05), 5, 5)                          # cup
        p.setBrush(QColor('#6b4a2f'))
        p.drawEllipse(QPointF(self.w * 0.22, self.d * 0.05), 3, 3)

    def _tv(self) -> None:
        p, w, d = self.p, self.w, self.d
        self.wood(self.rect(), self.col, 2)
        tvw = w * 0.78
        p.setPen(QPen(QColor('#000000'), 0.8))
        g = QLinearGradient(QPointF(-tvw / 2, 0), QPointF(tvw / 2, 0))
        g.setColorAt(0, QColor('#15171b'))
        g.setColorAt(0.5, QColor('#3a3f48'))
        g.setColorAt(1, QColor('#15171b'))
        p.setBrush(QBrush(g))
        p.drawRoundedRect(QRectF(-tvw / 2, -d / 2 + 5, tvw, 5), 1.5, 1.5)
        p.setBrush(QColor('#2a2e35'))
        p.drawRoundedRect(QRectF(-14, -d / 2 + 9, 28, 9), 2, 2)

    def _dining_table(self) -> None:
        p, w, d = self.p, self.w, self.d
        self.wood(self.rect(), self.col, 8)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(240, 234, 220, 210))
        p.drawRect(QRectF(-w * 0.42, -d * 0.12, w * 0.84, d * 0.24))                        # runner
        g = QRadialGradient(QPointF(0, 0), 9)
        g.setColorAt(0, QColor('#f6d26b'))
        g.setColorAt(1, QColor('#c0832e'))
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(0, 0), 7, 7)                                                     # bowl

    def _counter(self) -> None:
        p, w, d = self.p, self.w, self.d
        g = QLinearGradient(self.rect().topLeft(), self.rect().bottomRight())
        g.setColorAt(0, QColor('#e7e5e1'))
        g.setColorAt(1, QColor('#cfccc6'))
        p.setBrush(QBrush(g))
        p.setPen(QPen(QColor('#8f8b84'), 1))
        p.drawRect(self.rect())
        if self.lod > 0.5:
            p.setPen(Qt.PenStyle.NoPen)
            for _ in range(int(w * d / 120)):
                p.setBrush(QColor(120, 115, 108, self.rng.randint(25, 60)))
                p.drawEllipse(QPointF(self.rng.uniform(-w / 2 + 2, w / 2 - 2), self.rng.uniform(-d / 2 + 2, d / 2 - 2)),
                              0.6, 0.6)
        if 'sink' in self.name and w >= 60:
            self.metal(QRectF(-w * 0.3, -d / 2 + 8, w * 0.6, d - 18), 5)
        p.setPen(QPen(QColor('#8f8b84'), 0.8))
        p.drawLine(QLineF(-w / 2 + 1, d / 2 - 3, w / 2 - 1, d / 2 - 3))

    def _appliance(self) -> None:
        p, w, d = self.p, self.w, self.d
        if 'stove' in self.name or 'hob' in self.name or 'oven' in self.name:
            p.setBrush(QColor('#202226'))
            p.setPen(QPen(QColor('#000000'), 1))
            p.drawRoundedRect(self.rect(), 2, 2)
            p.setBrush(Qt.BrushStyle.NoBrush)
            for cx, cy, r in ((-w * 0.22, -d * 0.18, 9), (w * 0.22, -d * 0.18, 7),
                              (-w * 0.22, d * 0.18, 7), (w * 0.22, d * 0.18, 9)):
                p.setPen(QPen(QColor('#7a2a1d'), 1.4))
                p.drawEllipse(QPointF(cx, cy), r, r)
                p.setPen(QPen(QColor('#55585e'), 0.8))
                p.drawEllipse(QPointF(cx, cy), r * 0.55, r * 0.55)
            return
        self.metal(self.rect(), 2)
        p.setPen(QPen(QColor('#80868e'), 0.8))
        p.drawLine(QLineF(-w / 2 + 2, -d / 2 + 8, w / 2 - 2, -d / 2 + 8))                    # control panel
        if 'washing' in self.name:
            p.setBrush(QColor(180, 200, 215, 120))
            p.drawEllipse(QPointF(0, 3), min(w, d) * 0.3, min(w, d) * 0.3)
        elif 'fridge' in self.name:
            p.setPen(QPen(QColor('#6b7179'), 1.6))
            p.drawLine(QLineF(-w * 0.3, d / 2 - 3, w * 0.3, d / 2 - 3))                        # handle

    def _toilet(self) -> None:
        w, d = self.w, self.d
        self.ceramic(QRectF(-w / 2, -d / 2, w, d * 0.3), 3)                                  # cistern
        self.ceramic(QRectF(-w / 2 + 3, -d / 2 + d * 0.26, w - 6, d * 0.72), 0, ellipse=True)
        self.p.setBrush(QColor(200, 222, 235, 140))
        self.p.setPen(QPen(QColor('#a9b4be'), 0.6))
        self.p.drawEllipse(QRectF(-w / 2 + 9, -d / 2 + d * 0.38, w - 18, d * 0.46))

    def _sink(self) -> None:
        p, w, d = self.p, self.w, self.d
        self.wood(self.rect(), QColor('#e9e4dc'), 2, grain=False)
        self.ceramic(QRectF(-w / 2 + 7, -d / 2 + 9, w - 14, d - 15), 0, ellipse=True)
        p.setBrush(QColor('#9aa3ad'))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(0, 2), 1.8, 1.8)                                                 # drain
        self.metal(QRectF(-2.5, -d / 2 + 2, 5, 9), 2)                                          # tap

    def _bath(self) -> None:
        p, w, d = self.p, self.w, self.d
        if max(w, d) >= 1.4 * min(w, d):                                                       # bathtub
            self.ceramic(self.rect(), 8)
            inner = self.rect(7)
            g = QLinearGradient(inner.topLeft(), inner.bottomRight())
            g.setColorAt(0, QColor('#ffffff'))
            g.setColorAt(1, QColor('#cfe3ef'))
            p.setBrush(QBrush(g))
            p.setPen(QPen(QColor('#a9b4be'), 0.8))
            p.drawRoundedRect(inner, min(inner.width(), inner.height()) * 0.45, min(inner.width(), inner.height()) * 0.45)
            p.setBrush(QColor('#9aa3ad'))
            p.drawEllipse(QPointF(inner.right() - 12 if w > d else 0, 0 if w > d else inner.bottom() - 12), 2, 2)
        else:                                                                                   # shower tray
            self.ceramic(self.rect(), 3)
            p.setPen(QPen(QColor('#c3ccd4'), 0.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(self.rect(6), 3, 3)
            for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):                               # slope to drain
                p.drawLine(QLineF(sx * (w / 2 - 6), sy * (d / 2 - 6), sx * 5, sy * 5))
            self.metal(QRectF(-4, -4, 8, 8), 4)
            p.setPen(QPen(QColor(140, 190, 215, 200), 2.2))
            p.drawLine(QLineF(-w / 2 + 1, d / 2 - 1, w / 2 - 1, d / 2 - 1))                     # glass screen

    def _rug(self) -> None:
        p, w, d = self.p, self.w, self.d
        body = self.rect(4) if w >= d else self.rect(4)
        p.setPen(QPen(self.col.darker(120), 0.8))
        fringe_x = w >= d
        if self.lod > 0.4:
            for i in range(int((d if fringe_x else w) / 3)):
                t = -((d if fringe_x else w) / 2) + 3 + i * 3
                if fringe_x:
                    p.drawLine(QLineF(-w / 2, t, -w / 2 + 4, t))
                    p.drawLine(QLineF(w / 2 - 4, t, w / 2, t))
                else:
                    p.drawLine(QLineF(t, -d / 2, t, -d / 2 + 4))
                    p.drawLine(QLineF(t, d / 2 - 4, t, d / 2))
        base = QColor(self.col)
        base.setAlpha(225)
        p.setBrush(base)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRect(body)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(base.lighter(135), 3))
        p.drawRect(body.adjusted(6, 6, -6, -6))
        p.setPen(QPen(base.darker(125), 1.2))
        p.drawRect(body.adjusted(12, 12, -12, -12))
        c = body.center()
        diamond = QPolygonF([QPointF(c.x(), body.top() + 20), QPointF(body.right() - 20, c.y()),
                             QPointF(c.x(), body.bottom() - 20), QPointF(body.left() + 20, c.y())])
        p.setPen(QPen(base.lighter(125), 1.5))
        p.drawPolygon(diamond)

    def _plant(self) -> None:
        p, w, d = self.p, self.w, self.d
        r = min(w, d) / 2
        g = QRadialGradient(QPointF(-r * 0.2, -r * 0.2), r * 0.6)
        g.setColorAt(0, QColor('#d98a5f'))
        g.setColorAt(1, QColor('#9c5232'))
        p.setBrush(QBrush(g))
        p.setPen(QPen(QColor('#7a3f26'), 0.8))
        p.drawEllipse(QPointF(0, 0), r * 0.55, r * 0.55)                                   # pot
        leaf = self.col
        n = 9
        for i in range(n):
            a = 2 * math.pi * i / n + self.rng.uniform(-0.2, 0.2)
            length = r * self.rng.uniform(0.75, 1.0)
            p.save()
            p.rotate(math.degrees(a))
            lg = QLinearGradient(QPointF(0, 0), QPointF(length, 0))
            lg.setColorAt(0, leaf.darker(130))
            lg.setColorAt(1, leaf.lighter(125))
            p.setBrush(QBrush(lg))
            p.setPen(QPen(leaf.darker(160), 0.6))
            p.drawEllipse(QRectF(length * 0.1, -r * 0.16, length * 0.9, r * 0.32))
            p.restore()

    def _lamp(self) -> None:
        p, w, d = self.p, self.w, self.d
        r = min(w, d) / 2
        glow = QRadialGradient(QPointF(0, 0), r * 2.6)
        glow.setColorAt(0, QColor(255, 226, 150, 95))
        glow.setColorAt(1, QColor(255, 226, 150, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(glow))
        p.drawEllipse(QPointF(0, 0), r * 2.6, r * 2.6)                                     # light pool
        g = QRadialGradient(QPointF(0, 0), r)
        g.setColorAt(0, QColor('#fff8e1'))
        g.setColorAt(1, self.col)
        p.setBrush(QBrush(g))
        p.setPen(QPen(self.col.darker(140), 0.8))
        p.drawEllipse(QPointF(0, 0), r * 0.9, r * 0.9)                                     # shade
        p.setBrush(QColor('#4a4237'))
        p.drawEllipse(QPointF(0, 0), r * 0.15, r * 0.15)

    def _side_table(self) -> None:
        p = self.p
        rect = self.rect(1)
        self.wood(rect, self.col, min(rect.width(), rect.height()) / 2, grain=True)
        p.setBrush(QColor('#f2efe8'))
        p.setPen(QPen(QColor('#a59e92'), 0.6))
        p.drawEllipse(QPointF(self.w * 0.12, -self.d * 0.08), 5, 5)                        # cup

    def _mirror(self) -> None:
        p, w, d = self.p, self.w, self.d
        self.wood(self.rect(), QColor('#3a2c22'), 1.5, grain=False)
        g = QLinearGradient(QPointF(-w / 2, 0), QPointF(w / 2, 0))
        for t, c in ((0.0, '#cfdbe3'), (0.45, '#f6fafc'), (0.55, '#e3ecf1'), (1.0, '#b9c8d2')):
            g.setColorAt(t, QColor(c))
        p.setBrush(QBrush(g))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRect(self.rect(2))

    def _basket(self) -> None:
        p, w, d = self.p, self.w, self.d
        rect = self.rect()
        self.fabric(rect, self.col, min(w, d) * 0.3)
        p.save()
        clip = QPainterPath()
        clip.addRoundedRect(rect, min(w, d) * 0.3, min(w, d) * 0.3)
        p.setClipPath(clip)
        p.setPen(QPen(self.col.darker(135), 0.8))
        for k in range(-int(w + d), int(w + d), 4):
            p.drawLine(QLineF(k, -d / 2, k + d, d / 2))
        p.restore()
        p.setBrush(QColor(240, 236, 228, 230))
        p.setPen(QPen(self.col.darker(140), 0.6))
        p.drawRoundedRect(self.rect(5), 4, 4)                                               # laundry inside

    def _other(self) -> None:
        if 'stair' in self.name:
            self._stairs()
            return
        self.wood(self.rect(), self.col, 3, grain=False)

    def _stairs(self) -> None:
        """Treads across the depth with an arrow pointing up the stairs (towards the back)."""
        p, w, d = self.p, self.w, self.d
        self.wood(self.rect(), QColor('#b8946a'), 1, grain=False)
        p.setPen(QPen(QColor('#7a5c3c'), 1.0))
        n = max(3, int(d / 25))
        for i in range(1, n):
            y = -d / 2 + d * i / n
            p.drawLine(QLineF(-w / 2, y, w / 2, y))
        p.setPen(QPen(QColor('#4a3826'), 1.6))
        p.drawLine(QLineF(0, d / 2 - 12, 0, -d / 2 + 14))
        p.drawLine(QLineF(0, -d / 2 + 14, -7, -d / 2 + 24))
        p.drawLine(QLineF(0, -d / 2 + 14, 7, -d / 2 + 24))


class _LinePainter:
    """Architect-style line drawings: one outline colour, one fill, standard plan symbols."""

    def __init__(self, p: QPainter, item, fg: QColor, fill: QColor):
        self.p = p
        self.w, self.d = item.w, item.d
        self.cat = item.cat
        self.name = item.name.lower()
        self.fg, self.fill = fg, fill
        self.pen = QPen(fg, 1.3)
        self.thin = QPen(fg, 0.8)

    def rect(self, inset: float = 0.0) -> QRectF:
        """Item outline shrunk by ``inset`` centimetres on every side."""
        return QRectF(-self.w / 2 + inset, -self.d / 2 + inset, self.w - 2 * inset, self.d - 2 * inset)

    def box(self, rect: QRectF, radius: float = 0.0, pen: QPen | None = None) -> None:
        """Outlined, filled rectangle."""
        self.p.setPen(pen or self.pen)
        self.p.setBrush(self.fill)
        self.p.drawRoundedRect(rect, radius, radius)

    def paint(self) -> None:
        """Draws the item's plan symbol."""
        p, w, d, c = self.p, self.w, self.d, self.cat
        if c == 'rug':
            p.setPen(QPen(self.fg, 0.8, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(self.rect())
            return
        if c in ('plant', 'lamp', 'side_table'):
            r = min(w, d) / 2
            p.setPen(self.pen)
            p.setBrush(self.fill)
            p.drawEllipse(QPointF(0, 0), r, r)
            p.setPen(self.thin)
            if c == 'plant':
                for i in range(8):
                    a = math.pi * i / 4
                    p.drawLine(QLineF(math.cos(a) * r * 0.3, math.sin(a) * r * 0.3, math.cos(a) * r, math.sin(a) * r))
            elif c == 'lamp':
                p.drawLine(QLineF(-r * 0.7, -r * 0.7, r * 0.7, r * 0.7))
                p.drawLine(QLineF(r * 0.7, -r * 0.7, -r * 0.7, r * 0.7))
            return
        self.box(self.rect(), 2 if c in ('sofa', 'armchair', 'bath', 'toilet') else 0)
        p.setPen(self.thin)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if c == 'bed':
            n = 2 if w >= 120 else 1
            pw = (w - 16 - (n - 1) * 6) / n
            for i in range(n):
                p.drawRoundedRect(QRectF(-w / 2 + 8 + i * (pw + 6), -d / 2 + 7, pw, min(28, d * 0.14)), 5, 5)
            top = -d / 2 + min(28, d * 0.14) + 14
            p.drawLine(QLineF(-w / 2, top, w / 2, top))
            p.drawLine(QLineF(-w / 2, top + 22, w / 2 - 22, top))                              # turned-back corner
        elif c in ('sofa', 'armchair'):
            back, arm = min(20, d * 0.24), min(16, w * 0.12)
            p.drawRect(QRectF(-w / 2, -d / 2, w, back))
            p.drawRect(QRectF(-w / 2, -d / 2 + back, arm, d - back))
            p.drawRect(QRectF(w / 2 - arm, -d / 2 + back, arm, d - back))
            seats = 1 if c == 'armchair' else (3 if w >= 200 else 2)
            sw = (w - 2 * arm) / seats
            for i in range(1, seats):
                x = -w / 2 + arm + i * sw
                p.drawLine(QLineF(x, -d / 2 + back, x, d / 2))
        elif c == 'chair':
            p.drawLine(QLineF(-w / 2 + 3, -d / 2 + 6, w / 2 - 3, -d / 2 + 6))
        elif c in ('dining_table', 'coffee_table'):
            p.drawRect(self.rect(4))
        elif c == 'desk':
            p.drawLine(QLineF(-w * 0.25, -d / 2 + 8, w * 0.25, -d / 2 + 8))
        elif c == 'wardrobe':
            p.setPen(QPen(self.fg, 0.8, Qt.PenStyle.DashLine))
            p.drawLine(QLineF(-w / 2 + 4, 0, w / 2 - 4, 0))                                      # hanging rail
            p.setPen(self.thin)
            for i in range(int(w / 10)):
                x = -w / 2 + 6 + i * 10
                if x < w / 2 - 4:
                    p.drawLine(QLineF(x - 2, -d * 0.3, x + 2, d * 0.3))
        elif c == 'bookshelf':
            for i in range(1, max(2, int(w / 40))):
                x = -w / 2 + w * i / max(2, int(w / 40))
                p.drawLine(QLineF(x, -d / 2, x, d / 2))
        elif c == 'mirror':
            p.drawLine(QLineF(-w / 2, d / 2, w / 2, -d / 2))
        elif c == 'basket':
            p.save()
            p.setClipRect(self.rect())
            for k in range(-int(w + d), int(w + d), 6):
                p.drawLine(QLineF(k, -d / 2, k + d, d / 2))
            p.restore()
        elif c == 'other' and 'stair' in self.name:
            n = max(3, int(d / 25))
            for i in range(1, n):
                y = -d / 2 + d * i / n
                p.drawLine(QLineF(-w / 2, y, w / 2, y))
            p.drawLine(QLineF(0, d / 2 - 12, 0, -d / 2 + 14))
            p.drawLine(QLineF(0, -d / 2 + 14, -6, -d / 2 + 22))
            p.drawLine(QLineF(0, -d / 2 + 14, 6, -d / 2 + 22))
        elif c in ('dresser', 'storage', 'nightstand', 'other'):
            p.drawRect(self.rect(3))
        elif c == 'tv':
            p.drawLine(QLineF(-w * 0.4, -d / 2 + 6, w * 0.4, -d / 2 + 6))
        elif c == 'counter':
            p.drawLine(QLineF(-w / 2, d / 2 - 5, w / 2, d / 2 - 5))
        elif c == 'appliance':
            if 'stove' in self.name or 'hob' in self.name:
                for cx, cy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                    p.drawEllipse(QPointF(cx * w * 0.22, cy * d * 0.2), 8, 8)
            elif 'washing' in self.name:
                p.drawEllipse(QPointF(0, 3), min(w, d) * 0.3, min(w, d) * 0.3)
            else:
                p.drawLine(QLineF(-w / 2, -d / 2, w / 2, d / 2))
                p.drawLine(QLineF(w / 2, -d / 2, -w / 2, d / 2))
        elif c == 'toilet':
            p.drawRect(QRectF(-w / 2, -d / 2, w, d * 0.28))
            p.drawEllipse(QRectF(-w / 2 + 4, -d / 2 + d * 0.3, w - 8, d * 0.66))
        elif c == 'sink':
            p.drawEllipse(QRectF(-w / 2 + 7, -d / 2 + 8, w - 14, d - 14))
            p.drawEllipse(QPointF(0, 2), 1.5, 1.5)
        elif c == 'bath':
            if max(w, d) >= 1.4 * min(w, d):
                inner = self.rect(6)
                r = min(inner.width(), inner.height()) * 0.45
                p.drawRoundedRect(inner, r, r)
            else:
                p.drawLine(QLineF(-w / 2, -d / 2, w / 2, d / 2))
                p.drawLine(QLineF(w / 2, -d / 2, -w / 2, d / 2))
                p.drawEllipse(QPointF(0, 0), 3, 3)
