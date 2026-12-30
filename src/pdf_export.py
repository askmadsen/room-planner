"""Print to PDF: one page per floor at a standard scale, with a title block and a scale bar."""
from __future__ import annotations

import datetime as dt

from PySide6.QtCore import QMarginsF, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen
from PySide6.QtWidgets import QCheckBox, QComboBox, QVBoxLayout, QWidget

from ui import fields

SCALES = (20, 50, 100, 200, 500)
"""Standard drawing scales (1:N), tried from the most detailed."""


class PrintOptions(QWidget):
    """Paper size, style, which floors, and whether to print wall lengths."""

    changed = Signal()

    def __init__(self, styles: dict[str, str]):
        super().__init__()
        self.paper, self.style_box, self.floors = QComboBox(), QComboBox(), QComboBox()
        self.paper.addItems(['A4', 'A3'])
        for key, name in styles.items():
            self.style_box.addItem(name, key)
        self.style_box.setCurrentIndex(max(0, self.style_box.findData('print')))
        self.dims = QCheckBox('Wall lengths')
        self.dims.setChecked(True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(11)
        lay.addLayout(fields(('Paper', self.paper), ('Drawing style', self.style_box), ('Floors', self.floors, True)))
        lay.addWidget(self.dims)
        self.set_floors(1)
        for box in (self.paper, self.style_box, self.floors):
            box.currentIndexChanged.connect(lambda *_: self.changed.emit())
        self.dims.toggled.connect(lambda *_: self.changed.emit())

    def set_floors(self, count: int) -> None:
        """Offers all floors when the plan has more than one."""
        every = self.floors.currentData()
        self.floors.blockSignals(True)
        self.floors.clear()
        self.floors.addItem('This floor', False)
        if count > 1:
            self.floors.addItem(f'All {count} floors, one page each', True)
            self.floors.setCurrentIndex(0 if every is False and self.floors.property('seen') == count else 1)
        self.floors.setProperty('seen', count)
        self.floors.setEnabled(count > 1)
        self.floors.blockSignals(False)

    def values(self) -> dict:
        """The chosen options: ``paper``, ``style``, ``all_floors``, ``dims``."""
        return dict(paper=self.paper.currentText(), style=self.style_box.currentData(),
                    all_floors=bool(self.floors.currentData()), dims=self.dims.isChecked())


def pick_scale(width_cm: float, height_cm: float, page_mm: QRectF) -> int:
    """The most detailed standard scale at which the plan fits the drawing area.

    Args:
        width_cm: Plan width in centimetres.
        height_cm: Plan height in centimetres.
        page_mm: Drawing area on paper, in millimetres.

    Returns:
        N of the scale 1:N (the largest in ``SCALES`` if nothing fits).
    """
    for n in SCALES:
        if width_cm * 10 / n <= page_mm.width() and height_cm * 10 / n <= page_mm.height():
            return n
    return SCALES[-1]


def export_pdf(path: str, scene, pages: list[tuple[str, QRectF]], title: str, paper: str = 'A4') -> list[int]:
    """Writes the PDF.

    The caller prepares the scene for each page (floor shown, style, wall lengths) through the
    ``pages`` list and the ``scene.prepare_page(index)`` hook.

    Args:
        path: Output file.
        scene: The planner scene; must offer ``prepare_page(i)`` and ``render(...)``.
        pages: ``(page title, plan rectangle in cm)`` per page.
        title: Plan name for the title block.
        paper: ``'A4'`` or ``'A3'``.

    Returns:
        The scale (N of 1:N) used on each page.
    """
    writer = QPdfWriter(path)
    writer.setResolution(300)
    writer.setTitle(title)
    writer.setCreator('Room Planner')
    scales: list[int] = []
    p: QPainter | None = None
    for i, (page_title, rect) in enumerate(pages):
        layout = _layout(rect, paper)
        writer.setPageLayout(layout)
        if p is None:
            p = QPainter(writer)
        else:
            writer.newPage()
        scene.prepare_page(i)
        scales.append(_page(p, scene, layout, writer.resolution(), page_title, rect, title))
    if p is not None:
        p.end()
    return scales


def _layout(rect: QRectF, paper: str) -> QPageLayout:
    """The paper, turned the way the plan fits best."""
    return QPageLayout(QPageSize(QPageSize.PageSizeId.A3 if paper == 'A3' else QPageSize.PageSizeId.A4),
                       QPageLayout.Orientation.Landscape if rect.width() >= rect.height() else QPageLayout.Orientation.Portrait,
                       QMarginsF(12, 12, 12, 12), QPageLayout.Unit.Millimeter)


def _page(p: QPainter, scene, layout: QPageLayout, dpi: float, page_title: str, rect: QRectF, title: str) -> int:
    """Draws one page and returns its scale."""
    mm = dpi / 25.4                                            # device pixels per millimetre
    full = layout.paintRect(QPageLayout.Unit.Millimeter)
    area = QRectF(0, 0, full.width(), full.height() - 22)      # leave room for the title block
    n = pick_scale(rect.width(), rect.height(), area)
    w_mm, h_mm = rect.width() * 10 / n, rect.height() * 10 / n
    target = QRectF((area.width() - w_mm) / 2 * mm, (area.height() - h_mm) / 2 * mm, w_mm * mm, h_mm * mm)
    scene.text_scale = dpi / 96                                # room tags and wall lengths: screen size → print size
    try:
        scene.render(p, target, rect)
    finally:
        scene.text_scale = 1.0
    _title_block(p, mm, full, page_title, title, n)
    return n


def preview(scene, page_title: str, rect: QRectF, title: str, paper: str, dpi: float = 130) -> tuple[QImage, int]:
    """One page as a picture, exactly as it is printed, and its scale."""
    layout = _layout(rect, paper)
    sheet, area = layout.fullRect(QPageLayout.Unit.Millimeter), layout.paintRect(QPageLayout.Unit.Millimeter)
    mm = dpi / 25.4
    img = QImage(round(sheet.width() * mm), round(sheet.height() * mm), QImage.Format.Format_RGB32)
    img.fill(QColor('white'))
    p = QPainter(img)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    p.translate(area.x() * mm, area.y() * mm)
    n = _page(p, scene, layout, dpi, page_title, rect, title)
    p.end()
    return img, n


def _title_block(p: QPainter, mm: float, full: QRectF, page_title: str, title: str, n: int) -> None:
    """Draws the title, date, scale and a scale bar at the bottom of the page."""
    y = (full.height() - 16) * mm
    p.setPen(QPen(QColor('#222222'), 0.3 * mm))
    p.drawLine(QPointF(0, y), QPointF(full.width() * mm, y))
    f = QFont('Arial')
    f.setPixelSize(int(4.2 * mm))
    f.setBold(True)
    p.setFont(f)
    p.drawText(QRectF(0, y + 2 * mm, full.width() * mm * 0.6, 7 * mm), Qt.AlignmentFlag.AlignLeft, page_title)
    f.setBold(False)
    f.setPixelSize(int(3.2 * mm))
    p.setFont(f)
    p.drawText(QRectF(0, y + 8.5 * mm, full.width() * mm * 0.6, 6 * mm), Qt.AlignmentFlag.AlignLeft,
               f'{title} · {dt.date.today():%d %b %Y} · Room Planner')
    # scale bar: whole metres, about 5 cm long on paper
    metres = max(1, round(50 * n / 1000))
    bar = metres * 1000 / n * mm
    x1 = full.width() * mm
    x0 = x1 - bar
    by = y + 6 * mm
    for k in range(metres):
        seg = QRectF(x0 + k * bar / metres, by, bar / metres, 2.2 * mm)
        p.fillRect(seg, QColor('#222222') if k % 2 == 0 else QColor('#ffffff'))
        p.drawRect(seg)
    p.drawText(QRectF(x0 - 30 * mm, by - 5 * mm, 30 * mm + bar, 4 * mm), Qt.AlignmentFlag.AlignRight,
               f'Scale 1:{n}  ·  {metres} m')
