"""TCP and UDP listeners receiving ``pysim`` frames into a run data file.

Each listener is bound when its constructor returns. A single daemon thread
does all file writes; ``stop()`` signals it, joins, then closes the file.
"""

import socket
import threading

from .datafile import DataFileWriter
from .frame import FrameParser, parseDatagram

_TIMEOUT = 0.1


class _Listener:
    _kind = socket.SOCK_STREAM

    def __init__(self, path, names, nin, port, host="0.0.0.0"):
        self._nin = nin
        self._stop = threading.Event()
        self._sock = socket.socket(socket.AF_INET, self._kind)
        try:
            if self._kind == socket.SOCK_STREAM:
                self._sock.setsockopt(socket.SOL_SOCKET,
                                      socket.SO_REUSEADDR, 1)
            self._sock.bind((host, port))
            if self._kind == socket.SOCK_STREAM:
                self._sock.listen(1)
            self._sock.settimeout(_TIMEOUT)
            self._writer = DataFileWriter(path, names)
        except BaseException:
            self._sock.close()
            raise
        self._port = self._sock.getsockname()[1]
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    @property
    def port(self):
        return self._port

    def stop(self):
        self._stop.set()
        self._thread.join()
        self._sock.close()
        self._writer.close()

    def _run(self):
        raise NotImplementedError


class TcpFrameListener(_Listener):
    def _run(self):
        while not self._stop.is_set():
            try:
                conn, _ = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            with conn:
                self._serve(conn)

    def _serve(self, conn):
        conn.settimeout(_TIMEOUT)
        parser = FrameParser(self._nin)
        while not self._stop.is_set():
            try:
                data = conn.recv(65536)
            except socket.timeout:
                continue
            except OSError:
                return
            if not data:
                return
            for t, values in parser.feed(data):
                self._writer.write(t, values)
            self._writer.flush()


class UdpFrameListener(_Listener):
    _kind = socket.SOCK_DGRAM

    def _run(self):
        while not self._stop.is_set():
            try:
                data, _ = self._sock.recvfrom(65536)
            except socket.timeout:
                continue
            except OSError:
                return
            frame = parseDatagram(data, self._nin)
            if frame is not None:
                self._writer.write(*frame)
                self._writer.flush()


def _names(ctx):
    return list(ctx.inputNames) or ["u%d" % i for i in range(ctx.nin)]


def startTcpListener(ctx):
    if ctx.nout > 0:
        return None
    return TcpFrameListener(ctx.dataFile, _names(ctx), ctx.nin,
                            int(ctx.param("Port")))


def startUdpListener(ctx):
    return UdpFrameListener(ctx.dataFile, _names(ctx), ctx.nin,
                            int(ctx.param("Port")))
