"""
Qt-free tests of the wire routing backend (supsisim.wiring).

Run from the repository root:
    python -m unittest discover -s Tests/unit -v
"""

import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('PYSUPSICTRL', ROOT)
sys.path.insert(0, os.path.join(ROOT, 'toolbox', 'supsisim'))

from supsisim import wiring as w


def _segment_hits_rect(a, b, rect):
    """True if segment a-b passes through the interior of rect."""
    x0, y0, x1, y1 = rect
    if a[0] == b[0]:
        lo, hi = sorted((a[1], b[1]))
        return x0 < a[0] < x1 and lo < y1 and hi > y0
    lo, hi = sorted((a[0], b[0]))
    return y0 < a[1] < y1 and lo < x1 and hi > x0


class TestSimplifyPreview(unittest.TestCase):
    def test_simplify_drops_duplicates_and_collinear(self):
        r = [(0, 0), (10, 0), (10, 0), (30, 0), (30, 50), (60, 50)]
        self.assertEqual(w.simplify(r), [(0, 0), (30, 0), (30, 50), (60, 50)])

    def test_simplify_drops_reversal_spike(self):
        self.assertEqual(w.simplify([(0, 0), (0, -100), (0, 40), (50, 40)]),
                         [(0, 0), (0, 40), (50, 40)])

    def test_simplify_keeps_ends(self):
        self.assertEqual(w.simplify([(0, 0), (0, 0)]), [(0, 0), (0, 0)])

    def test_preview_from_port_is_horizontal_first(self):
        self.assertEqual(w.preview([(-260, 0)], (-120, 90), 'h'),
                         [(-260, 0), (-120, 0), (-120, 90)])

    def test_preview_continues_last_direction(self):
        fixed = [(-260, 0), (-150, 0), (-150, -80)]  # last segment vertical
        self.assertEqual(w.preview(fixed, (100, 60), 'h'),
                         fixed + [(-150, 60), (100, 60)])

    def test_preview_shape_does_not_flip_at_45_degrees(self):
        fixed = [(-260, 0), (-150, 0), (-150, -80)]
        a = w.preview(fixed, (-100, -30), 'h')
        b = w.preview(fixed, (-50, -30), 'h')
        self.assertEqual(w.orientation(a[3], a[4]), w.orientation(b[3], b[4]))

    def test_preview_does_not_mutate_fixed(self):
        fixed = [(-260, 0), (-100, 0), (-100, -100)]
        copy = list(fixed)
        w.preview(fixed, (-100, -40), 'h')
        self.assertEqual(fixed, copy)

    def test_preview_fractional_cursor_orthogonal(self):
        r = w.preview([(-260, 0), (-147.3, 0), (-147.3, -83.6)], (103.71, 61.29), 'h')
        for a, b in zip(r, r[1:]):
            self.assertTrue(a[0] == b[0] or a[1] == b[1])


class TestRouteToPort(unittest.TestCase):
    def test_route_fresh_wire_is_z_with_midpoint(self):
        self.assertEqual(w.route_to_port([(-260, 0)], (-40, 150), 1),
                         [(-260, 0), (-150, 0), (-150, 150), (-40, 150)])

    def test_route_after_vertical_segment_turns_once(self):
        self.assertEqual(w.route_to_port([(-260, 0), (-100, 0), (-100, -100)], (-40, 150), 1),
                         [(-260, 0), (-100, 0), (-100, 150), (-40, 150)])

    def test_route_from_wrong_side_detours_around_block(self):
        rect = (-40, 120, 40, 180)
        r = w.route_to_port([(-260, 0), (100, 0), (100, 150)], (-40, 150), 1, avoid=rect)
        self.assertEqual(r[-2], (-60, 150))
        for a, b in zip(r, r[1:]):
            self.assertFalse(_segment_hits_rect(a, b, rect))

    def test_route_to_flipped_input(self):
        r = w.route_to_port([(400, 0)], (440, 100), -1)
        self.assertEqual(r[-2][0], 460)

    def test_route_straight_when_level(self):
        self.assertEqual(w.route_to_port([(-260, 0)], (260, 0), 1), [(-260, 0), (260, 0)])

    def test_auto_route_backwards_uses_stubs(self):
        r = w.auto_route((340, -20), -1, (260, -40), 1, avoid=(260, -70, 340, 30))
        self.assertEqual(r[1], (360, -20))
        self.assertEqual(r[-2], (240, -40))

    def test_port_side(self):
        self.assertEqual([w.port_side(True, False), w.port_side(False, False),
                          w.port_side(True, True), w.port_side(False, True)], [1, -1, -1, 1])


if __name__ == '__main__':
    unittest.main()
