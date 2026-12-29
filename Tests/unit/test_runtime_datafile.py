"""
Qt-free tests of the plotting data file writer and tailer
(supsisim.runtime.datafile).

Run from the repository root:
    python -m unittest discover -s Tests/unit -v
"""

import os
import shutil
import sys
import tempfile
import unittest

import numpy

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('PYSUPSICTRL', ROOT)
sys.path.insert(0, os.path.join(ROOT, 'toolbox', 'supsisim'))

from supsisim.runtime.datafile import (
    DataFileTail, DataFileWriter, formatRow, headerLine)


class DataFileTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_header_and_row_format(self):
        self.assertEqual(headerLine(["a", "b"]), "# time a b\n")
        self.assertEqual(formatRow(0.1, [1, 2.5]), "0.1 1 2.5\n")

    def test_writer_output_loads_with_numpy(self):
        path = os.path.join(self.tmp, "x", "blk.txt")
        w = DataFileWriter(path, ["a"])
        w.write(0.0, [1.0])
        w.write(0.1, [2.0])
        w.close()
        self.assertEqual(numpy.loadtxt(path).tolist(),
                         [[0.0, 1.0], [0.1, 2.0]])

    def test_tail_incremental(self):
        path = os.path.join(self.tmp, "blk.txt")
        w = DataFileWriter(path, ["a"])
        w.write(0.0, [1.0])
        w.flush()
        tail = DataFileTail(path)
        self.assertEqual(tail.readRows(), [(0.0, 1.0)])
        self.assertEqual(tail.header(), ["a"])
        self.assertEqual(tail.readRows(), [])
        w.write(0.1, [2.0])
        w.flush()
        self.assertEqual(tail.readRows(), [(0.1, 2.0)])
        w.close()

    def test_tail_holds_back_partial_line(self):
        path = os.path.join(self.tmp, "blk.txt")
        with open(path, "w") as f:
            f.write("# time a\n0 1\n0.1 2")
        tail = DataFileTail(path)
        self.assertEqual(tail.readRows(), [(0.0, 1.0)])
        with open(path, "a") as f:
            f.write("\n")
        self.assertEqual(tail.readRows(), [(0.1, 2.0)])

    def test_tail_missing_file_returns_nothing(self):
        tail = DataFileTail(os.path.join(self.tmp, "nope.txt"))
        self.assertEqual(tail.readRows(), [])
        self.assertIsNone(tail.header())


if __name__ == '__main__':
    unittest.main()
