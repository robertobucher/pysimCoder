"""TCP and UDP listeners receiving ``pysim`` frames into a run data file.

Each listener is bound when its constructor returns. A single daemon thread
does all file writes; ``stop()`` signals it, joins, then closes the file.
After ``stop()`` is signalled the thread still drains what the sender already
queued (TCP: until EOF, an idle read or DRAIN_S; UDP: until the socket queue
is empty or DRAIN_S), so samples sent just before the model exited are kept.
"""

import os
import socket
import threading
import time

from .datafile import DataFileWriter
from .frame import FrameParser, parseDatagram
from .hooks import NoListener

_TIMEOUT = 0.1
DRAIN_S = 1.5


def reuseOption(osName=None):
    """Socket option for TCP listeners, or None.

    SO_REUSEADDR lets a POSIX listener rebind a port in TIME_WAIT; on Windows
    it would let a second socket bind a port already in use, so it is not set
    there (SO_EXCLUSIVEADDRUSE is used instead when available).
    """
    if (osName or os.name) != "nt":
        return socket.SO_REUSEADDR
    return getattr(socket, "SO_EXCLUSIVEADDRUSE", None)


class _Listener:
    _kind = socket.SOCK_STREAM

    def __init__(self, path, names, nin, port, host="0.0.0.0"):
        self._nin = nin
        self._stop = threading.Event()
        self._stopDeadline = None
        self._stopLock = threading.Lock()
        self._closed = False
        self._sock = socket.socket(socket.AF_INET, self._kind)
        try:
            opt = reuseOption()
            if self._kind == socket.SOCK_STREAM and opt is not None:
                self._sock.setsockopt(socket.SOL_SOCKET, opt, 1)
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
        with self._stopLock:
            if self._closed:
                return
            self._closed = True
        self._stopDeadline = time.monotonic() + DRAIN_S
        self._stop.set()
        self._thread.join()
        self._sock.close()
        self._writer.close()

    def _pastDeadline(self):
        deadline = self._stopDeadline
        return (self._stop.is_set() and deadline is not None
                and time.monotonic() >= deadline)

    def _run(self):
        raise NotImplementedError


class TcpFrameListener(_Listener):
    def _run(self):
        # A connection already queued when stop() is signalled is still
        # accepted and drained; an empty accept queue ends the loop.
        while not self._pastDeadline():
            try:
                conn, _ = self._sock.accept()
            except socket.timeout:
                if self._stop.is_set():
                    return
                continue
            except OSError:
                return
            with conn:
                self._serve(conn)

    def _serve(self, conn):
        conn.settimeout(_TIMEOUT)
        parser = FrameParser(self._nin)
        while not self._pastDeadline():
            try:
                data = conn.recv(65536)
            except socket.timeout:
                if self._stop.is_set():
                    return   # stopping and the sender is idle: drained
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
        while not self._pastDeadline():
            try:
                data, _ = self._sock.recvfrom(65536)
            except socket.timeout:
                if self._stop.is_set():
                    return   # socket queue drained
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
        raise NoListener("block has outputs")
    return TcpFrameListener(ctx.dataFile, _names(ctx), ctx.nin,
                            int(ctx.param("Port")))


def startUdpListener(ctx):
    return UdpFrameListener(ctx.dataFile, _names(ctx), ctx.nin,
                            int(ctx.param("Port")))
