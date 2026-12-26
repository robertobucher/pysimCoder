"""
Offscreen GUI tests of the port labels drawn inside multiport blocks.

Run from the repository root:
    QT_QPA_PLATFORM=offscreen python -m unittest discover -s Tests/gui -v
"""

import os
import sys
import unittest

try:
    import PyQt6  # noqa: F401
except ImportError:  # pragma: no cover
    raise unittest.SkipTest('PyQt6 not available')

sys.path.insert(0, os.path.dirname(__file__))
import harness as h  # noqa: E402
from harness import QPointF, QRectF  # noqa: E402


def lib_blk(name, inp, outp, pos, params, icon, flip=False, dims=(80, 60)):
    b = h.blk(name, inp, outp, pos, flip)
    b.update(params=params, icon=icon, dims=list(dims))
    return b


BLOCKS = [
    lib_blk('P', 3, 2, (-300, 0), 'park_forwardBlk', 'FORWARD_PARK'),
    lib_blk('S', 2, 1, (0, 0), 'sumBlk|Gains: [1,1]:double', 'SUM'),
    lib_blk('G', 1, 1, (300, 0), 'matmultBlk|Gains: 1:double', 'MULT'),
    lib_blk('M', 6, 7, (-300, 300), 'P3MotBlk', 'MOT'),
    lib_blk('F', 3, 2, (300, 300), 'park_forwardBlk', 'FORWARD_PARK', flip=True),
]


def scene_rect(block, r):
    return block.mapRectToScene(r)


class LabelCase(unittest.TestCase):
    def setUp(self):
        self.d = h.Driver(h.make(BLOCKS))

    def tearDown(self):
        self.d.w.hide()


class TestPortLabels(LabelCase):
    def test_texts(self):
        self.assertEqual(self.d.block('P').portLabels(), (['α', 'β', 'θ'], ['d', 'q']))
        self.assertEqual(self.d.block('G').portLabels(), (None, None))

    def test_labels_inside_block_and_off_icon(self):
        for name in 'PSMF':
            b = self.d.block(name)
            items, icon = b.labelLayout()
            self.assertTrue(items, name)
            self.assertGreaterEqual(icon.width(), 1, name)
            for text, r in items:
                self.assertTrue(b.boundingRect().contains(r), (name, text))
                self.assertFalse(r.intersects(icon), (name, text))

    def test_only_multi_side(self):
        b = self.d.block('S')
        items, _ = b.labelLayout()
        self.assertEqual([t for t, _ in items], ['1', '2'])
        for _, r in items:
            self.assertLess(r.right(), b.boundingRect().center().x())

    def test_single_port_block_has_no_labels(self):
        self.assertEqual(self.d.block('G').labelLayout()[0], [])

    def _ink(self, img, block, r):
        """Number of non-white pixels inside item rect r on the viewport."""
        sr = scene_rect(block, r)
        tl, br = self.d.vp(sr.left(), sr.top()), self.d.vp(sr.right(), sr.bottom())
        k = img.devicePixelRatio()
        n = 0
        for x in range(int(tl.x() * k), int(br.x() * k)):
            for y in range(int(tl.y() * k), int(br.y() * k)):
                if img.pixelColor(x, y).lightness() < 200:
                    n += 1
        return n

    def test_drawn(self):
        img = self.d.grab_image()
        p = self.d.block('P')
        items, _ = p.labelLayout()
        self.assertGreater(self._ink(img, p, items[0][1]), 0)
        # the 1/1 block has nothing at the same place
        g = self.d.block('G')
        self.assertEqual(self._ink(img, g, items[0][1]), 0)

    def test_flipped_labels_follow_ports_and_read_normally(self):
        f = self.d.block('F')
        items, _ = f.labelLayout()
        # first input label sits next to the first input port (right side when flipped)
        port = f.getPorts()[0][0]
        lab = scene_rect(f, items[0][1])
        self.assertLess(abs(lab.center().y() - port.scenePos().y()), 6)
        self.assertGreater(lab.center().x(), f.scenePos().x())
        # glyphs are not mirrored: the flipped label's ink profile matches the
        # normal block's label better than its mirror image does
        p = self.d.block('P')
        # use 'd' (its mirror image is 'b'), the first output label
        normal = self._profile(p, dict(p.labelLayout()[0])['d'])
        flipped = self._profile(f, dict(items)['d'])
        self.assertTrue(normal and flipped)
        self.assertLess(self._dist(flipped, normal), self._dist(flipped, normal[::-1]))

    @staticmethod
    def _dist(a, b):
        n = max(len(a), len(b))
        a, b = a + [0] * (n - len(a)), b + [0] * (n - len(b))
        return sum(abs(x - y) for x, y in zip(a, b))

    def _profile(self, block, r):
        """Ink per pixel column of a label (left to right on screen), trimmed."""
        self.d.v.centerOn(block)
        h.app.processEvents()
        img = self.d.grab_image()
        sr = scene_rect(block, r)
        tl, br = self.d.vp(sr.left(), sr.top()), self.d.vp(sr.right(), sr.bottom())
        k = img.devicePixelRatio()
        cols = [sum(255 - img.pixelColor(x, y).lightness()
                    for y in range(int(tl.y() * k), int(br.y() * k)))
                for x in range(int(tl.x() * k), int(br.x() * k))]
        while cols and cols[0] < 30:
            cols.pop(0)
        while cols and cols[-1] < 30:
            cols.pop()
        return cols


