"""
Offscreen GUI tests of wire drawing in the block editor.

Run from the repository root:
    QT_QPA_PLATFORM=offscreen python -m unittest discover -s Tests/gui -v
"""

import json
import os
import sys
import unittest

try:
    import PyQt6  # noqa: F401
except ImportError:  # pragma: no cover
    raise unittest.SkipTest('PyQt6 not available')

sys.path.insert(0, os.path.dirname(__file__))
import harness as h  # noqa: E402
from harness import Qt  # noqa: E402

BASELINE = os.path.join(os.path.dirname(__file__), 'fixtures', 'routes_baseline.json')


def wire_a_to_b(d):
    d.click(-260, 0)
    d.glide(-260, 0, -40, 150)
    d.click(-40, 150)


class GuiCase(unittest.TestCase):
    flipB = False

    def setUp(self):
        self.d = h.Driver(h.make(h.standard_blocks(self.flipB)))

    def tearDown(self):
        self.d.w.hide()


class TestDrawing(GuiCase):
    def test_moves_never_change_stored_corners(self):  # G1
        d = self.d
        d.click(-260, 0)
        d.click(-100, -100)
        before = list(d.conn_in_progress().connPoints)
        d.glide(-100, -100, -100, -40)
        d.glide(-100, -40, 300, 300)
        self.assertEqual(d.conn_in_progress().connPoints, before)

    def test_corner_is_not_snapped(self):  # G7
        d = self.d
        d.click(-260, 0)
        d.click(-147, -83)
        self.assertIn((-147.0, -83.0), d.route_in_progress())

    def test_one_click_one_corner(self):  # G3
        d = self.d
        d.click(-260, 0)
        d.click(-100, -100)
        self.assertEqual(d.route_in_progress(), [(-260, 0), (-100, 0), (-100, -100)])

    def test_hover_preview_equals_final(self):  # G2
        d = self.d
        d.click(-260, 0)
        d.glide(-260, 0, -40, 150)
        shown = d.shown_path_in_progress()
        d.click(-40, 150)
        self.assertEqual(d.routes()[0], shown)

    def test_enters_input_from_left(self):  # G4
        d = self.d
        d.click(-260, 0)
        d.click(100, 0)
        d.click(100, 150)
        d.click(-40, 150)
        r = d.routes()[0]
        self.assertEqual(r[-1], (-40, 150))
        self.assertLess(r[-2][0], -40)

    def test_draw_from_input_to_output(self):
        d = self.d
        d.click(260, -40)
        d.glide(260, -40, 40, 150)
        d.click(40, 150)
        r = d.routes()[0]
        self.assertEqual((r[0], r[-1]), ((40, 150), (260, -40)))

    def test_escape_cancels(self):
        d = self.d
        d.click(-260, 0)
        d.click(-100, -100)
        d.key(Qt.Key.Key_Escape)
        self.assertEqual(d.routes(), [])


class TestBranch(GuiCase):
    # Mouse events land on whole pixels, so GUI tests use integer off-grid points.
    def test_branch_keeps_preview_shape(self):  # G5
        d = self.d
        wire_a_to_b(d)
        d.click(260, 200)
        d.glide(260, 200, -150, 94)
        shown = d.shown_path_in_progress()
        d.click(-150, 94)
        for c in d.connections():
            c.update_path()
        self.assertIn(shown, d.paths())
        self.assertIn(shown, d.routes())

    def test_branch_dot_on_junction(self):  # G8
        d = self.d
        wire_a_to_b(d)
        d.click(260, 200)
        d.click(-150, 94)
        self.assertEqual(d.node_positions(), [(-150, 94)])


class TestSegments(GuiCase):
    def test_drag_end_segment(self):  # G6
        d = self.d
        wire_a_to_b(d)
        d.drag(-200, 0, -200, -60)
        self.assertEqual(d.routes()[0][:3], [(-260, 0), (-240, 0), (-240, -60)])

    def test_drag_inner_horizontal_segment(self):  # G6
        d = self.d
        d.click(-260, 0)
        d.click(-150, -80)
        d.click(100, -80)
        d.click(260, 200)
        self.assertEqual(d.routes()[0][2:4], [(-150, -80), (180, -80)])
        d.drag(0, -80, 0, -120)
        self.assertEqual(d.routes()[0][2:4], [(-150, -120), (180, -120)])

    def test_drag_is_not_snapped(self):  # G7
        d = self.d
        wire_a_to_b(d)
        d.drag(-150, 70, -83, 70)
        self.assertEqual(d.routes()[0][1], (-83, 0))

    def test_hover_highlight_and_cursor(self):  # G12
        d = self.d
        wire_a_to_b(d)
        d.move(-150, 70)
        self.assertTrue(d.connections()[0].hovered)
        self.assertEqual(d.w.view.cursor().shape(), Qt.CursorShape.SizeHorCursor)


