"""Qt-free tests of the plotter's SeriesBuffer (supsisim.plotter)."""

import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('PYSUPSICTRL', ROOT)
sys.path.insert(0, os.path.join(ROOT, 'toolbox', 'supsisim'))

from supsisim.plotter import SeriesBuffer  # noqa: E402


class SeriesBufferTests(unittest.TestCase):
    def test_many_small_batches_keep_order_and_lengths(self):
        b = SeriesBuffer()
        n = 5000
        for i in range(n):
            b.append([(i * 0.1, float(i), -float(i))])
        self.assertEqual(len(b), n)
        self.assertEqual(b.width, 2)
        self.assertEqual(len(b.t), n)
        self.assertEqual(len(b.y(0)), n)
        self.assertEqual(len(b.y(1)), n)
        self.assertEqual(list(b.y(0)[:3]), [0.0, 1.0, 2.0])
        self.assertEqual(b.y(1)[-1], -(n - 1.0))
        self.assertAlmostEqual(b.t[-1], (n - 1) * 0.1)

    def test_ragged_row_skipped(self):
        b = SeriesBuffer()
        b.append([(0.0, 1.0, 2.0), (1.0, 5.0), (2.0, 3.0, 4.0), (3.0, 1.0, 2.0, 3.0)])
        self.assertEqual(len(b), 2)
        self.assertEqual(list(b.t), [0.0, 2.0])
        self.assertEqual(list(b.y(1)), [2.0, 4.0])

    def test_empty_append(self):
        b = SeriesBuffer()
        b.append([])
        self.assertEqual(len(b), 0)


if __name__ == '__main__':
    unittest.main()
