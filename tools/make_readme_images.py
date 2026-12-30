"""Regenerates every picture used in the README (``docs/images/``).

It drives a hidden Room Planner window: opens the bundled templates, switches styles, opens
dialogs, runs auto-arrange, and saves screenshots and plan renders. Run it after changing the look
of the program or the templates. The 3D pictures need a graphics card, which a hidden window has no access to, so the
script starts itself a second time for those (``--3d``), in a normal window that is never shown:

    .venv/Scripts/python tools/make_readme_images.py      (Windows)
    .venv/bin/python tools/make_readme_images.py          (Linux)
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))
if '--3d' not in sys.argv:
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
if sys.platform == 'win32':
    os.environ.setdefault('QT_QPA_FONTDIR', r'C:\Windows\Fonts')   # the offscreen platform needs real fonts

import room_planner as rp  # noqa: E402
from PySide6.QtCore import QPoint, QRect, QRectF, QSettings, QSize, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap  # noqa: E402

OUT = os.path.join(ROOT, 'docs', 'images')


# ------------------------------------------------------------------ helpers
def settle(app: rp.QApplication, seconds: float = 0.15) -> None:
    """Lets Qt process pending events (layouts, repaints) for a short while."""
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()


def save(pix: QPixmap, name: str) -> None:
    """Writes ``pix`` to ``docs/images/<name>.png`` and reports it."""
    path = os.path.join(OUT, f'{name}.png')
    pix.save(path)
    print(f"  {name}.png  {pix.width()}x{pix.height()}")


def render(window: rp.MainWindow, name: str, scale: float = 1.0) -> None:
    """Saves the plan (focused room or whole floor) exactly like Save picture (PNG)."""
    window.render_png(os.path.join(OUT, f'{name}.png'), scale=scale)
    print(f'  {name}.png')


def badge(p: QPainter, at: QPoint, number: int) -> None:
    """Draws a numbered callout circle centred on ``at``."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor('#ffffff'), 2.5))
    p.setBrush(QColor('#e5484d'))
    p.drawEllipse(at, 15, 15)
    f = QFont('Segoe UI', 11)
    f.setBold(True)
    p.setFont(f)
    p.drawText(QRect(at.x() - 15, at.y() - 15, 30, 30), Qt.AlignmentFlag.AlignCenter, str(number))


def outline(p: QPainter, rect: QRect) -> None:
    """Draws a red frame around a part of the screenshot."""
    p.setPen(QPen(QColor('#e5484d'), 2.5, Qt.PenStyle.DashLine))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(rect.adjusted(2, 2, -2, -2), 6, 6)


def geometry_in(window: rp.MainWindow, widget) -> QRect:
    """The widget's rectangle in window coordinates."""
    return QRect(widget.mapTo(window, QPoint(0, 0)), widget.size())


def crop(window: rp.MainWindow, *widgets) -> QPixmap:
    """The part of the window that holds these widgets."""
    r = geometry_in(window, widgets[0])
    for w in widgets[1:]:
        r = r.united(geometry_in(window, w))
    return window.grab().copy(r)


def wait_for_arranger(app: rp.QApplication, window: rp.MainWindow) -> None:
    """Blocks until a running auto-arrange or 'Suggest layouts' has finished, then lets animations end."""
    while window.worker is not None:
        app.processEvents()
        time.sleep(0.02)
    settle(app, 1.2)


def use_scratch_settings() -> None:
    """Makes the program store its settings in a throwaway file, so your own style, labels and
    last opened plan are not changed by this script."""
    path = os.path.join(ROOT, 'tools', '.scratch-settings-3d.ini' if '--3d' in sys.argv else '.scratch-settings.ini')
    if os.path.exists(path):
        os.remove(path)
    rp.QSettings = lambda *_: QSettings(path, QSettings.Format.IniFormat)


# ------------------------------------------------------------------- shots
def homes(window: rp.MainWindow) -> None:
    """Whole-home renders for the gallery."""
    print('Homes')
    for template, name in (('Studio apartment', 'home-studio'), ('Two-bedroom apartment', 'home-two-bedroom'),
                           ('Family house', 'home-family-house')):
        window.open_template(template, confirm=False)
        window.set_style('realistic')
        render(window, name, 0.75)
    window.open_template('Two-storey house', confirm=False)
    for level, name in ((0, 'home-two-storey-ground'), (1, 'home-two-storey-first')):
        window.switch_floor(level)
        render(window, name, 0.75)
    window.open_template('Family house', confirm=False)
    window.set_style('blueprint')
    render(window, 'home-family-house-blueprint', 0.75)
    window.set_style('print')
    window.open_template('Two-bedroom apartment', confirm=False)
    render(window, 'home-two-bedroom-print', 0.75)


