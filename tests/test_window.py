"""Uses the whole window the way a person does, without showing it."""
from __future__ import annotations

import os

import pytest
from PySide6.QtCore import QPoint, QPointF, QRectF, QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

import room_planner as rp
from gl_view import Camera, Scene3D, pick
from view3d import build_scene


@pytest.fixture
def window(tmp_path, monkeypatch):
    """A fresh window with one empty room, and its own settings."""
    QApplication.instance() or QApplication([])
    path = str(tmp_path / 'settings.ini')
    monkeypatch.setattr(rp, 'QSettings', lambda *a: QSettings(path, QSettings.Format.IniFormat))
    w = rp.MainWindow()
    w.resize(1200, 760)
    w.show()
    w.new_project(confirm=False)
    yield w
    w.dirty = False
    w.close()


def rooms(w):
    return [r.name for r in w.scene.rooms]


def test_every_tool_opens_and_marks_its_button(window):
    for name, page in window.tool_pages.items():
        window.rail.buttons[name].click()
        assert window.pages.currentWidget() is page
        assert [n for n, b in window.rail.buttons.items() if b.isChecked()] == [name]
    window.rail.buttons['Look'].click()                         # the open tool again: the panel makes room for the plan
    assert not window.panel.isVisible()
    window.rail.buttons['Rooms'].click()
    assert window.panel.isVisible()


def test_new_room_in_three_shapes(window):
    window.new_room()
    assert window.stage.currentWidget() is window.room_preview
    e = window.editor
    e.name.setText('Office')
    e.p_w.set_cm(350)
    e.fill_from_params()
    e.b_ok.click()
    assert rooms(window)[-1] == 'Office' and window.scene.rooms[-1].area() == pytest.approx(350 * 300)
    assert window.stage.currentWidget() is window.view

    window.new_room()
    e.shape_buttons.button(1).click()
    assert not e.notch.isHidden() and e.b_ok.isEnabled()
    e.b_ok.click()
    assert len(window.scene.rooms[-1].sides) == 6

    window.new_room()
    e.shape_buttons.button(2).click()
    e.table.cellWidget(0, 0).setValue(700)                      # the last wall does not meet the first any more
    assert not e.b_ok.isEnabled()
    e.done.emit(True)                                           # nothing half-finished is added
    assert window.pages.currentWidget() is e
    n = len(window.scene.rooms)
    window.set_tool('Doors')                                    # leaving the editor is the same as Cancel
    assert len(window.scene.rooms) == n and window.stage.currentWidget() is window.view


def test_change_the_shape_of_a_room_and_undo(window):
    r = window.scene.rooms[0]
    before = r.area()
    r.setSelected(True)
    window.edit_room()
    assert window.editor.name.text() == r.name and window.editor.b_ok.text() == 'Save'
    window.editor.p_l.set_cm(500)
    window.editor.fill_from_params()
    window.editor.b_ok.click()
    assert window.scene.rooms[0].area() != before
    window.undo()
    assert window.scene.rooms[0].area() == before


def test_library_click_drop_search_and_own_size(window):
    window.set_tool('Furniture')
    window.search.setText('sofa')
    shown = [i for i in range(window.lib.count()) if not window.lib.item(i).isHidden()]
    assert 0 < len(shown) < 6
    window.lib.itemClicked.emit(window.lib.item(shown[0]))
    window.lib.itemClicked.emit(window.lib.item(shown[0]))      # a double click adds one
    assert len(window.scene.furn) == 1
    b = window.scene.room_bounds(window.scene.rooms[0])
    window.drop_furniture(dict(name='Desk', cat='desk', w=140, d=70), b.center().x(), b.center().y())
    assert window.scene.furn[-1].name == 'Desk' and b.contains(window.scene.furn[-1].pos())
    window.drop_furniture(dict(name='Desk', cat='desk', w=140, d=70), b.right() + 900, 0)
    assert len(window.scene.furn) == 2 and window.toast.isVisible()
    window.b_own.click()
    window.c_name.setText('Piano')
    window.add_custom()
    assert window.scene.furn[-1].name == 'Piano'


