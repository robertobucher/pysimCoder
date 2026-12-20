"""
Qt-free tests of supsisim.runtime.session / launcher.

Run from the repository root:
    python -m unittest discover -s Tests/unit -v
"""

import json
import os
import sys
import tempfile
import threading
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('PYSUPSICTRL', ROOT)
sys.path.insert(0, os.path.join(ROOT, 'toolbox', 'supsisim'))

from supsisim.runtime.session import RunConfig, RunSession, isSimTemplate

BUILD = """
import json, os
d = os.environ["PYSIM_RUN_DIR"]
blk = lambda n: {"nin": n, "nout": 0, "inputNames": ["u%d" % i for i in range(n)], "params": []}
json.dump({"Ts": 0.01, "blocks": {"A_0": blk(1), "B_1": blk(2)}},
          open(os.path.join(d, "context.json"), "w"))
"""


class Handle:
    def __init__(self, log, name):
        self.log, self.name = log, name

    def stop(self):
        self.log.append(("stop", self.name))


class Registry:
    def __init__(self, log, fail=()):
        self.log, self.fail, self.ctxs = log, fail, {}

    def get(self, funcName, hook):
        if hook != "preRun":
            return None

        def pre(ctx):
            self.ctxs[ctx.name] = ctx
            self.log.append(("pre", ctx.name))
            if ctx.name in self.fail:
                raise OSError("port in use")
            return Handle(self.log, ctx.name)
        return pre


class SessionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.log, self.status = [], []

    def make(self, model, template="sim.tmf", build=BUILD, fail=(), cleanup=None):
        cfg = RunConfig(
            diagram="d", template=template,
            buildCmd=[sys.executable, "-c", build],
            modelArgv=[sys.executable, "-c", model],
            blocks=[("A_0", "fa"), ("B_1", "fb")],
            cleanupPaths=[cleanup] if cleanup else [],
            baseDir=os.path.join(self.tmp.name, "runs"))
        self.reg = Registry(self.log, fail)
        return RunSession(cfg, self.reg, onStatus=self.status.append)

    def cleanupFile(self):
        p = os.path.join(self.tmp.name, "keep.txt")
        open(p, "w").close()
        return p

    def test_is_sim_template(self):
        self.assertTrue(isSimTemplate("sim.tmf"))
        self.assertTrue(isSimTemplate("fmusim.tmf"))
        self.assertFalse(isSimTemplate("rt.tmf"))

    def test_sim_run_order_and_cleanup(self):
        c = self.cleanupFile()
        s = self.make("import os, time\nassert os.environ['PYSIM_RUN_DIR']\n"
                      "time.sleep(0.1)", cleanup=c)
        self.assertTrue(s.run())
        self.assertEqual(self.reg.ctxs["A_0"].runDir, s.runDir)
        self.assertEqual(self.reg.ctxs["A_0"].nin, 1)
        self.assertEqual(self.reg.ctxs["B_1"].nin, 2)
        self.assertEqual([e for e in self.log if e[0] == "pre"],
                         [("pre", "A_0"), ("pre", "B_1")])
        self.assertEqual({e for e in self.log if e[0] == "stop"},
                         {("stop", "A_0"), ("stop", "B_1")})
        self.assertFalse(os.path.exists(c))

    def test_build_failure_starts_nothing(self):
        s = self.make("pass", build="import sys; sys.exit(1)")
        self.assertFalse(s.run())
        self.assertEqual(self.log, [])

    def test_hook_error_does_not_abort_run(self):
        s = self.make("pass", fail=("A_0",))
        self.assertTrue(s.run())
        self.assertIn(("pre", "B_1"), self.log)
        self.assertTrue(any("A_0" in m for m in self.status))

    def test_model_failure_stops_handles_and_reports(self):
        s = self.make("import sys; sys.exit(3)")
        self.assertFalse(s.run())
        self.assertIn(("stop", "A_0"), self.log)
        self.assertIn(("stop", "B_1"), self.log)
        self.assertTrue(any("3" in m for m in self.status))

    @unittest.skipIf(os.name == "nt", "SIGINT test is POSIX only")
    def test_stop_ends_model_gracefully(self):
        model = (
            "import os, signal, sys, time\n"
            "def h(*a):\n"
            "    open(os.path.join(os.environ['PYSIM_RUN_DIR'], 'got_sigint'), 'w').close()\n"
            "    sys.exit(1)\n"
            "signal.signal(signal.SIGINT, h)\n"
            "time.sleep(30)\n")
        s = self.make(model)
        threading.Timer(0.6, s.stop).start()
        self.assertTrue(s.run())
        self.assertTrue(os.path.exists(os.path.join(s.runDir, "got_sigint")))
        self.assertIn(("stop", "A_0"), self.log)

    def test_listen_only_waits_for_stop_and_keeps_build(self):
        c = self.cleanupFile()
        s = self.make("open(%r, 'w').write('x')" % os.path.join(self.tmp.name, "ran"),
                      template="rt.tmf", cleanup=c)
        result = []
        t = threading.Thread(target=lambda: result.append(s.run()))
        t.start()
        threading.Timer(0.5, s.stop).start()
        t.join(5)
        self.assertFalse(t.is_alive())
        self.assertEqual(result, [True])
        self.assertIn(("stop", "A_0"), self.log)
        self.assertTrue(os.path.exists(c))
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "ran")))

    def test_stop_before_run_is_clean(self):
        s = self.make("pass")
        s.stop()
        self.assertTrue(s.run())
        self.assertEqual(self.log, [])


if __name__ == '__main__':
    unittest.main()
