"""The look of the program (dark, with icons down the left side) and small building blocks for its panels."""
from __future__ import annotations

import json

from PySide6.QtCore import QByteArray, QElapsedTimer, QMimeData, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
                               QScrollArea, QToolButton, QVBoxLayout, QWidget)

ACCENT = '#5aa2ff'
BAD = '#ff7b7f'
SOFT = '#a5adba'
BG, CARD, LINE, TINT = '#1b1d22', '#25282f', '#383d47', '#2a3547'
FURNITURE_MIME = 'application/x-room-planner-furniture'

ICONS = {
    'Rooms': 'M4 4h16v16H4zM4 12h9M13 4v8', 'Doors': 'M5 21V4h9v17M3 21h18M14 6l5 2v13',
    'Furniture': 'M4 12V8a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v4M3 12h18v5H3zM5 17v2M19 17v2',
    'Arrange': 'M12 3v6M12 15v6M3 12h6M15 12h6M9 9h6v6H9z',
    'Measure': 'M3 16 16 3l5 5L8 21zM8 11l2 2M11 8l2 2M14 5l2 2',
    '3D': 'M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9', 'Print': 'M7 8V3h10v5M5 8h14v8H5zM7 14h10v7H7z',
    'Look': 'M12 3a9 9 0 1 0 0 18c2 0 1-3 3-3h3a3 3 0 0 0 3-3c0-7-4-12-9-12zM8 9h.01M13 7h.01M7 14h.01',
    'Undo': 'M9 14 4 9l5-5M4 9h10a6 6 0 0 1 0 12h-3', 'Redo': 'M15 14l5-5-5-5M20 9H10a6 6 0 0 0 0 12h3',
    'Close': 'M6 6l12 12M18 6 6 18', 'door': 'M4 20h4M20 20h-4M8 20V6M8 6a14 14 0 0 1 12 14',
    'doorway': 'M3 14h5v4H3zM16 14h5v4h-5zM10 16h.01M14 16h.01', 'window': 'M3 9h18v6H3zM3 12h18',
    'outlet': 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM9 10v3M15 10v3', 'Rectangle': 'M4 6h16v12H4z',
    'L-shape': 'M4 5h16v7h-7v7H4z', 'Custom': 'M4 5h16v8l-5 6H4z', 'TurnLeft': 'M5 4v5h5M5.5 9A8 8 0 1 1 4 14',
    'TurnRight': 'M19 4v5h-5M18.5 9A8 8 0 1 0 20 14',
}


def icon(name: str, color: str = '#eef0f4', size: int = 24) -> QIcon:
    """One of the line drawings above as an icon."""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.9" '
           f'stroke-linecap="round" stroke-linejoin="round"><path d="{ICONS[name]}"/></svg>')
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    QSvgRenderer(QByteArray(svg.encode())).render(p, QRectF(0, 0, size * 2, size * 2))
    p.end()
    pm.setDevicePixelRatio(2)
    return QIcon(pm)


