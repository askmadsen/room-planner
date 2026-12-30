"""Tests for the arrange engine (no Qt needed)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from arranger import Arranger, Spec, front_vec, is_axis, poly_from_sides, rot_for_front  # noqa: E402

ROOM = [[500, 'R'], [420, 'R'], [500, 'R'], [420, 'R']]
DOOR = dict(kind='door', edge=2, offset=60, width=90, into=True)
LIVING = [Spec(1, 'Sofa', 'sofa', 220, 95), Spec(2, 'TV', 'tv', 160, 40), Spec(3, 'Armchair', 'armchair', 80, 85),
          Spec(4, 'Plant', 'plant', 45, 45), Spec(5, 'Lamp', 'lamp', 40, 40),
          Spec(6, 'Coffee table', 'coffee_table', 110, 60), Spec(7, 'Side table', 'side_table', 45, 45)]


def test_front_vector_and_rotation_round_trip():
    for rot in (0, 90, 180, 270, 45, 135, 315):
        f = front_vec(rot)
        assert abs(rot_for_front(f) - rot) < 1e-6
    assert is_axis(90) and not is_axis(45)


def test_straight_arrangement_uses_axis_rotations_only():
    poly, _ = poly_from_sides(ROOM)
    res = Arranger(poly, [DOOR], LIVING, 'Living room').run()
    assert res.quality == 'comfortable' and not res.unplaced
    assert all(is_axis(rot) for _, _, rot in res.placements.values())


def test_diagonal_arrangement_places_everything_and_may_use_45_degrees():
    poly, _ = poly_from_sides(ROOM)
    res = Arranger(poly, [DOOR], LIVING, 'Living room', any_angle=True).run()
    assert res.quality == 'comfortable' and not res.unplaced
    diagonal = [rot for _, _, rot in res.placements.values() if not is_axis(rot)]
    assert all(rot % 45 == 0 for rot in diagonal)


def test_diagonal_item_stays_inside_a_corner():
    poly, _ = poly_from_sides([[200, 'R'], [200, 'R'], [200, 'R'], [200, 'R']])
    a = Arranger(poly, [], [Spec(1, 'Armchair', 'armchair', 80, 85)], 'Living room', any_angle=True)
    poses = a.corner_poses(a.specs[0])
    assert len(poses) == 4                                 # one per corner of a rectangle
    for cx, cy, rot, _ in poses:
        e = a.make_entry(a.specs[0], cx, cy, rot, 'none')
        assert e is not None and not is_axis(rot)


def test_side_table_is_placed_next_to_the_sofa():
    poly, _ = poly_from_sides(ROOM)
    res = Arranger(poly, [DOOR], LIVING, 'Living room').run()
    sx, sy, _ = res.placements[1]
    tx, ty, _ = res.placements[7]
    assert abs(sx - tx) + abs(sy - ty) < 220 / 2 + 45 + 20 + 95
