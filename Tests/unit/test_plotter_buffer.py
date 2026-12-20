"""Qt-free tests of the plotter's SeriesBuffer, argument parsing and
RunFollower (supsisim.plotter)."""

import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('PYSUPSICTRL', ROOT)
sys.path.insert(0, os.path.join(ROOT, 'toolbox', 'supsisim'))

from supsisim.plotter import (NO_RUN, RunFollower, SeriesBuffer,  # noqa: E402
                              parseArgs)
from supsisim.runtime.rundir import newRunDir  # noqa: E402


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



class ParseArgsTests(unittest.TestCase):
    def test_plain_file_and_names(self):
        self.assertEqual(parseArgs(["f.txt", "a", "b"]), ("f.txt", ["a", "b"], None))

    def test_follow_option(self):
        self.assertEqual(
            parseArgs(["--follow", "/base", "dgm", "S_1", "f.txt", "a"]),
            ("f.txt", ["a"], ("/base", "dgm", "S_1")))

    def test_bad_args(self):
        self.assertIsNone(parseArgs([]))
        self.assertIsNone(parseArgs(["--follow", "/base", "dgm"]))
        self.assertIsNone(parseArgs(["--follow", "/base", "dgm", "S_1"]))


class RunFollowerTests(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.base, True)
        self.follow = (self.base, "dgm", "S_1")
        self.none = os.path.join(self.base, "<none>", "S_1.txt")

    def run_dir(self, sec, mtime):
        d = newRunDir("dgm", self.base, datetime(2026, 12, 20, 10, 0, sec))
        os.utime(d, (mtime, mtime))
        return d

    def test_no_run_yet(self):
        f = RunFollower(self.none, self.follow, interval=0)
        self.assertIsNone(f.check())
        self.assertEqual(f.idleStatus(), NO_RUN)
        self.assertEqual(NO_RUN, "No run yet \u2014 press Run")

    def test_switches_to_first_and_newer_runs(self):
        f = RunFollower(self.none, self.follow, interval=0)
        a = self.run_dir(0, 1e9)
        self.assertEqual(f.check(), os.path.join(a, "S_1.txt"))
        self.assertEqual(f.path, os.path.join(a, "S_1.txt"))
        self.assertIsNone(f.check())
        self.assertTrue(f.idleStatus().startswith("No data yet"))
        b = self.run_dir(1, 1e9 + 10)
        self.assertEqual(f.check(), os.path.join(b, "S_1.txt"))
        self.assertIsNone(f.check())

    def test_keeps_current_run_when_it_is_newest(self):
        a = self.run_dir(0, 1e9 + 10)
        self.run_dir(1, 1e9)    # older by mtime
        f = RunFollower(os.path.join(a, "S_1.txt"), self.follow, interval=0)
        self.assertIsNone(f.check())

    def test_ignores_other_diagrams(self):
        f = RunFollower(self.none, self.follow, interval=0)
        newRunDir("other", self.base)
        newRunDir("dgm_sim", self.base)
        self.assertIsNone(f.check())
        self.assertEqual(f.idleStatus(), NO_RUN)

    def test_without_follow_never_switches(self):
        p = os.path.join(self.base, "x", "S_1.txt")
        f = RunFollower(p, None, interval=0)
        self.run_dir(0, 1e9)
        self.assertIsNone(f.check())
        self.assertEqual(f.idleStatus(), "No data yet: " + p)

    def test_check_is_throttled(self):
        now = [100.0]
        f = RunFollower(self.none, self.follow, interval=0.5,
                        clock=lambda: now[0])
        self.assertIsNone(f.check())
        a = self.run_dir(0, 1e9)
        now[0] += 0.1
        self.assertIsNone(f.check())        # too soon
        now[0] += 0.5
        self.assertEqual(f.check(), os.path.join(a, "S_1.txt"))


if __name__ == '__main__':
    unittest.main()
