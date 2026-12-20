"""
Qt-free tests of the pysim stream frame format (supsisim.runtime.frame).

Run from the repository root:
    python -m unittest discover -s Tests/unit -v
"""

import os
import struct
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('PYSUPSICTRL', ROOT)
sys.path.insert(0, os.path.join(ROOT, 'toolbox', 'supsisim'))

from supsisim.runtime.frame import (FrameParser, frameSize, packFrame,
                                    parseDatagram)


class FrameTest(unittest.TestCase):
    def test_frame_size(self):
        self.assertEqual(frameSize(3), 13 + 24)

    def test_pack_layout(self):
        b = packFrame(1.5, [2.0, -3.0])
        self.assertEqual(b[:5], b"pysim")
        self.assertEqual(struct.unpack('<d', b[5:13])[0], 1.5)
        self.assertEqual(len(b), frameSize(2))

    def test_single_frame(self):
        p = FrameParser(2)
        self.assertEqual(p.feed(packFrame(0.1, [1.0, 2.0])), [(0.1, (1.0, 2.0))])

    def test_split_byte_by_byte(self):
        p, out = FrameParser(1), []
        for byte in packFrame(0.0, [7.0]) + packFrame(0.5, [8.0]):
            out += p.feed(bytes([byte]))
        self.assertEqual(out, [(0.0, (7.0,)), (0.5, (8.0,))])

    def test_resync_after_garbage(self):
        p = FrameParser(1)
        out = p.feed(b"xx" + packFrame(1.0, [1.0]) + packFrame(2.0, [2.0]))
        self.assertEqual([t for t, _ in out], [1.0, 2.0])

    def test_false_magic_in_garbage_is_skipped(self):
        p = FrameParser(1)
        data = b"pysimjunkjunk" + packFrame(1.0, [1.0]) + packFrame(2.0, [2.0])
        self.assertEqual([t for t, _ in p.feed(data)], [1.0, 2.0])

    def test_datagram(self):
        self.assertEqual(parseDatagram(packFrame(3.0, [4.0]), 1), (3.0, (4.0,)))
        self.assertIsNone(parseDatagram(packFrame(3.0, [4.0]), 2))   # wrong length
        self.assertIsNone(parseDatagram(b"x" * frameSize(1), 1))     # no magic


if __name__ == '__main__':
    unittest.main()
