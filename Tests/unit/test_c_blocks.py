"""
Tests of the framed C sender blocks (UDPsocketTx, TCPsocketTxRx,
TCPsocketAsync): each is compiled with a small driver and received by the
Python frame listeners.

Run from the repository root:
    python -m unittest discover -s Tests/unit -v
"""

import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('PYSUPSICTRL', ROOT)
sys.path.insert(0, os.path.join(ROOT, 'toolbox', 'supsisim'))

from supsisim.runtime.datafile import DataFileTail
from supsisim.runtime.listeners import TcpFrameListener, UdpFrameListener

DRIVERS = os.path.join(ROOT, 'Tests', 'unit', 'c_drivers')
DEVICES = os.path.join(ROOT, 'CodeGen', 'Common', 'os_compatible_dev')
INCLUDE = os.path.join(ROOT, 'CodeGen', 'Common', 'include')


@unittest.skipIf(shutil.which("gcc") is None or os.name == "nt",
                 "needs gcc and a POSIX system")
class CBlockTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def run_driver(self, driver, block, listenerClass):
        exe = os.path.join(self.tmp, "drv")
        subprocess.run(["gcc", "-I", INCLUDE, os.path.join(DRIVERS, driver),
                        os.path.join(DEVICES, block), "-o", exe,
                        "-lpthread", "-lm"], check=True, timeout=60)
        path = os.path.join(self.tmp, "run", "B_1.txt")
        listener = listenerClass(path, ["a", "b"], 2, 0, host="127.0.0.1")
        try:
            subprocess.run([exe, str(listener.port)], check=True, timeout=10)
            tail = DataFileTail(path)
            rows = []
            end = time.time() + 2.0
            while time.time() < end:
                rows = tail.readRows() if not rows else rows + tail.readRows()
                if len(rows) >= 5:
                    break
                time.sleep(0.01)
        finally:
            listener.stop()
        return rows

    def check(self, rows):
        self.assertEqual(len(rows), 5)
        for k, row in enumerate(rows):
            self.assertAlmostEqual(row[0], k * 0.1, places=9)
            self.assertEqual(row[1:], (float(k), float(-k)))

    def test_udp_block_sends_frames(self):
        self.check(self.run_driver("udp_driver.c", "posix/UDPsocketTx.c",
                                   UdpFrameListener))

    def test_tcp_txrx_block_sends_frames(self):
        self.check(self.run_driver("tcp_txrx_driver.c",
                                   "posix/TCPsocketTxRx.c",
                                   TcpFrameListener))

    def test_tcp_async_block_sends_frames(self):
        self.check(self.run_driver("tcp_async_driver.c",
                                   "posix/TCPsocketAsync.c",
                                   TcpFrameListener))


if __name__ == '__main__':
    unittest.main()