QSS = f"""
QMainWindow, QDialog {{ background: {BG}; }}
QWidget {{ color: #eef0f4; font-size: 14px; }}
QLabel {{ background: transparent; }}
QLabel#title {{ font-size: 20px; font-weight: 650; }}
QLabel#sub {{ font-size: 15px; font-weight: 650; padding-top: 6px; }}
QLabel#soft {{ color: {SOFT}; font-size: 13px; }}
QLabel#toast {{ background: #eef0f4; color: #14161a; border-radius: 8px; padding: 11px 18px; font-weight: 600; }}
QFrame#rail, QFrame#panel {{ background: {CARD}; border: none; border-right: 1px solid {LINE}; }}
QFrame#top {{ background: {BG}; border: none; border-bottom: 1px solid {LINE}; }}
QFrame#inspector {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 10px; }}
QPushButton, QToolButton {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 8px; padding: 7px 12px;
             font-weight: 600; }}
QPushButton:hover, QToolButton:hover {{ background: #30343d; border-color: #4a505c; }}
QPushButton:pressed, QToolButton:pressed {{ background: {TINT}; }}
QPushButton:disabled, QToolButton:disabled {{ color: #6b7280; }}
QPushButton:focus, QToolButton:focus {{ border-color: {ACCENT}; }}
QPushButton#primary {{ background: {ACCENT}; border-color: {ACCENT}; color: #0a1a30; }}
QPushButton#primary:hover {{ background: #7cb5ff; }}
QPushButton#primary:disabled {{ background: #3d5474; border-color: #3d5474; color: #aeb9c8; }}
QPushButton:checked, QToolButton:checked {{ background: {TINT}; border-color: {ACCENT}; }}
QToolButton#rail {{ background: transparent; border: none; color: {SOFT}; font-size: 12px; font-weight: 600; padding: 8px 0 6px 0; }}
QToolButton#rail:hover {{ background: #2e323a; }}
QToolButton#rail:checked {{ background: {TINT}; color: #ffffff; }}
QToolButton#rail:focus {{ border: 1px solid {ACCENT}; }}
QToolButton#plain {{ background: transparent; border-color: transparent; padding: 6px; }}
QToolButton#plain:hover {{ background: #30343d; }}
QLineEdit, QDoubleSpinBox, QSpinBox, QComboBox {{ background: {BG}; border: 1px solid {LINE}; border-radius: 7px;
             padding: 6px 9px; min-height: 20px; selection-background-color: {ACCENT}; selection-color: #0a1a30; }}
QLineEdit:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QLineEdit:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{ color: #6b7280; }}
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 22px; border: none; background: transparent; }}
QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover {{ background: {TINT}; }}
QDoubleSpinBox::up-arrow {{ image: url(ARROW_UP); width: 12px; height: 12px; }}
QDoubleSpinBox::down-arrow, QComboBox::down-arrow {{ image: url(ARROW_DOWN); width: 12px; height: 12px; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QListWidget, QTreeWidget, QTableWidget {{ background: transparent; border: none; outline: none; }}
QListWidget::item {{ padding: 9px 8px; border-radius: 7px; }}
QListWidget::item:hover {{ background: #2e323a; }}
QListWidget::item:selected {{ background: {TINT}; color: white; }}
QListWidget#tiles::item {{ background: {BG}; border: 1px solid {LINE}; margin: 3px; padding: 6px 1px 3px 1px; font-size: 12px; }}
QListWidget#tiles::item:hover {{ border-color: {ACCENT}; background: {TINT}; }}
QListWidget#messages::item {{ padding: 4px 0; }}
QTableWidget {{ border: 1px solid {LINE}; border-radius: 7px; gridline-color: {LINE}; }}
QTableWidget QDoubleSpinBox, QTableWidget QComboBox {{ border: none; border-radius: 0; background: transparent; }}
QHeaderView::section {{ background: {CARD}; border: none; padding: 5px; color: {SOFT}; }}
QTabBar::tab {{ background: transparent; border-radius: 7px; padding: 7px 14px; margin-right: 3px; color: {SOFT}; font-weight: 600; }}
QTabBar::tab:selected {{ background: {TINT}; color: white; }}
QTabBar::tab:hover:!selected {{ background: #2e323a; }}
QCheckBox {{ spacing: 9px; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border: 2px solid {SOFT}; border-radius: 5px; background: {BG}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; image: url(CHECK); }}
QCheckBox::indicator:disabled {{ border-color: #4a505c; }}
QCheckBox:focus {{ color: {ACCENT}; }}
QStatusBar {{ background: {BG}; color: {SOFT}; border-top: 1px solid {LINE}; }}
QStatusBar QLabel {{ color: {SOFT}; font-size: 13px; padding: 0 6px; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: #4a505c; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QMenuBar {{ background: {BG}; color: {SOFT}; font-size: 13px; }}
QMenuBar::item {{ padding: 4px 10px; background: transparent; }}
QMenuBar::item:selected, QMenu::item:selected {{ background: {TINT}; color: white; }}
QMenu {{ background: {CARD}; border: 1px solid {LINE}; padding: 4px; }}
QMenu::item {{ padding: 6px 26px 6px 22px; }}
QMenu::item:disabled {{ color: #6b7280; }}
QMenu::separator {{ height: 1px; background: {LINE}; margin: 4px 8px; }}
QToolTip {{ background: #30343d; color: #eef0f4; border: 1px solid #4a505c; padding: 5px; }}
"""


