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


SRC = [(-260, 0), (-150, 0), (-150, 150), (-40, 150)]


class TestEditing(unittest.TestCase):
    def test_segment_at(self):
        self.assertEqual(w.segment_at(SRC, (-148, 70), 4), (1, 'v'))
        self.assertIsNone(w.segment_at(SRC, (0, 70), 4))

    def test_branch_starts_on_source_exactly(self):
        r = w.branch(SRC, (-148.6, 93.7), [(260, 200)], 1)
        self.assertEqual(r[:3], [(-260, 0), (-150, 0), (-150, 93.7)])
        self.assertEqual(r[3], (55, 93.7))
        self.assertEqual(r[-1], (260, 200))
        self.assertLess(r[-2][0], 260)
        for a, b in zip(r, r[1:]):
            self.assertTrue(a[0] == b[0] or a[1] == b[1])

    def test_move_inner_vertical_segment(self):
        self.assertEqual(w.move_segment(SRC, 1, (-80, 70), -1, 1),
                         [(-260, 0), (-80, 0), (-80, 150), (-40, 150)])

    def test_move_inner_horizontal_segment_fully(self):
        r = [(-260, 0), (-150, 0), (-150, -80), (100, -80), (100, 200), (260, 200)]
        self.assertEqual(w.move_segment(r, 2, (0, -120), -1, 1)[2:4],
                         [(-150, -120), (100, -120)])

    def test_move_end_segment_inserts_stub(self):
        r = w.move_segment(SRC, 0, (-200, -60), -1, 1)
        self.assertEqual(r[:3], [(-260, 0), (-240, 0), (-240, -60)])

    def test_reroute_end_keeps_far_corners(self):
        self.assertEqual(w.reroute_end(SRC, -1, (-40, 190), 1),
                         [(-260, 0), (-150, 0), (-150, 190), (-40, 190)])

    def test_reroute_end_replaces_backwards_end(self):
        r = w.reroute_end(SRC, -1, (-190, 270), 1, avoid=(-190, 240, -110, 300))
        self.assertLessEqual(r[-2][0], -210)
        self.assertEqual(r[-2][1], 270)
        self.assertEqual(r[0], (-260, 0))

    def test_nearest_free_port(self):
        ports = [('a', (0, -20), False), ('b', (0, 20), True), ('c', (0, 60), True)]
        self.assertEqual(w.nearest_free_port(ports, (5, -15)), 'b')
        self.assertIsNone(w.nearest_free_port([('a', (0, 0), False)], (0, 0)))


def _ends_ok(r, s1, s2):
    """Both ends horizontal; the wire leaves port1 and reaches port2 from the outer side."""
    (a, b), (c, d) = (r[0], r[1]), (r[-2], r[-1])
    leaves = a[1] == b[1] and (-s1) * (b[0] - a[0]) > 0
    enters = c[1] == d[1] and s2 * (d[0] - c[0]) > 0
    ortho = all(p[0] == q[0] or p[1] == q[1] for p, q in zip(r, r[1:]))
    return leaves and enters and ortho


def _rect(port, is_input, flipped):
    # 80x60 block whose port is `port`
    side = w.port_side(is_input, flipped)
    cx = port[0] + side * 40
    return (cx - 40, port[1] - 30, cx + 40, port[1] + 30)


class TestReviewFixes(unittest.TestCase):
    def test_auto_route_flipped_source(self):  # review #2
        r = w.auto_route((-340, 0), 1, (-40, 150), 1, avoid=(-40, 120, 40, 180))
        self.assertTrue(_ends_ok(r, 1, 1), r)

    def test_auto_route_into_flipped_target(self):  # review #2
        r = w.auto_route((-260, 0), -1, (40, 150), -1, avoid=(-40, 120, 40, 180))
        self.assertTrue(_ends_ok(r, -1, -1), r)

    def test_auto_route_all_flip_combinations(self):  # review #2
        import random
        rnd = random.Random(1)
        for _ in range(2000):
            f1, f2 = rnd.random() < 0.5, rnd.random() < 0.5
            src = (rnd.randrange(-300, 300, 10), rnd.randrange(-300, 300, 10))
            dst = (rnd.randrange(-300, 300, 10), rnd.randrange(-300, 300, 10))
            if src == dst:
                continue
            s1, s2 = w.port_side(False, f1), w.port_side(True, f2)
            r = w.auto_route(src, s1, dst, s2, avoid=_rect(dst, True, f2))
            self.assertTrue(_ends_ok(r, s1, s2), (src, f1, dst, f2, r))

    def test_reroute_end_keeps_far_end(self):  # review #3
        r = w.reroute_end(SRC, 0, (240, 0), -1, avoid=(160, -30, 240, 30), far_side=1)
        self.assertTrue(_ends_ok(r, -1, 1), r)

    def test_reroute_end_fuzz_both_ends(self):  # review #3
        import random
        rnd = random.Random(2)
        for _ in range(2000):
            f1, f2 = rnd.random() < 0.5, rnd.random() < 0.5
            s1, s2 = w.port_side(False, f1), w.port_side(True, f2)
            src = (rnd.randrange(-300, 300, 10), rnd.randrange(-300, 300, 10))
            dst = (rnd.randrange(-300, 300, 10), rnd.randrange(-300, 300, 10))
            if src == dst:
                continue
            r = w.auto_route(src, s1, dst, s2, avoid=_rect(dst, True, f2))
            which = rnd.choice((0, -1))
            moved = (r[which][0] + rnd.randrange(-200, 200, 10),
                     r[which][1] + rnd.randrange(-200, 200, 10))
            if moved == r[-1 - which] or moved == r[which]:
                continue
            if which == 0:
                r2 = w.reroute_end(r, 0, moved, s1, _rect(moved, False, f1), far_side=s2)
            else:
                r2 = w.reroute_end(r, -1, moved, s2, _rect(moved, True, f2), far_side=s1)
            self.assertTrue(_ends_ok(r2, s1, s2), (r, which, moved, r2))

    def test_preview_from_port_never_runs_back_through_block(self):  # review #2
        r = w.preview([(-340, 0)], (-200, 80), 'h', side=1)  # flipped output, cursor behind it
        self.assertEqual(r[1], (-360, 0))
        self.assertTrue(all(p[0] == q[0] or p[1] == q[1] for p, q in zip(r, r[1:])))

    def test_branch_point(self):  # review #4
        self.assertEqual(w.branch_point(SRC, (-90, 152)), (2, (-90, 150), 'v'))


if __name__ == '__main__':
    unittest.main()