def styles(app: rp.QApplication, window: rp.MainWindow) -> None:
    """The same room in every drawing style, plus the label options."""
    print('Styles')
    window.open_template('Two-bedroom apartment', confirm=False)
    room = next(r for r in window.scene.rooms if r.name == 'Living room')
    window.focus_room(room)
    settle(app)
    for key in rp.THEMES:
        window.set_style(key)                       # each style with its own default labels
        render(window, f'style-{key}', 1.0)
    window.set_style('classic')
    for mode in rp.LABEL_MODES:
        window.set_label_mode(mode)
        render(window, f'labels-{mode}', 0.8)
    window.set_label_mode('full')


def main_window(app: rp.QApplication, window: rp.MainWindow) -> None:
    """The full window: plain, annotated, and focused on one room."""
    print('Window')
    window.open_template('Two-storey house', confirm=False)
    window.set_style('realistic')
    window.overview()
    window.set_tool('Furniture')
    sofa = next(f for f in window.scene.furn if f.cat == 'sofa')
    sofa.setSelected(True)
    window.view.fit_rect(window.scene.floor_bounds())
    settle(app, 0.4)
    shot = window.grab()
    save(shot, 'window')

    marked = QPixmap(shot)
    p = QPainter(marked)
    parts = [window.menuBar(), window.rail, window.panel, window.floor_tabs, window.b_save, window.view, window.inspector,
             window.statusBar()]
    for i, widget in enumerate(parts, start=1):
        r = geometry_in(window, widget)
        if widget is window.b_save:
            r = r.united(geometry_in(window, window.b_undo))
        outline(p, r)
        if i in (1, 8):
            at = QPoint(620 if i == 1 else 900, r.center().y() + (6 if i == 1 else -4))
        elif i == 2:
            at = QPoint(r.center().x(), r.center().y() + 40)
        elif i == 4:
            at = QPoint(r.right() + 90, r.center().y())
        elif i == 5:
            at = QPoint(r.left() - 22, r.center().y())
        elif i == 7:
            at = QPoint(r.left() + 6, r.bottom() - 6)
        elif i == 6:
            at = QPoint(r.left() + 26, r.bottom() - 26)
        else:
            at = QPoint(r.right() - 24, r.bottom() - 26)
        badge(p, at, i)
    p.end()
    save(marked, 'window-annotated')

    room = next(r for r in window.scene.rooms if r.name == 'Living room')
    window.set_tool('Rooms')
    window.scene.clearSelection()
    window.focus_room(room)
    settle(app, 0.4)
    save(window.grab(), 'window-focus')
    window.overview()
    window.scene.clearSelection()
    room.setSelected(True)
    settle(app, 0.3)
    save(crop(window, window.inspector), 'inspector-room')
    window.scene.clearSelection()


def room_editor(app: rp.QApplication, window: rp.MainWindow) -> None:
    """The room editor for an L-shape and for a shape of your own."""
    print('Room editor')
    size = window.size()
    window.resize(1180, 720)
    window.new_room()
    window.editor.name.setText('Living room')
    window.editor.rtype.setCurrentText('Living room')
    for i, name in enumerate(('room-dialog-l-shape', 'room-dialog-custom'), start=1):
        window.editor.shape_buttons.button(i).click()
        settle(app, 0.3)
        save(window.grab().copy(QRect(geometry_in(window, window.panel).topLeft(),
                                      geometry_in(window, window.stage).bottomRight())), name)
    window.close_editor(False)
    window.resize(size)


def openings(app: rp.QApplication, window: rp.MainWindow) -> None:
    """A room with one of each opening and its wall lengths shown."""
    print('Openings')
    plan = dict(version=2, units='cm', rooms=[dict(id=1, name='Bedroom', type='Bedroom', dims=True, x=0, y=0,
                                                   sides=[[420, 'R'], [360, 'R'], [120, 'L'], [60, 'R'],
                                                          [300, 'R'], [420, 'R']])],
                openings=[dict(id=2, room=1, edge=4, offset=40, width=90, kind='door', hinge='left', swing='in'),
                          dict(id=3, room=1, edge=0, offset=150, width=130, kind='window'),
                          dict(id=4, room=1, edge=5, offset=120, width=100, kind='doorway'),
                          dict(id=5, room=1, edge=1, offset=150, width=20, kind='outlet')],
                furniture=[])
    window.scene.load_dict(plan)
    window.set_style('classic')
    window.overview()
    room = window.scene.rooms[0]
    window.focus_room(room)
    settle(app)
    render(window, 'openings', 1.1)
    door = next(o for o in window.scene.openings if o.kind == 'door')
    window.scene.clearSelection()
    door.setSelected(True)
    settle(app, 0.3)
    save(crop(window, window.inspector), 'inspector-door')
    window.set_tool('Doors')
    save(window.grab().copy(QRect(geometry_in(window, window.panel).topLeft(), QSize(window.panel.width(), 420))), 'doors')
    window.set_style('realistic')


