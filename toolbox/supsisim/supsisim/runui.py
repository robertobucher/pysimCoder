"""RunController: thin Qt bridge running a RunSession on a worker thread.

The session logic lives in the Qt-free supsisim.runtime package. This class
only moves the blocking calls off the GUI thread and delivers status and
completion back to it through queued signals.
"""

import threading

from supsisim.qtvers import *
from supsisim.runtime.session import RunSession, _defaultFactory


class RunController(QObject):
    status = pyqtSignal(str)
    finished = pyqtSignal(bool)

    # Emitted from worker threads; queued into the GUI thread and re-emitted
    # there through the public signals above.
    _workerStatus = pyqtSignal(str)
    _workerFinished = pyqtSignal(bool)
    _workerProgress = pyqtSignal(str)

    def __init__(self, parent=None):
        super(RunController, self).__init__(parent)
        self._session = None
        self._thread = None
        self._active = False
        self._stopRequested = False
        self._problems = []
        self.summary = ""
        self._workerStatus.connect(self._onWorkerStatus,
                                   Qt.ConnectionType.QueuedConnection)
        self._workerFinished.connect(self._onWorkerFinished,
                                     Qt.ConnectionType.QueuedConnection)
        self._workerProgress.connect(self._onWorkerProgress,
                                     Qt.ConnectionType.QueuedConnection)

    @property
    def active(self):
        return self._active

    @property
    def runDir(self):
        return self._session.runDir if self._session is not None else None

    @property
    def workerAlive(self):
        return self._thread is not None and self._thread.is_alive()

    def _post(self, msg):
        print(msg)
        self.status.emit(msg)

    def start(self, config, registry):
        if self._active:
            self._post("A run is already active")
            return
        emit = self._workerStatus.emit
        # Progress messages are sent straight through; everything coming
        # from RunSession or the registry is a problem kept for the summary.
        progress = self._workerProgress.emit

        def factory(cfg, sim):
            progress("Running model..." if sim else "Listening (press Stop to end)")
            return _defaultFactory(cfg, sim)

        session = RunSession(config, registry, onStatus=emit,
                             launcherFactory=factory)
        self._session = session
        self._active = True
        self._stopRequested = False
        self._problems = []
        self.summary = ""
        self._post("Building...")

        def work():
            ok = False
            try:
                registry.load()
                for err in registry.errors:
                    emit("hook load: %s" % err)
                ok = bool(session.run())
            except Exception as e:
                emit("run: %s" % e)
            finally:
                self._workerFinished.emit(ok)

        self._thread = threading.Thread(target=work, name="pysim-run", daemon=True)
        self._thread.start()

    def stop(self):
        session = self._session
        if not self._active or session is None:
            return
        self._stopRequested = True
        self._post("Stopping...")
        # RunSession.stop() may block up to ~2 s: keep it off the GUI thread.
        threading.Thread(target=session.stop, name="pysim-stop",
                         daemon=True).start()

    def shutdown(self, timeout=5.0):
        """Stop an active run and wait for it (blocking; for editor close).

        Returns True when no run is left running."""
        if self._session is not None and self.workerAlive:
            self._stopRequested = True
            self._session.stop()
            self._thread.join(timeout)
        return not self.workerAlive

    def _summary(self, ok):
        if self._stopRequested:
            base = "Run stopped"
        else:
            base = "Run finished" if ok else "Run failed"
        if not self._problems:
            return base
        text = "; ".join(self._problems)
        if base == "Run failed":
            return "%s: %s" % (base, text)
        n = len(self._problems)
        return "%s (%d problem%s: %s)" % (base, n, "" if n == 1 else "s", text)

    def _onWorkerProgress(self, msg):
        self._post(msg)

    def _onWorkerStatus(self, msg):
        self._problems.append(msg)
        self._post(msg)

    def _onWorkerFinished(self, ok):
        self._active = False
        self.summary = self._summary(ok)
        self._post(self.summary)
        self.finished.emit(ok)
