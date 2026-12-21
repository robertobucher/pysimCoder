"""Unified plotter:
python -m supsisim.plotter [--follow <runsBase> <diagram> <codeName>] <dataFile> [name ...]

Tails a run data file (see supsisim.runtime.datafile) and plots every channel.
With ``--follow`` the plotter switches to ``<codeName>.txt`` of the newest
``<diagram>_<timestamp>`` run under ``<runsBase>`` whenever a newer run
appears, so a window opened before (or between) runs shows the next run.
"""

import os
import shutil
import sys
import time

import numpy as np

from supsisim.runtime.datafile import DataFileTail
from supsisim.runtime.rundir import newestRunDir

COLORS = ["#1f77b4", "#d62728", "#2ca02c", "#ff7f0e", "#9467bd",
          "#8c564b", "#e377c2", "#17becf"]
POLL_MS = 100
FOLLOW_S = 0.5
NO_RUN = "No run yet \u2014 press Run"
USAGE = ("usage: python -m supsisim.plotter "
         "[--follow <runsBase> <diagram> <codeName>] <dataFile> [name ...]")


def parseArgs(argv):
    """Return (dataFile, names, follow) or None; follow is
    (runsBase, diagram, codeName) or None."""
    argv = list(argv)
    follow = None
    if argv[:1] == ["--follow"]:
        if len(argv) < 5:
            return None
        follow = tuple(argv[1:4])
        argv = argv[4:]
    if not argv:
        return None
    return argv[0], argv[1:], follow


class RunFollower:
    """Decides which data file a plotter shows (Qt-free).

    Without ``follow`` the path never changes. With it, ``check()`` returns
    the data file of the diagram's newest run when that differs from the
    current path (at most once per ``interval`` seconds), else None.
    """

    def __init__(self, path, follow=None, interval=FOLLOW_S, clock=time.monotonic):
        self.path = path
        self.follow = follow
        self.interval = interval
        self.clock = clock
        self._next = None
        self._hasRun = follow is None or self._newest() is not None

    def _newest(self):
        base, diagram, _ = self.follow
        return newestRunDir(diagram, base)

    def check(self):
        if self.follow is None:
            return None
        now = self.clock()
        if self._next is not None and now < self._next:
            return None
        self._next = now + self.interval
        d = self._newest()
        if d is None:
            return None
        self._hasRun = True
        p = os.path.join(d, self.follow[2] + ".txt")
        if os.path.normpath(p) == os.path.normpath(self.path):
            return None
        self.path = p
        return p

    def idleStatus(self):
        """Status text while the current file has no samples."""
        return "No data yet: " + self.path if self._hasRun else NO_RUN

    def title(self):
        name = os.path.basename(self.path)
        if self.follow is None or not self._hasRun:
            return name
        return "%s \u2014 %s" % (name, os.path.basename(os.path.dirname(self.path)))


class SeriesBuffer:
    """Growing time/channel storage with amortised O(1) appends (Qt-free).

    The width (number of channels) is fixed by the first row seen; rows of
    any other width are dropped.
    """

    def __init__(self):
        self._data = np.empty((1024, 0))
        self._n = 0
        self.width = None

    def __len__(self):
        return self._n

    def append(self, rows):
        for r in rows:
            if self.width is None:
                if len(r) < 1:
                    continue
                self.width = len(r) - 1
                self._data = np.empty((self._data.shape[0], len(r)))
            if len(r) != self.width + 1:
                continue
            if self._n == self._data.shape[0]:
                grown = np.empty((2 * self._n, self.width + 1))
                grown[:self._n] = self._data
                self._data = grown
            self._data[self._n] = r
            self._n += 1

    @property
    def t(self):
        return self._data[:self._n, 0]

    def y(self, i):
        return self._data[:self._n, i + 1]


