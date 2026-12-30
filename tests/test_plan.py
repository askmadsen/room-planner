"""Tests for plans with several floors, the measure tool and the PDF export (Qt, offscreen)."""
import os
import sys

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from PySide6.QtCore import QPointF, QSettings  # noqa: E402

import room_planner as rp  # noqa: E402


@pytest.fixture(scope='module')
def window(tmp_path_factory):
    ini = str(tmp_path_factory.mktemp('settings') / 'test.ini')
    rp.QSettings = lambda *_: QSettings(ini, QSettings.Format.IniFormat)
    app = rp.QApplication.instance() or rp.QApplication([])
    w = rp.MainWindow()
    yield w
    w.dirty = False
    del app


def test_old_plans_open_on_one_floor(window):
    window.open_template('My bedroom', confirm=False)
    assert window.scene.levels == ['Ground floor'] and window.scene.level == 0


def test_floors_round_trip_and_visibility(window):
    window.open_template('Two-storey house', confirm=False)
    data = window.scene.to_dict()
    assert data['version'] == 3 and data['floors'] == ['Ground floor', 'First floor']
    window.scene.load_dict(data)
    window.switch_floor(1)
    shown = {r.name for r in window.scene.rooms if r.isVisible()}
    assert shown == {r.name for r in window.scene.active_rooms()} and 'Landing' in shown
    hidden = [f for f in window.scene.furn if window.scene.room_level(f.room_id) == 0]
    assert hidden and not any(f.isVisible() for f in hidden)


def test_furniture_on_other_floors_never_collides(window):
    window.open_template('Two-storey house', confirm=False)
    window.scene.update_collisions()
    assert not [f.name for f in window.scene.furn if f.reasons]


def test_measure_length(window):
    window.scene.measure.set_points(QPointF(0, 0), QPointF(300, 400))
    assert window.scene.measure.length() == pytest.approx(500)
    window.scene.measure.set_points(None, None)


def test_pdf_has_one_page_per_floor(window, tmp_path):
    from PySide6.QtPdf import QPdfDocument
    window.open_template('Two-storey house', confirm=False)
    pdf = str(tmp_path / 'plan.pdf')
    window.write_pdf(pdf, dict(paper='A4', style='print', all_floors=True, dims=True), 'Test')
    doc = QPdfDocument()
    doc.load(pdf)
    assert doc.pageCount() == 2
    doc.close()


def test_labels_are_remembered_per_style(window):
    window.set_style('realistic')
    assert window.scene.label_mode == 'none'
    window.set_style('classic')
    assert window.scene.label_mode == 'full'
