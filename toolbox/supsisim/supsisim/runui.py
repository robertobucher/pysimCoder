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

    def __init__(self, parent=None):
        super(RunController, self).__init__(parent)
        self._session = None
        self._active = False
        self._workerStatus.connect(self._onWorkerStatus,
                                   Qt.ConnectionType.QueuedConnection)
        self._workerFinished.connect(self._onWorkerFinished,
                                     Qt.ConnectionType.QueuedConnection)

    @property
    def active(self):
        return self._active

    @property
    def runDir(self):
        return self._session.runDir if self._session is not None else None

    def start(self, config, registry):
        if self._active:
            self.status.emit("A run is already active")
            return
        emit = self._workerStatus.emit

        def factory(cfg, sim):
            emit("Running model..." if sim else "Listening (press Stop to end)")
            return _defaultFactory(cfg, sim)

        session = RunSession(config, registry, onStatus=emit,
                             launcherFactory=factory)
        self._session = session
        self._active = True
        self.status.emit("Building...")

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

        threading.Thread(target=work, name="pysim-run", daemon=True).start()

    def stop(self):
        session = self._session
        if not self._active or session is None:
            return
        self.status.emit("Stopping...")
        # RunSession.stop() may block up to ~2 s: keep it off the GUI thread.
        threading.Thread(target=session.stop, name="pysim-stop",
                         daemon=True).start()

    def _onWorkerStatus(self, msg):
        self.status.emit(msg)

    def _onWorkerFinished(self, ok):
        self._active = False
        self.finished.emit(ok)
