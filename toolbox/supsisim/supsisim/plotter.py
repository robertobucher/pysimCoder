"""Unified plotter: python -m supsisim.plotter <dataFile> [name ...]

Tails a run data file (see supsisim.runtime.datafile) and plots every channel.
"""

import os
import shutil
import sys

import numpy as np

from supsisim.runtime.datafile import DataFileTail

COLORS = ["#1f77b4", "#d62728", "#2ca02c", "#ff7f0e", "#9467bd",
          "#8c564b", "#e377c2", "#17becf"]
POLL_MS = 100


class PlotterWindow:
    """Built lazily so importing this module needs no Qt."""

    def __init__(self, path, names):
        from supsisim.qtvers import QtCore, QtWidgets
        import pyqtgraph as pg
        self._pg = pg
        self.path = path
        self.names = list(names)
        self.tail = DataFileTail(path)
        self.t = np.empty(0)
        self.y = []
        self.curves = []
        self.got = False

        self.win = QtWidgets.QWidget()
        self.win.setWindowTitle(os.path.basename(path))
        lay = QtWidgets.QVBoxLayout(self.win)
        self.plot = pg.PlotWidget()
        self.plot.showGrid(x=True, y=True)
        self.plot.addLegend()
        self.plot.setLabel("bottom", "time [s]")
        lay.addWidget(self.plot)
        bar = QtWidgets.QHBoxLayout()
        self.status = QtWidgets.QLabel("No data yet: " + path)
        bar.addWidget(self.status, 1)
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

    def _makeCurves(self, n):
        for i in range(n):
            name = self.names[i] if i < len(self.names) else "u%d" % i
            pen = self._pg.mkPen(COLORS[i % len(COLORS)], width=2)
            self.curves.append(self.plot.plot([], [], pen=pen, name=name))
            self.y.append(np.empty(0))

    def poll(self):
        rows = self.tail.readRows()
        if not rows:
            return
        if not self.names and self.tail.header():
            self.names = list(self.tail.header())
        arr = np.array(rows, dtype=float)
        n = arr.shape[1] - 1
        if not self.curves:
            self._makeCurves(n)
        self.t = np.concatenate([self.t, arr[:, 0]])
        for i in range(min(n, len(self.curves))):
            self.y[i] = np.concatenate([self.y[i], arr[:, i + 1]])
            self.curves[i].setData(self.t, self.y[i])
        if not self.got:
            self.got = True
        self.status.setText("%d samples, t = %g s" % (len(self.t), self.t[-1]))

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
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print("usage: python -m supsisim.plotter <dataFile> [name ...]", file=sys.stderr)
        return 2
    from supsisim.qtvers import QApplication
    app = QApplication(sys.argv[:1])
    w = PlotterWindow(argv[0], argv[1:])
    w.win.show()
    run = getattr(app, "exec", None) or app.exec_
    return run()


if __name__ == "__main__":
    sys.exit(main())
