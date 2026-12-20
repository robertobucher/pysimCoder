"""
Qt-free tests of the block context file (supsisim.runtime.context).

Run from the repository root:
    python -m unittest discover -s Tests/unit -v
"""

import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import numpy

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('PYSUPSICTRL', ROOT)
sys.path.insert(0, os.path.join(ROOT, 'toolbox', 'supsisim'))

from supsisim.RCPblk import RCPblk, RcpParam
from supsisim.runtime.context import (CTX_PLACEHOLDER, contextForBlock,
                                      ctxString, inputNames, loadContexts,
                                      resolveCtxPlaceholders, writeContextFile)


def blk(name, fcn, pin, pout, params=()):
    b = RCPblk(fcn, pin, pout, [0, 0], 1, list(params))
    b.name = name
    return b


class ContextTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def test_input_names_single_and_multi_output(self):
        src1 = blk("Gain_3", "matmult", [], [1])
        src2 = blk("Sys_0", "css", [], [2, 3])
        sink = blk("Scope_Sim_5", "scopeSim", [1, 3], [])
        self.assertEqual(inputNames([src1, src2, sink])["Scope_Sim_5"],
                         ["Gain_3", "Sys_0:2"])

    def test_input_names_fallback(self):
        sink = blk("Scope_Sim_5", "scopeSim", [7], [])
        self.assertEqual(inputNames([sink])["Scope_Sim_5"], ["u0"])

    def test_ctx_string(self):
        self.assertEqual(ctxString("A", ["b", "c:2"]), "A b c:2")

    def test_placeholder_resolved(self):
        p = RcpParam("Context", CTX_PLACEHOLDER, RcpParam.Type.STR)
        sink = blk("Scope_Sim_5", "scopeSim", [1], [], [p])
        resolveCtxPlaceholders([blk("Gain_3", "matmult", [], [1]), sink])
        self.assertEqual(p.value, "Scope_Sim_5 Gain_3")

    def test_context_roundtrip(self):
        params = [RcpParam("IP Addr", "127.0.0.1", RcpParam.Type.STR),
                  RcpParam(" Port", 5005, RcpParam.Type.INT)]
        udp = blk("UDPsocketTx_1", "UDPsocketTx", [1], [], params)
        writeContextFile(self.tmp, [blk("Gain_3", "matmult", [], [1]), udp], 0.01)
        ctx = loadContexts(self.tmp)["UDPsocketTx_1"]
        self.assertEqual((ctx.nin, ctx.Ts, ctx.param("Port"), ctx.inputNames),
                         (1, 0.01, 5005, ["Gain_3"]))
        self.assertEqual(ctx.dataFile, os.path.join(self.tmp, "UDPsocketTx_1.txt"))
        with self.assertRaises(KeyError):
            ctx.param("Nope")

    def test_numpy_values_serialised(self):
        p = RcpParam("Vec", numpy.array([1.0, 2.0]), RcpParam.Type.DOUBLE)
        b = blk("Vec_1", "vec", [], [1], [p])
        writeContextFile(self.tmp, [b], 0.1)
        ctx = loadContexts(self.tmp)["Vec_1"]
        self.assertEqual(ctx.param("Vec"), [1.0, 2.0])

    def test_context_write_is_atomic(self):
        import supsisim.runtime.context as ctxmod
        writeContextFile(self.tmp, [blk("A_1", "a", [], [1])], 0.1)

        def partialDump(data, f, **kw):
            f.write('{"Ts": 0.2, "blo')
            f.flush()
            raise OSError("disk full")

        with mock.patch.object(ctxmod.json, "dump", partialDump):
            with self.assertRaises(OSError):
                writeContextFile(self.tmp, [blk("B_1", "b", [], [1])], 0.2)
        # A reader still sees the previous, complete file ...
        self.assertEqual(list(loadContexts(self.tmp)), ["A_1"])
        # ... and no temporary file is left behind.
        self.assertEqual(os.listdir(self.tmp), ["context.json"])
        writeContextFile(self.tmp, [blk("B_1", "b", [], [1])], 0.2)
        self.assertEqual(list(loadContexts(self.tmp)), ["B_1"])
        self.assertEqual(os.listdir(self.tmp), ["context.json"])

    def test_context_for_missing_run(self):
        ctx = contextForBlock(os.path.join(self.tmp, "none"), "X_1")
        self.assertEqual((ctx.nin, ctx.inputNames), (0, []))
        self.assertEqual((ctx.nout, ctx.Ts, ctx.params), (0, 0.0, []))


    def test_scope_sim_block_gets_resolved_context(self):
        sys.path.insert(0, os.path.join(ROOT, "resources", "blocks", "rcpBlk"))
        from output.scopeSimBlk import scopeSimBlk
        s = scopeSimBlk([1])
        s.name = "Scope_Sim_2"
        resolveCtxPlaceholders([blk("Gain_3", "matmult", [], [1]), s])
        self.assertEqual(s.params_list[0].value, "Scope_Sim_2 Gain_3")


if __name__ == '__main__':
    unittest.main()
