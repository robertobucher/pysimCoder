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

    def __init__(self, path, names):
        from supsisim.qtvers import QtCore, QtWidgets
        import pyqtgraph as pg
        self._pg = pg
        self.path = path
        self.names = list(names)
        self.tail = DataFileTail(path)
        self.buf = SeriesBuffer()
        self.curves = []
        self.got = False

        self.win = QtWidgets.QWidget()
        self.win.setWindowTitle(os.path.basename(path))
        lay = QtWidgets.QVBoxLayout(self.win)
        self.plot = pg.PlotWidget()
        self.plot.showGrid(x=True, y=True)
        self.plot.addLegend()
        self.plot.setClipToView(True)
        self.plot.setDownsampling(auto=True, mode='peak')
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

    def poll(self):
        try:
            rows = self.tail.readRows()
            if not rows:
                return
            if not self.names and self.tail.header():
                self.names = list(self.tail.header())
            self.buf.append(rows)
            if not len(self.buf):
                return
            n = self.buf.width
            if not self.curves:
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