def furniture(app: rp.QApplication, window: rp.MainWindow) -> None:
    """Library, inspector, collisions, clearances and the effect of auto-arrange."""
    print('Furniture')
    window.open_template('My bedroom', confirm=False)
    window.set_style('realistic')
    window.set_label_mode('none')
    room = window.scene.rooms[0]
    window.focus_room(room)
    for name, cat, w, d in (('Double bed', 'bed', 140, 200), ('Nightstand', 'nightstand', 45, 40),
                            ('Nightstand', 'nightstand', 45, 40), ('Wardrobe', 'wardrobe', 100, 60),
                            ('Desk', 'desk', 120, 60), ('Office chair', 'chair', 55, 55)):
        window.scene.clearSelection()
        window._add_item(name, cat, w, d)
    settle(app, 0.5)
    render(window, 'arrange-before', 1.0)
    window.set_tool('Furniture')
    settle(app)
    save(crop(window, window.panel), 'library')
    window.b_own.setChecked(True)
    settle(app)
    save(crop(window, window.b_own, window.own), 'custom-item')
    window.b_own.setChecked(False)

    window.run_arrange(False)
    wait_for_arranger(app, window)
    render(window, 'arrange-after', 1.0)

    bed = next(f for f in window.scene.furn if f.cat == 'bed')
    window.scene.clearSelection()
    bed.setSelected(True)
    settle(app, 0.3)
    window.b_more.setChecked(True)
    settle(app, 0.3)
    save(crop(window, window.inspector), 'inspector-furniture')
    window.b_more.setChecked(False)

    window.a_clear.setChecked(True)
    window.toggle_clear(True)
    window.scene.clearSelection()
    window.scene.clear_pct = 30
    settle(app)
    render(window, 'clearances', 1.0)
    window.a_clear.setChecked(False)
    window.toggle_clear(False)
    window.scene.clear_pct = 14

    desk = next(f for f in window.scene.furn if f.cat == 'desk')
    old = desk.pos()
    desk.setPos(bed.pos())
    window.scene.update_collisions()
    settle(app)
    render(window, 'collision', 1.0)
    desk.setPos(old)
    window.scene.update_collisions()

    window.run_arrange(True)
    wait_for_arranger(app, window)
    save(crop(window, window.panel), 'layouts')
    window.set_tool('Look')
    settle(app)
    save(crop(window, window.panel), 'look')
    window.set_tool('Rooms')


def realistic(app: rp.QApplication, window: rp.MainWindow) -> None:
    """The realistic-style options, floor materials and decor items."""
    print('Realistic')
    window.open_template('Two-storey house', confirm=False)
    window.set_style('realistic')
    window.set_label_mode('none')
    room = next(r for r in window.scene.rooms if r.name == 'Living room')
    window.focus_room(room)
    settle(app)
    for textures, light, name in ((False, False, 'realistic-plain'), (True, False, 'realistic-textures'),
                                  (True, True, 'realistic-light')):
        window.set_realistic('textures', textures)
        window.set_realistic('window_light', light)
        render(window, name, 1.0)
    window.set_realistic('textures', False)
    window.set_realistic('window_light', False)

    # one small room per floor material, side by side
    rooms, furniture = [], []
    for i, key in enumerate(rp.FLOOR_MATERIALS):
        if key == 'auto':
            continue
        name = rp.FLOOR_MATERIALS[key]
        rooms.append(dict(id=10 + i, name=name, type=name, material=key,
                          sides=[[230, 'R'], [150, 'R'], [230, 'R'], [150, 'R']], x=(i - 1) * 240, y=0))
    window.scene.load_dict(dict(version=3, units='cm', rooms=rooms, openings=[], furniture=[]))
    window.overview()
    window.set_realistic('textures', True)
    render(window, 'floor-materials', 0.7)

    # the decor items
    plan = dict(version=3, units='cm', rooms=[dict(id=1, name='Decor', type='Living room', material='oak',
                                                   sides=[[560, 'R'], [170, 'R'], [560, 'R'], [170, 'R']], x=0, y=0)],
                openings=[], furniture=[])
    x = 45
    for i, (name, cat, w, d) in enumerate(p for p in rp.PRESETS if p[1] in ('plant', 'lamp', 'side_table', 'mirror',
                                                                           'basket')):
        plan['furniture'].append(dict(id=100 + i, room=1, name=name, cat=cat, w=w, d=d, x=x, y=85, rot=0))
        x += max(w, 45) + 32
    window.scene.load_dict(plan)
    window.overview()
    window.set_label_mode('none')
    render(window, 'decor', 1.1)
    window.set_realistic('textures', False)
    window.set_label_mode('none')