def test_panel_for_furniture_changes_everything(window):
    window._add_item('Desk', 'desk', 140, 70)
    f = window.scene.furn[0]
    assert window.inspector.isVisible() and window.inspector_page.heading.text() == 'Desk'
    for spin, value, get in ((window.f_w, 150, lambda: f.w), (window.f_d, 80, lambda: f.d), (window.f_front, 95, lambda: f.eff('front')),
                             (window.f_side, 15, lambda: f.eff('side'))):
        spin.setValue(value)
        assert get() == value
    window.f_rot.setValue(90)
    assert f.rotation() == 90
    window.f_lock.click()
    assert f.locked
    window.b_more.setChecked(True)
    assert window.f_name.isVisible()
    window.f_name.setText('My desk')
    window.f_name.editingFinished.emit()
    assert f.name == 'My desk'
    window.scene.clearSelection()
    assert not window.inspector.isVisible() and window.view.covered == 0


def test_doors_windows_and_their_panel(window):
    r = window.scene.rooms[0]
    window.set_tool('Doors')
    window.pick_room(r.rid)
    assert not window.inspector.isVisible()                     # the room is only the place to put things here
    n = len(window.scene.openings)
    for kind in ('door', 'doorway', 'window', 'outlet'):
        window.scene.clearSelection()
        window.pick_room(r.rid)
        window.add_opening(kind)
        assert window.scene.openings[-1].kind == kind and window.inspector.isVisible()
        assert window.o_hinge.isVisible() == (kind == 'door')
    assert len(window.scene.openings) == n + 4
    window.scene.delete_selected()
    assert len(window.scene.openings) == n + 3


def test_panel_waits_for_the_mouse_and_the_plan_does_not_jump(window):
    window._add_item('Desk', 'desk', 140, 70)
    window.scene.clearSelection()
    window.view.fit_rect(window.scene.floor_bounds())
    f, port = window.scene.furn[0], window.view.viewport()
    at = window.view.mapFromScene(f.pos())
    place = window.view.horizontalScrollBar().value()
    QTest.mousePress(port, Qt.MouseButton.LeftButton, pos=at)
    assert window.view.horizontalScrollBar().value() == place
    QTest.mouseMove(port, at + QPoint(30, 20))
    QTest.mouseRelease(port, Qt.MouseButton.LeftButton, pos=at + QPoint(30, 20))
    assert f.isSelected() and window.inspector.isVisible()


def test_escape_and_whole_floor_leave_a_room(window):
    r = window.scene.rooms[0]
    window.focus_room(r)
    assert window.b_whole.isVisible() and window.inspector.isVisible()
    right = window.view.mapFromScene(window.scene.room_bounds(r).topRight()).x()
    assert right < window.inspector.geometry().left()
    window.close_inspector()
    assert not window.inspector.isVisible() and window.scene.focus is r
    window.b_whole.click()
    assert window.scene.focus is None and not window.b_whole.isVisible()


def test_print_page_shows_the_paper_and_puts_the_plan_back(window, tmp_path, monkeypatch):
    window.add_floor()
    window.scene.add_room('Attic', 'Bedroom', [[400, 'R'], [300, 'R'], [400, 'R'], [300, 'R']])
    window._add_item('Desk', 'desk', 140, 70)
    style, level = window.scene.theme.key, window.scene.level
    window.set_tool('Print')
    window.update_paper()
    assert not window.paper.pixmap().isNull() and '1:' in window.scale_label.text()
    assert window.print_options.floors.count() == 2
    assert (window.scene.theme.key, window.scene.level) == (style, level)
    path = str(tmp_path / 'plan.pdf')
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', lambda *a: (path, ''))
    window.export_pdf()
    assert os.path.getsize(path) > 2000


def test_save_button_follows_changes(window, tmp_path, monkeypatch):
    path = str(tmp_path / 'home.json')
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', lambda *a: (path, ''))
    window._add_item('Desk', 'desk', 140, 70)
    assert window.b_save.text() == 'Save'
    window.save_file()
    assert window.b_save.text() == 'Saved' and window.plan_name.text() == 'home'
    window._add_item('Desk', 'desk', 140, 70)
    assert window.b_save.text() == 'Save'


def test_look_page_and_menu_agree(window):
    window.set_tool('Look')
    window.style_buttons['blueprint'].click()
    assert window.scene.theme.key == 'blueprint' and window.style_actions['blueprint'].isChecked()
    window.label_box.setCurrentIndex(window.label_box.findData('name'))
    window.label_box.activated.emit(window.label_box.currentIndex())
    assert window.scene.label_mode == 'name' and window.label_actions['name'].isChecked()
    window.units_box.setCurrentText('m')
    assert '.' in window.lib.item(0).text() or ',' in window.lib.item(0).text()
    window.units_box.setCurrentText('cm')