def apply_look(app, picture) -> None:
    """Gives the whole program the dark look.

    Args:
        app: The application.
        picture: Gives the full path of ``check.png``, ``up.png`` and ``down.png``.
    """
    app.setStyle('Fusion')
    pal, role = QPalette(), QPalette.ColorRole
    for r, c in ((role.Window, BG), (role.WindowText, '#eef0f4'), (role.Base, BG), (role.AlternateBase, CARD),
                 (role.Text, '#eef0f4'), (role.Button, CARD), (role.ButtonText, '#eef0f4'), (role.Highlight, ACCENT),
                 (role.HighlightedText, '#0a1a30'), (role.ToolTipBase, '#30343d'), (role.ToolTipText, '#eef0f4'),
                 (role.PlaceholderText, '#8b94a3')):
        pal.setColor(r, QColor(c))
    app.setPalette(pal)
    sheet = QSS
    for name, file in (('CHECK', 'check.png'), ('ARROW_UP', 'up.png'), ('ARROW_DOWN', 'down.png')):
        sheet = sheet.replace(name, '"' + picture(file).replace('\\', '/') + '"')
    app.setStyleSheet(sheet)


def label(text: str = '', kind: str = '') -> QLabel:
    """A text. ``kind``: ``title``, ``sub`` or ``soft``."""
    w = QLabel(text)
    w.setObjectName(kind)
    w.setWordWrap(kind != 'title')
    return w


def button(text: str, slot, primary: bool = False, tip: str = '') -> QPushButton:
    """A push button."""
    b = QPushButton(text)
    b.clicked.connect(lambda *_: slot())
    b.setToolTip(tip)
    if primary:
        b.setObjectName('primary')
    return b


def row(*widgets, spacing: int = 8) -> QHBoxLayout:
    """Widgets next to each other, equally wide."""
    lay = QHBoxLayout()
    lay.setSpacing(spacing)
    for w in widgets:
        lay.addWidget(w, 1)
    return lay


def fields(*items) -> QGridLayout:
    """Fields with their name above, two to a line. An item is ``(name, widget)`` or ``(name, widget, True)`` for a full line."""
    g = QGridLayout()
    g.setHorizontalSpacing(10)
    g.setVerticalSpacing(3)
    line = col = 0
    for name, w, *wide in items:
        span = 2 if wide and wide[0] else 1
        if col + span > 2:
            line, col = line + 1, 0
        cap = label(name, 'soft')
        cap.setBuddy(w)
        w.setAccessibleName(name)
        w.setProperty('caption', cap)
        w.setMinimumWidth(40)
        if isinstance(w, QComboBox):                    # a long choice must not make the panel wider
            w.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            w.setMinimumContentsLength(4)
        g.addWidget(cap, line * 2, col, 1, span)
        g.addWidget(w, line * 2 + 1, col, 1, span)
        g.setRowMinimumHeight(line * 2, 20)
        col += span
        if col >= 2:
            line, col = line + 1, 0
    g.setColumnStretch(0, 1)
    g.setColumnStretch(1, 1)
    return g


def show_field(w: QWidget, on: bool) -> None:
    """Shows or hides a field together with its name."""
    w.setVisible(on)
    w.property('caption').setVisible(on)


