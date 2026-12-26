"""
Tests of the thin Qt bridge supsisim.runui.RunController, driven in a
QCoreApplication event loop with python -c stand-ins for build and model.
Skipped when no Qt binding is installed.

Run from the repository root:
    python -m unittest discover -s Tests/unit -v
"""

import io
import os
import shutil
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stdout

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('PYSUPSICTRL', ROOT)
sys.path.insert(0, os.path.join(ROOT, 'toolbox', 'supsisim'))

try:
    from supsisim.qtvers import QtCore, QTimer
    from supsisim.runui import RunController
    from supsisim.pyEdit import NewEditorMainWindow
except ImportError:  # pragma: no cover - no Qt binding
    RunController = None

from supsisim.runtime.session import RunConfig  # noqa: E402

PY = sys.executable


class FakeRegistry:
    def __init__(self, errors=(), hooks=None):
        self.errors = list(errors)
        self.hooks = hooks or {}

    def load(self):
        pass

    def get(self, funcName, hook):
        return self.hooks.get((funcName, hook))


@unittest.skipIf(RunController is None, "no Qt binding")
class RunControllerTests(unittest.TestCase):
    def setUp(self):
        self.app = QtCore.QCoreApplication.instance() or QtCore.QCoreApplication([])
        self.base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.base, True)

    def config(self, template="sim.tmf", build="pass", model="pass", blocks=()):
        return RunConfig("dgm", template, [PY, "-c", build], [PY, "-c", model],
                         list(blocks), [], self.base)

    def runController(self, cfg, registry, stopAfterMs=None):
        c = RunController()
        log = {"status": [], "finished": [], "threads": set()}
        c.status.connect(lambda m: (log["status"].append(m),
                                    log["threads"].add(threading.current_thread())))
        c.finished.connect(lambda ok: (log["finished"].append(ok),
                                       log["threads"].add(threading.current_thread()),
                                       self.app.quit()))
        out = io.StringIO()
        with redirect_stdout(out):
            c.start(cfg, registry)
            if stopAfterMs is not None:
                QTimer.singleShot(stopAfterMs, c.stop)
            QTimer.singleShot(20000, self.app.quit)
            self.app.exec()
        log["stdout"] = out.getvalue()
        return c, log

    def test_model_failure_summary_keeps_exit_code(self):
        c, log = self.runController(self.config(model="import sys; sys.exit(3)"),
                                    FakeRegistry())
        self.assertEqual(log["finished"], [False])
        self.assertFalse(c.active)
        self.assertTrue(c.summary.startswith("Run failed"))
        self.assertIn("model exited with code 3", c.summary)
        self.assertIn("model exited with code 3", log["stdout"])
        self.assertEqual(log["threads"], {threading.main_thread()})

    def test_problems_listed_in_successful_summary(self):
        def boom(ctx):
            raise OSError("[Errno 48] Address already in use")
        reg = FakeRegistry(errors=["lib.badBlk: SyntaxError"],
                           hooks={("netBlk", "preRun"): boom})
        c, log = self.runController(self.config(blocks=[("net_1", "netBlk")]), reg)
        self.assertEqual(log["finished"], [True])
        self.assertIn("2 problems", c.summary)
        self.assertIn("net_1: [Errno 48] Address already in use", c.summary)
        self.assertIn("lib.badBlk: SyntaxError", c.summary)
        self.assertIn("Address already in use", log["stdout"])

    def test_clean_run_summary(self):
        c, log = self.runController(self.config(), FakeRegistry())
        self.assertEqual(log["finished"], [True])
        self.assertEqual(c.summary, "Run finished")

    def test_stop_listen_only(self):
        c, log = self.runController(self.config(template="rt.tmf"), FakeRegistry(),
                                    stopAfterMs=300)
        self.assertEqual(log["finished"], [True])
        self.assertEqual(c.summary, "Run stopped")

    def test_shutdown_stops_running_model(self):
        c = RunController()
        with redirect_stdout(io.StringIO()):
            c.start(self.config(model="import time; time.sleep(30)"), FakeRegistry())
            self.assertTrue(c.active)
            self.assertTrue(c.shutdown(5.0))
        self.assertFalse(c.workerAlive)



class FakeAction:
    def __init__(self):
        self.enabled = True

    def setEnabled(self, on):
        self.enabled = on

    def setIcon(self, icon): pass
    def setText(self, text): pass
    def setToolTip(self, text): pass
    def setStatusTip(self, text): pass


class FakeScene:
    def __init__(self):
        self.runController = type("Ctrl", (), {"active": False,
                                               "stop": lambda self: None})()
        self.codegens = 0

    def simrun(self):
        self.runController.active = True

    def codegen(self, flag):
        self.codegens += 1
        return True


@unittest.skipIf(RunController is None, "no Qt binding")
class EditorRunActionTests(unittest.TestCase):
    """Generate C-code must not run make clean under an active run."""

    def window(self):
        return type("W", (), {"scene": FakeScene(), "runAction": FakeAction(),
                              "codegenAction": FakeAction(),
                              "runicon": None, "stopicon": None,
                              "topWindow": lambda self: self,
                              "checkSubsystems": lambda self: True})()

    def test_codegen_disabled_while_running(self):
        w = self.window()
        NewEditorMainWindow.runAct(w)
        self.assertFalse(w.codegenAction.enabled)
        self.assertFalse(NewEditorMainWindow.codegenAct(w))
        self.assertEqual(w.scene.codegens, 0)
        w.scene.runController.active = False
        NewEditorMainWindow.runFinished(w, True)
        self.assertTrue(w.codegenAction.enabled)
        self.assertTrue(NewEditorMainWindow.codegenAct(w))
        self.assertEqual(w.scene.codegens, 1)


if __name__ == '__main__':
    unittest.main()