def features(app: rp.QApplication, window: rp.MainWindow) -> None:
    """Floors, measuring, diagonal arranging and printing."""
    print('Features')
    from PySide6.QtCore import QPointF
    from PySide6.QtPdf import QPdfDocument

    window.open_template('Two-storey house', confirm=False)
    window.set_style('classic')
    window.switch_floor(1)
    window.overview()
    settle(app, 0.4)
    save(window.grab().copy(QRect(geometry_in(window, window.plan_name).topLeft(),
                                  geometry_in(window, window.view).bottomRight())), 'floors')

    room = next(r for r in window.scene.rooms if r.name == 'Main bedroom')
    window.focus_room(room)
    window.toggle_measure(True)
    bed = next(f for f in window.scene.furn if f.cat == 'bed' and f.room_id == room.rid)
    wardrobe = next(f for f in window.scene.furn if f.cat == 'wardrobe' and f.room_id == room.rid)
    window.scene.measure.set_points(QPointF(bed.x(), bed.y()), QPointF(wardrobe.x(), wardrobe.y()))
    settle(app, 0.3)
    save(window.view.grab(), 'measure')
    window.toggle_measure(False)

    window.switch_floor(0)
    window.overview()
    window.set_tool('Print')
    settle(app, 0.4)
    save(window.grab(), 'print')
    window.set_tool('Rooms')

    pdf = os.path.join(ROOT, 'tools', '.scratch.pdf')
    window.write_pdf(pdf, dict(paper='A4', style='print', all_floors=True, dims=True), 'Two-storey house')
    doc = QPdfDocument()
    doc.load(pdf)
    size = doc.pagePointSize(0)
    doc.render(0, QSize(int(size.width() * 1.4), int(size.height() * 1.4))).save(os.path.join(OUT, 'pdf-page.png'))
    doc.close()                                  # the file may stay locked until exit; it is git-ignored
    print('  pdf-page.png')

    # the same living room arranged straight and with diagonal placements
    window.open_template('Two-bedroom apartment', confirm=False)
    window.set_style('realistic')
    room = next(r for r in window.scene.rooms if r.name == 'Living room')
    window.focus_room(room)
    for i, (name, cat, w, d) in enumerate((('Floor lamp', 'lamp', 40, 40), ('Plant, large', 'plant', 50, 50))):
        window._add_item(name, cat, w, d)
    for diagonal, name in ((False, 'arrange-straight'), (True, 'arrange-diagonal')):
        window.any_angle.setChecked(diagonal)
        window.run_arrange(False)
        wait_for_arranger(app, window)
        render(window, name, 0.9)
    window.any_angle.setChecked(False)


def three_d(app: rp.QApplication, window: rp.MainWindow) -> None:
    """The 3D pictures. Runs in the second start of this script."""
    print('3D')
    window.open_template('Two-storey house', confirm=False)
    window.set_style('realistic')
    window.set_tool('3D')
    settle(app, 0.4)
    if not window.view3d.detailed:
        print('  no OpenGL 3.3 here: the 3D pictures are not changed')
        return
    save(window.grab(), 'window-3d')
    view, cam = window.view3d, window.view3d.camera

    def shot(name: str) -> None:
        view.image(1400, 900, plain=True).save(os.path.join(OUT, f'{name}.png'))
        print(f'  {name}.png')
    shot('3d-preview')
    window.walls_box.setCurrentIndex(window.walls_box.findData('low'))
    cam.yaw, cam.pitch = 150.0, 34.0
    shot('3d-low-walls')
    window.walls_box.setCurrentIndex(window.walls_box.findData('open'))
    window.open_template('Two-bedroom apartment', confirm=False)
    window.toggle_walk()
    shot('3d-walk')


def main() -> None:
    """Creates ``docs/images`` and renders every picture."""
    os.makedirs(OUT, exist_ok=True)
    use_scratch_settings()
    app = rp.QApplication([])
    app.setFont(QFont('Segoe UI' if sys.platform == 'win32' else 'DejaVu Sans', 9))
    rp.apply_dark(app)
    window = rp.MainWindow()
    window.resize(1440, 900)
    if '--3d' in sys.argv:
        window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    window.show()
    settle(app, 0.5)
    if '--3d' in sys.argv:
        three_d(app, window)
        window.dirty = False
        window.close()
        return
    other = subprocess.Popen([sys.executable, os.path.abspath(__file__), '--3d'],
                             env={k: v for k, v in os.environ.items() if k != 'QT_QPA_PLATFORM'})
    homes(window)
    styles(app, window)
    main_window(app, window)
    room_editor(app, window)
    openings(app, window)
    furniture(app, window)
    realistic(app, window)
    features(app, window)
    window.dirty = False
    window.close()
    if other.wait():
        raise SystemExit('The 3D pictures failed, see above')


if __name__ == '__main__':
    main()
