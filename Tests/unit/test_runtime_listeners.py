"""
Qt-free tests of the TCP/UDP frame listeners (supsisim.runtime.listeners).

Run from the repository root:
    python -m unittest discover -s Tests/unit -v
"""

import os
import shutil
import socket
import sys
import tempfile
import time
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('PYSUPSICTRL', ROOT)
sys.path.insert(0, os.path.join(ROOT, 'toolbox', 'supsisim'))

from supsisim.runtime.context import BlockContext
from supsisim.runtime.frame import packFrame
from supsisim.runtime.hooks import NoListener
from supsisim.runtime.listeners import (TcpFrameListener, UdpFrameListener,
                                        reuseOption, startTcpListener,
                                        startUdpListener)


def wait_for_rows(path, n, timeout=2.0):
    end = time.time() + timeout
    while time.time() < end:
        try:
            with open(path) as f:
                if len(f.read().splitlines()) >= n + 1:
                    return True
        except OSError:
            pass
        time.sleep(0.01)
    return False


class ListenerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "run", "B_1.txt")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def read(self, path):
        with open(path) as f:
            return f.read()

    def lines(self):
        return self.read(self.path).splitlines()

    def test_tcp_listener_writes_rows(self):
        l = TcpFrameListener(self.path, ["a", "b"], 2, 0)
        with socket.create_connection(("127.0.0.1", l.port)) as s:
            s.sendall(packFrame(0.0, [1, 2]) + packFrame(0.1, [3, 4]))
        wait_for_rows(self.path, 2)
        l.stop()
        self.assertEqual(self.lines(),
                         ["# time a b", "0 1 2", "0.1 3 4"])

    def test_tcp_listener_accepts_reconnect(self):
        l = TcpFrameListener(self.path, ["a"], 1, 0)
        for i in range(2):
            with socket.create_connection(("127.0.0.1", l.port)) as s:
                s.sendall(packFrame(float(i), [i + 10]))
            self.assertTrue(wait_for_rows(self.path, i + 1))
        l.stop()
        self.assertEqual(self.lines(),
                         ["# time a", "0 10", "1 11"])

    def test_udp_listener_writes_rows_and_drops_bad(self):
        l = UdpFrameListener(self.path, ["a"], 1, 0)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            addr = ("127.0.0.1", l.port)
            s.sendto(packFrame(0.0, [1]), addr)
            s.sendto(b"garbage", addr)
            s.sendto(packFrame(0.5, [2]), addr)
            self.assertTrue(wait_for_rows(self.path, 2))
        l.stop()
        self.assertEqual(self.lines(),
                         ["# time a", "0 1", "0.5 2"])

    def test_port_in_use_raises(self):
        a = TcpFrameListener(self.path, ["a"], 1, 0)
        with self.assertRaises(OSError):
            TcpFrameListener(self.path + "2", ["a"], 1, a.port)
        a.stop()

    def test_start_tcp_listener_refuses_blocks_with_outputs(self):
        ctx = BlockContext("T_1", 1, 1, ["a"], 0.01,
                           [{"name": "Port", "value": 0, "type": 1}], self.tmp)
        with self.assertRaises(NoListener) as cm:
            startTcpListener(ctx)
        self.assertEqual(str(cm.exception), "block has outputs")

    def test_start_functions_use_context(self):
        ctx = BlockContext("T_1", 2, 0, [], 0.01,
                           [{"name": " Port ", "value": "0", "type": 1}],
                           self.tmp)
        l = startTcpListener(ctx)
        u = startUdpListener(ctx)
        l.stop()
        u.stop()
        self.assertEqual(self.read(ctx.dataFile), "# time u0 u1\n")

    def test_tcp_stop_drains_buffered_data(self):
        n = 50000
        l = TcpFrameListener(self.path, ["a", "b"], 2, 0)
        payload = b"".join(packFrame(i * 0.001, [i, -i]) for i in range(n))
        with socket.create_connection(("127.0.0.1", l.port)) as s:
            s.sendall(payload)
        l.stop()
        self.assertEqual(len(self.lines()), n + 1)

    def test_tcp_stop_accepts_pending_connection(self):
        l = TcpFrameListener(self.path, ["a"], 1, 0)
        l._stop.set()   # listener already stopping when the sender connects
        with socket.create_connection(("127.0.0.1", l.port)) as s:
            s.sendall(packFrame(0.0, [1]))
        l.stop()
        self.assertEqual(self.lines(), ["# time a", "0 1"])

    def test_udp_stop_drains_queued_datagrams(self):
        n = 200
        l = UdpFrameListener(self.path, ["a"], 1, 0)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            for i in range(n):
                s.sendto(packFrame(float(i), [i]), ("127.0.0.1", l.port))
        l.stop()
        self.assertEqual(len(self.lines()), n + 1)

    def test_double_stop_is_harmless(self):
        for cls in (TcpFrameListener, UdpFrameListener):
            l = cls(self.path, ["a"], 1, 0)
            l.stop()
            l.stop()

    def test_reuse_option_not_reuseaddr_on_windows(self):
        self.assertEqual(reuseOption("posix"), socket.SO_REUSEADDR)
        self.assertNotEqual(reuseOption("nt"), socket.SO_REUSEADDR)
        self.assertEqual(reuseOption("nt"),
                         getattr(socket, "SO_EXCLUSIVEADDRUSE", None))

    def test_stop_is_prompt(self):
        for cls in (TcpFrameListener, UdpFrameListener):
            l = cls(self.path, ["a"], 1, 0)
            t0 = time.time()
            l.stop()
            self.assertLess(time.time() - t0, 1.0)


if __name__ == '__main__':
    unittest.main()