class Page(QScrollArea):
    """A panel that scrolls when the window is low. Add things to ``box``."""

    def __init__(self, title: str = '', margins: int = 18):
        super().__init__()
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        self.box = QVBoxLayout(inner)
        self.box.setContentsMargins(margins, margins, margins, margins)
        self.box.setSpacing(11)
        self.heading = label(title, 'title')
        self.head = QHBoxLayout()
        self.head.addWidget(self.heading, 1)
        self.box.addLayout(self.head)
        self.setWidget(inner)

    def add(self, *things) -> None:
        """Adds widgets and layouts below each other."""
        for t in things:
            self.box.addWidget(t) if isinstance(t, QWidget) else self.box.addLayout(t)


class Tiles(QListWidget):
    """The furniture library as pictures. Click a piece to add it, or drag it onto the plan."""

    chosen = Signal(dict)

    def __init__(self):
        super().__init__()
        self.setObjectName('tiles')
        self.setViewMode(QListWidget.ViewMode.IconMode)
        self.setMovement(QListWidget.Movement.Snap)
        self.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.setUniformItemSizes(True)
        self.setWordWrap(True)
        self.setIconSize(QSize(72, 52))
        self.setGridSize(QSize(94, 134))
        self.setDragEnabled(True)
        self.setAcceptDrops(False)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.itemClicked.connect(self._clicked)
        self._last, self._clock = None, QElapsedTimer()

    def add(self, data: dict, picture: QIcon, text: str) -> None:
        """Adds a tile. ``data`` is handed back when it is chosen or dropped."""
        it = QListWidgetItem(picture, text)
        it.setData(Qt.ItemDataRole.UserRole, data)
        it.setTextAlignment(Qt.AlignmentFlag.AlignHCenter)
        it.setSizeHint(QSize(92, 132))
        it.setToolTip('Click to add it to the room, or drag it onto the plan')
        self.addItem(it)

    def _clicked(self, it) -> None:
        if self._last is it and self._clock.isValid() and self._clock.elapsed() < 400:
            return                                                     # a double click adds one piece, not two
        self._last = it
        self._clock.restart()
        self.chosen.emit(it.data(Qt.ItemDataRole.UserRole))

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space) and self.currentItem():
            self.chosen.emit(self.currentItem().data(Qt.ItemDataRole.UserRole))
        else:
            super().keyPressEvent(e)

    def supportedDropActions(self):
        return Qt.DropAction.CopyAction

    def mimeTypes(self):
        return [FURNITURE_MIME]

    def mimeData(self, items):
        m = QMimeData()
        m.setData(FURNITURE_MIME, json.dumps(items[0].data(Qt.ItemDataRole.UserRole)).encode())
        return m


class Rail(QFrame):
    """The tools down the left side."""

    chosen = Signal(str)

    def __init__(self, tools: list[tuple[str, str]], last: tuple[str, str]):
        super().__init__()
        self.setObjectName('rail')
        self.setFixedWidth(84)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 10, 6, 10)
        lay.setSpacing(3)
        self.buttons: dict[str, QToolButton] = {}
        for i, (name, tip) in enumerate([*tools, last]):
            if i == len(tools):
                lay.addStretch(1)
            b = QToolButton()
            b.setObjectName('rail')
            b.setIcon(icon(name))
            b.setIconSize(QSize(24, 24))
            b.setText(name)
            b.setToolTip(tip)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setCheckable(True)
            b.setFixedSize(72, 58)
            b.clicked.connect(lambda _=False, n=name: self.chosen.emit(n))
            lay.addWidget(b)
            self.buttons[name] = b


class Toast(QLabel):
    """A short message at the bottom of its parent. Goes away by itself."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName('toast')
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.hide)
        self.hide()

    def say(self, text: str, ms: int = 4500) -> None:
        """Shows a message."""
        self.setText(text)
        self.setWordWrap(False)
        room = self.parentWidget().width() - 40
        if self.sizeHint().width() > room:
            self.setWordWrap(True)
            self.setFixedWidth(max(200, room))
        else:
            self.setMinimumWidth(0)
            self.setMaximumWidth(16777215)
        self.adjustSize()
        self.move((self.parentWidget().width() - self.width()) // 2, self.parentWidget().height() - self.height() - 22)
        self.show()
        self.raise_()
        self.timer.start(ms)