class TestLibraryBlocks(unittest.TestCase):
    """Every labelled library block keeps a visible icon at its library size."""

    def test_icon_visible_at_library_width(self):
        import glob
        import json
        from supsisim import dgmformat
        blocks = []
        for i, fn in enumerate(sorted(glob.glob(os.path.join(
                dgmformat.library_dirs()[0], '**', '*.xblk'), recursive=True))):
            with open(fn, encoding='utf-8') as f:
                e = json.load(f)
            if max(e['ip'], e['op']) > 1 and e['icon']:
                blocks.append(lib_blk('L%d' % i, e['ip'], e['op'], (0, 400 * i),
                                      e['params'], e['icon'],
                                      dims=(e.get('width', 80), 60)))
        d = h.Driver(h.make(blocks))
        try:
            for b in blocks:
                blk = d.block(b['name'])
                _, icon = blk.labelLayout()
                self.assertGreaterEqual(icon.width(), 24, (b['params'], b['icon']))
        finally:
            d.w.hide()


class TestSubsystemLabels(unittest.TestCase):
    def setUp(self):
        blocks = [h.blk('A1', 0, 1, (-300, -50)), h.blk('A2', 0, 1, (-300, 50)),
                  h.blk('C', 2, 1, (0, 0))]
        self.d = h.Driver(h.make(blocks))
        d = self.d
        w = d.w
        w.scene.clearSelection()
        d.block('C').setSelected(True)
        w.editor.createSubsystem()
        h.app.processEvents()
        from supsisim.subsblock import subsBlock
        self.sub = [b for b in w.scene.items() if isinstance(b, subsBlock)][0]

    def tearDown(self):
        self.d.w.hide()

    def test_io_names(self):
        self.assertEqual(self.sub.portLabels(), (['in_1', 'in_2'], None))

    def test_renamed_io_block_label_is_its_name(self):
        # labels are the In/Out blocks' names, matched by port number
        io = [b for b in self.sub.sceneSubs.items()
              if isinstance(b, h.Block) and b.name == 'in_1'][0]
        io.name = 'speed'
        self.assertEqual(self.sub.portLabels(), (['speed', 'in_2'], None))

    def test_empty_io_name_gives_number(self):
        io = [b for b in self.sub.sceneSubs.items()
              if isinstance(b, h.Block) and b.name == 'in_1'][0]
        io.name = ''
        self.assertEqual(self.sub.portLabels(), (['1', 'in_2'], None))


if __name__ == '__main__':
    unittest.main()