@pytest.mark.parametrize('name', rp.list_templates())
def test_3d_scene_of_every_ready_home(window, name):
    window.open_template(name, confirm=False)
    for level in range(len(window.scene.levels)):
        window.switch_floor(level)
        window.set_tool('3D')
        scene = window.view3d.scene
        assert len(scene.floors) == len(window.scene.active_rooms())
        assert all(min(p.w, p.d, p.h) > 0 for p in scene.parts), 'a shape without size'
        window.picked_3d(scene.picks[0][0] if scene.picks else None)
        assert window.inspector.isVisible() == bool(scene.picks)


def test_every_piece_has_a_3d_shape_at_odd_sizes():
    from furniture3d import furniture
    for _, (name, cat, *_) in enumerate(rp.PRESETS):
        for w, d in ((5, 5), (30, 200), (400, 40), (90, 90)):
            parts = furniture(cat, name, w, d, '#8899aa', 1)
            assert parts and all(min(p.w, p.d, p.h) > 0 for p in parts), (name, w, d)
            left, right = min(p.x - p.w / 2 for p in parts), max(p.x + p.w / 2 for p in parts)
            assert right - left < w * 1.5 + 40, (name, w, d)


def test_click_in_3d_finds_the_piece_in_front():
    room = dict(poly=[(0, 0), (400, 0), (400, 300), (0, 300)], edges=[], type='Bedroom')
    piece = dict(cat='wardrobe', name='Wardrobe', w=100, d=60, rot=0, color='#997755')
    scene = build_scene([room], [], [dict(uid=1, cx=200, cy=60, **piece), dict(uid=2, cx=200, cy=240, **piece)])
    straight = Camera(yaw=0, pitch=20)
    m, _ = straight.matrices(scene, 800, 600)
    from PySide6.QtGui import QVector3D
    q = m.map(QVector3D(200, -240, 100))
    assert pick(scene, straight, 800, 600, (q.x() + 1) * 400, (1 - q.y()) * 300) == 2
    assert pick(scene, straight, 800, 600, 2, 2) is None
    assert pick(Scene3D(), Camera(), 800, 600, 400, 300) is None


def test_walking_stays_inside(window):
    window.set_tool('3D')
    window.view3d.walk(100, 100, 0)
    for _ in range(100):
        window.view3d._step(50, 10)
    x0, y0, x1, y1 = window.view3d.scene.bounds
    x, y = window.view3d.camera.at
    assert x0 < x < x1 and y0 < -y < y1


def test_fit_leaves_room_for_the_panel(window):
    rect = QRectF(0, 0, 400, 300)
    window.view.covered = 320
    window.view.fit_rect(rect)
    assert window.view.mapFromScene(QPointF(400, 0)).x() < window.view.viewport().width() - 320


def test_floor_tab_follows_the_floor_and_3d_too(window):
    window.open_template('Two-storey house', confirm=False)
    window.set_tool('3D')
    window.view3d.walk(100, 100, 0)
    window.switch_floor(1)
    assert window.floor_tabs.currentIndex() == 1
    assert len(window.view3d.scene.floors) == len(window.scene.active_rooms())
    window.open_template('My bedroom', confirm=False)
    assert len(window.view3d.scene.floors) == 1
    n = len(window.view3d.scene.parts)
    window._add_item('Desk', 'desk', 140, 70)
    assert len(window.view3d.scene.parts) > n
    window.undo()
    assert len(window.view3d.scene.parts) == n


def test_undo_while_changing_a_room_closes_the_editor(window):
    window._add_item('Desk', 'desk', 140, 70)
    window.scene.clearSelection()
    window.scene.rooms[0].setSelected(True)
    window.edit_room()
    window.undo()                                               # the room that was being changed is replaced
    assert window._editing is None and window.stage.currentWidget() is window.view


def test_measure_from_the_print_page_goes_back_to_the_plan(window):
    window.set_tool('Print')
    window.rail.buttons['Measure'].click()
    assert window.view.measuring and window.stage.currentWidget() is window.view
    window.rail.buttons['3D'].click()
    assert not window.view.measuring and not window.toast.isVisible()