class TestBlockMove(GuiCase):
    def test_block_moved_down_keeps_shape(self):  # G15
        d = self.d
        wire_a_to_b(d)
        d.drag(0, 140, 0, 180)
        self.assertEqual(d.routes()[0], [(-260, 0), (-150, 0), (-150, 190), (-40, 190)])

    def test_block_moved_behind_source_does_not_cross(self):  # G15
        d = self.d
        wire_a_to_b(d)
        d.drag(0, 140, -150, 260)
        r = d.routes()[0]
        self.assertLess(r[-2][0], r[-1][0])
        for a, b in zip(r, r[1:]):
            self.assertFalse(h.segment_hits_rect(a, b, d.block_rect('A')), r)


class TestLook(GuiCase):
    def test_hover_does_not_select(self):  # G10
        d = self.d
        d.move(-300, 0)
        self.assertEqual(d.w.scene.selectedItems(), [])

    def test_new_wire_not_selected(self):  # G13
        d = self.d
        wire_a_to_b(d)
        self.assertFalse(d.connections()[0].isSelected())

    def test_arrowhead_drawn(self):  # G11
        d = self.d
        wire_a_to_b(d)
        d.move(300, 300)  # cursor away so the wire is not hover-highlighted
        img = d.grab_image()
        self.assertTrue(d.is_dark(img, -46, 152))  # inside the triangle, off the line and chevron


class TestEasyConnect(GuiCase):
    def test_drop_on_block_body_connects_nearest_free_input(self):  # G16
        d = self.d
        d.click(-260, 0)
        d.click(300, -30)  # C's body, nearest to in1 at y=-40
        self.assertEqual(d.routes()[0][-1], (260, -40))

    def test_drop_on_block_without_free_port(self):
        d = self.d
        d.click(-260, 0)
        d.click(-40, 150)  # A -> B
        d.click(340, -20)
        d.click(0, 150)  # C.out onto B's body; B.in is taken
        self.assertEqual(len(d.routes()), 1)
        self.assertEqual(d.w.editor.state, 3)

    def test_ctrl_click_connects(self):  # G17
        d = self.d
        d.click(-300, 0)
        d.click(0, 150, ctrl=True)
        r = d.routes()[0]
        self.assertEqual((r[0], r[-1]), ((-260, 0), (-40, 150)))

    def test_ctrl_click_is_undoable(self):
        d = self.d
        d.click(-300, 0)
        d.click(0, 150, ctrl=True)
        self.assertEqual(len(d.routes()), 1)
        d.key(Qt.Key.Key_Z, ctrl=True)
        self.assertEqual(d.routes(), [])


class TestShortcuts(GuiCase):
    def test_save_as_shortcut(self):
        self.assertEqual(self.d.w.saveFileAsAction.shortcut().toString(), 'Ctrl+Shift+S')

    def test_ctrl_a_selects_all(self):
        d = self.d
        d.key(Qt.Key.Key_A, ctrl=True)
        self.assertEqual(len(d.selected_blocks()), 4)

    def test_ctrl_i_flips_selected(self):
        d = self.d
        d.click(0, 150)
        d.key(Qt.Key.Key_I, ctrl=True)
        self.assertTrue(d.block('B').flip)

    def test_space_fits_view(self):
        d = self.d
        d.w.view.scale(0.2, 0.2)
        d.w.view.scale(20, 20)  # zoomed in 4x: diagram no longer fits
        d.key(Qt.Key.Key_Space)
        vis = d.w.view.mapToScene(d.w.view.viewport().rect()).boundingRect()
        self.assertTrue(vis.contains(d.w.scene.itemsBoundingRect()))


class TestReviewFixesGui(GuiCase):
    def test_plain_click_does_not_move_wire(self):  # review #1
        d = self.d
        wire_a_to_b(d)
        before = d.routes()
        d.click(-200, 2)
        d.click(-148, 70)
        self.assertEqual(d.routes(), before)

    def test_add_connection_menu_leaves_wire_sideways(self):  # review #4
        d = self.d
        wire_a_to_b(d)
        c = d.connections()[0]
        d.w.scene.item = c
        d.w.scene.evpos = h.QPointF(-90, 150)
        d.w.editor.addConn()
        d.click(260, 200)
        branch = [r for r in d.routes() if r[-1] == (260, 200)][0]
        i = branch.index((-90, 150))
        self.assertEqual(branch[i + 1][0], -90)  # leaves vertically
        for a, b in zip(branch, branch[1:]):
            self.assertFalse(h.segment_hits_rect(a, b, d.block_rect('B')), branch)


class TestFlipped(GuiCase):
    flipB = True

    def test_draw_into_flipped_block(self):
        d = self.d  # B flipped: its input is at (40, 150), entered from the right
        d.click(-260, 0)
        d.click(100, 0)
        d.click(100, 150)
        d.click(40, 150)
        r = d.routes()[0]
        self.assertEqual(r[-1], (40, 150))
        self.assertGreater(r[-2][0], 40)


class TestOldDiagrams(unittest.TestCase):
    def test_old_diagrams_load_unchanged(self):
        base = json.load(open(BASELINE))
        for rel, routes in base.items():
            w = h.load_window(os.path.join(h.ROOT, rel))
            got = [[list(p) for p in r] for r in h.scene_routes(w.scene)]
            w.hide()
            self.assertEqual(got, routes, rel)


if __name__ == '__main__':
    unittest.main()
