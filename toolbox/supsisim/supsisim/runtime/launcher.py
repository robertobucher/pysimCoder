"""Launchers for the model process (Qt-free)."""

import os
import signal
import subprocess
import threading


class LocalProcessLauncher:
    """Runs the model as a local child process (stdout/stderr inherited)."""

    def __init__(self, argv, stopTimeout=2.0):
        self.argv = list(argv)
        self.stopTimeout = stopTimeout
        self._lock = threading.Lock()
        self._proc = None
        self._stopped = False

    def start(self, env):
        with self._lock:
            if self._stopped:
                return
            full = dict(os.environ)
            full.update(env or {})
            self._proc = subprocess.Popen(self.argv, env=full)

    def wait(self):
        with self._lock:
            proc = self._proc
        if proc is None:
            return 0
        return proc.wait()

    def stop(self):
        with self._lock:
            self._stopped = True
            proc = self._proc
        if proc is None or proc.poll() is not None:
            return
        if os.name == "nt":
            proc.terminate()
            return
        try:
            proc.send_signal(signal.SIGINT)
            proc.wait(self.stopTimeout)
        except subprocess.TimeoutExpired:
            proc.kill()
        except OSError:
            pass


class NoLauncher:
    """Listen-only: wait() blocks until stop() and returns 0."""

    def __init__(self):
        self._event = threading.Event()

    def start(self, env):
        pass

    def wait(self):
        self._event.wait()
        return 0

    def stop(self):
        self._event.set()