class PlotterWindow:
    """Built lazily so importing this module needs no Qt."""

    def __init__(self, path, names, follow=None):
        from supsisim.qtvers import QtCore, QtWidgets
        import pyqtgraph as pg
        self._pg = pg
        self.follower = RunFollower(path, follow)
        self.path = path
        self.names = list(names)
        self.tail = DataFileTail(path)
        self.buf = SeriesBuffer()
        self.curves = []

        self.win = QtWidgets.QWidget()
        self.win.setWindowTitle(self.follower.title())
        lay = QtWidgets.QVBoxLayout(self.win)
        self.plot = pg.PlotWidget()
        self.plot.showGrid(x=True, y=True)
        self.plot.addLegend(labelTextSize='12pt')
        self.plot.setClipToView(True)
        self.plot.setDownsampling(auto=True, mode='peak')
        self.plot.setLabel("bottom", "time [s]")
        lay.addWidget(self.plot)
        bar = QtWidgets.QHBoxLayout()
        self.status = QtWidgets.QLabel(self.follower.idleStatus())
        bar.addWidget(self.status, 1)
        zoom = QtWidgets.QPushButton("Zoom box")
        zoom.setCheckable(True)
        zoom.setToolTip("On: drag a rectangle to zoom into it. Off: drag to pan.")
        zoom.toggled.connect(self.setZoomBox)
        bar.addWidget(zoom)
        fit = QtWidgets.QPushButton("Fit all")
        fit.setToolTip("Show all data and follow new samples again")
        fit.clicked.connect(lambda: self.plot.enableAutoRange())
        bar.addWidget(fit)
        btn = QtWidgets.QPushButton("Save as...")
        btn.clicked.connect(self.saveAs)
        bar.addWidget(btn)
        lay.addLayout(bar)
        self._QtWidgets = QtWidgets
        if self.names:
            self._makeCurves(len(self.names))
        self.timer = QtCore.QTimer(self.win)
        self.timer.timeout.connect(self.poll)
        self.timer.start(POLL_MS)
        self.win.resize(800, 500)

    def setZoomBox(self, on):
        vb = self.plot.getViewBox()
        vb.setMouseMode(vb.RectMode if on else vb.PanMode)

    def _makeCurves(self, n):
        for i in range(len(self.curves), n):
            name = self.names[i] if i < len(self.names) else "u%d" % i
            pen = self._pg.mkPen(COLORS[i % len(COLORS)], width=2)
            self.curves.append(self.plot.plot([], [], pen=pen, name=name))

    def switchTo(self, path):
        """Show another run's data file: drop samples, curves and names."""
        self.path = path
        self.tail = DataFileTail(path)
        self.buf = SeriesBuffer()
        for c in self.curves:
            self.plot.removeItem(c)
        self.curves = []
        self.names = []     # taken from the new file's header
        self.win.setWindowTitle(self.follower.title())
        self.status.setText(self.follower.idleStatus())

    def poll(self):
        try:
            newPath = self.follower.check()
            if newPath is not None:
                self.switchTo(newPath)
            rows = self.tail.readRows()
            if not rows:
                return
            if not self.names and self.tail.header():
                self.names = list(self.tail.header())
            self.buf.append(rows)
            if not len(self.buf):
                return
            n = self.buf.width
            if len(self.curves) < n:
                self._makeCurves(n)
            t = self.buf.t
            for i in range(min(n, len(self.curves))):
                self.curves[i].setData(t, self.buf.y(i))
            self.status.setText("%d samples, t = %g s" % (len(t), t[-1]))
        except Exception as e:  # never let an exception escape the QTimer slot
            self.status.setText("Plot error: %s" % e)

    def saveAs(self):
        QtWidgets = self._QtWidgets
        dest = QtWidgets.QFileDialog.getSaveFileName(
            self.win, "Save data file", os.path.basename(self.path))
        if isinstance(dest, tuple):
            dest = dest[0]
        if dest:
            try:
                shutil.copyfile(self.path, dest)
            except OSError as e:
                self.status.setText("Save failed: %s" % e)


def main(argv=None):
    args = parseArgs(sys.argv[1:] if argv is None else argv)
    if args is None:
        print(USAGE, file=sys.stderr)
        return 2
    path, names, follow = args
    from supsisim.qtvers import QApplication
    app = QApplication(sys.argv[:1])
    w = PlotterWindow(path, names, follow)
    w.win.show()
    run = getattr(app, "exec", None) or app.exec_
    return run()


if __name__ == "__main__":
    sys.exit(main())
