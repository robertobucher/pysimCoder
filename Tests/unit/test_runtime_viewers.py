"""
Qt-free tests of the plotter launcher (supsisim.runtime.viewers).

Run from the repository root:
    python -m unittest discover -s Tests/unit -v
"""

import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('PYSUPSICTRL', ROOT)
sys.path.insert(0, os.path.join(ROOT, 'toolbox', 'supsisim'))

from supsisim.runtime.context import BlockContext  # noqa: E402
from supsisim.runtime.viewers import plotterArgv, openPlotter  # noqa: E402


class ViewerTests(unittest.TestCase):
    def test_plotter_argv(self):
        ctx = BlockContext("UDP_1", 2, 0, ["a", "b"], 0.01, [], "/r")
        self.assertEqual(plotterArgv(ctx)[1:], ["-m", "supsisim.plotter", os.path.join("/r", "UDP_1.txt"), "a", "b"])

    def test_plotter_argv_default_names(self):
        ctx = BlockContext("UDP_1", 2, 0, [], 0.01, [], "/r")
        self.assertEqual(plotterArgv(ctx)[-2:], ["u0", "u1"])

    def test_plotter_argv_follows_diagram_runs(self):
        runDir = os.path.join("/base", "dgm_20261220-100000")
        ctx = BlockContext("UDP_1", 2, 0, ["a", "b"], 0.01, [], runDir,
                           diagram="dgm")
        self.assertEqual(plotterArgv(ctx)[1:],
                         ["-m", "supsisim.plotter",
                          "--follow", "/base", "dgm", "UDP_1",
                          os.path.join(runDir, "UDP_1.txt"), "a", "b"])

    def test_block_context_diagram_defaults_empty(self):
        self.assertEqual(BlockContext("X_1", 0, 0, [], 0.0, [], "/r").diagram, "")

    def test_open_plotter_with_missing_file_still_launches(self):
        calls = []
        openPlotter(BlockContext("X_1", 0, 0, [], 0.0, [], "/missing"), popen=lambda argv, **kw: calls.append(argv))
        self.assertEqual(len(calls), 1)

    def test_open_plotter_sets_pythonpath(self):
        kws = []
        openPlotter(BlockContext("X_1", 0, 0, [], 0.0, [], "/m"), popen=lambda argv, **kw: kws.append(kw))
        pp = kws[0]["env"]["PYTHONPATH"].split(os.pathsep)
        self.assertTrue(os.path.isdir(os.path.join(pp[0], "supsisim")))


if __name__ == '__main__':
    unittest.main()
