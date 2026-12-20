"""
Qt-free tests of run directories and the hook registry
(supsisim.runtime.rundir, supsisim.runtime.hooks).

Run from the repository root:
    python -m unittest discover -s Tests/unit -v
"""

import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
from datetime import datetime

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('PYSUPSICTRL', ROOT)
sys.path.insert(0, os.path.join(ROOT, 'toolbox', 'supsisim'))

import supsisim.runtime.hooks as hooksmod  # noqa: E402
from supsisim.runtime.hooks import HookRegistry, PRE_RUN, ON_DOUBLE_CLICK  # noqa: E402
from supsisim.runtime.rundir import newRunDir, newestRunDir  # noqa: E402

FIXTURE = os.path.join(ROOT, 'Tests', 'unit', 'rcpblk_fixture')


class HookRegistryTests(unittest.TestCase):
    def test_hook_found_by_function_name(self):
        r = HookRegistry(FIXTURE); r.load()
        self.assertEqual(r.get("fakeBlk", PRE_RUN)(None), "pre")
        self.assertIsNone(r.get("fakeBlk", ON_DOUBLE_CLICK))
        self.assertIsNone(r.get("join", PRE_RUN))
        self.assertIsNone(r.get("unknownBlk", PRE_RUN))

    def test_broken_module_reported_not_fatal(self):
        r = HookRegistry(FIXTURE); r.load()
        self.assertTrue(any("brokenBlk" in e for e in r.errors))

    def test_load_idempotent(self):
        r = HookRegistry(FIXTURE); r.load(); n = len(r.errors); r.load()
        self.assertEqual(len(r.errors), n)

    def test_concurrent_load_and_get_see_full_registry(self):
        r = HookRegistry(FIXTURE)
        realImport = hooksmod.importlib.import_module

        def slowImport(name, *a, **k):
            time.sleep(0.1)
            return realImport(name, *a, **k)

        start = threading.Barrier(2)
        seen = {}

        def loader():
            start.wait(); r.load(); seen["loader"] = r.get("fakeBlk", PRE_RUN)

        def getter():
            start.wait(); time.sleep(0.02)
            r.load(); seen["getter"] = r.get("fakeBlk", PRE_RUN)

        with mock.patch.object(hooksmod.importlib, "import_module", slowImport):
            ts = [threading.Thread(target=loader), threading.Thread(target=getter)]
            for t in ts: t.start()
            for t in ts: t.join(10)
        self.assertIsNotNone(seen.get("loader"))
        self.assertIsNotNone(seen.get("getter"))
        self.assertEqual(seen["getter"](None), "pre")

    def test_get_without_explicit_load(self):
        r = HookRegistry(FIXTURE)
        self.assertTrue(r.has("fakeBlk"))
        self.assertIsNotNone(r.get("fakeBlk", PRE_RUN))

    def test_real_rcpblk_tree_loads(self):
        d = os.path.join(ROOT, "resources", "blocks", "rcpBlk")
        r = HookRegistry(d); r.load()
        self.assertEqual(r.errors, [])
        self.assertTrue(r.has("printBlk"))
        self.assertTrue(r.has("TCPsocketTxRxBlk"))
        self.assertTrue(r.has("scopeStream") or not os.path.exists(
            os.path.join(d, "output", "scopeStream.py")))

    def test_network_blocks_expose_hooks(self):
        r = HookRegistry(os.path.join(ROOT, "resources", "blocks", "rcpBlk")); r.load()
        for fn in ("UDPsocketTxBlk", "TCPsocketTxRxBlk", "TCPsocketAsyncBlk"):
            self.assertIsNotNone(r.get(fn, PRE_RUN), fn)
            self.assertIsNotNone(r.get(fn, ON_DOUBLE_CLICK), fn)
        self.assertIsNotNone(r.get("scopeSimBlk", ON_DOUBLE_CLICK))
        self.assertIsNone(r.get("scopeSimBlk", PRE_RUN))
        self.assertIsNone(r.get("printBlk", PRE_RUN))


class RunDirTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_new_run_dir_unique_and_newest(self):
        now = datetime(2026, 12, 20, 10, 0, 0)
        a = newRunDir("dgm", self.tmp, now); b = newRunDir("dgm", self.tmp, now)
        self.assertNotEqual(a, b)
        self.assertTrue(os.path.basename(a).startswith("dgm_20261220-100000"))
        os.utime(a, (1e9 + 10, 1e9 + 10)); os.utime(b, (1e9, 1e9))
        self.assertEqual(newestRunDir("dgm", self.tmp), a)
        self.assertIsNone(newestRunDir("other", self.tmp))

    def test_newest_run_dir_ignores_other_diagrams(self):
        now = datetime(2026, 12, 20, 10, 0, 0)
        a = newRunDir("disk", self.tmp, now)
        b = newRunDir("disk_sim", self.tmp, now)
        os.utime(a, (1e9, 1e9)); os.utime(b, (1e9 + 10, 1e9 + 10))
        self.assertEqual(newestRunDir("disk", self.tmp), a)


if __name__ == '__main__':
    unittest.main()
