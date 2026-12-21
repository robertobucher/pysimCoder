"""
Offscreen driver for the block editor: sends real mouse and key events to the
view and reads back connection geometry.

Needs PYSUPSICTRL set and QT_QPA_PLATFORM=offscreen.
"""

import glob
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.environ.setdefault('PYSUPSICTRL', ROOT)
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
for sub in ('toolbox/supsisim', 'toolbox/supsictrl', 'resources/blocks/rcpBlk'):
    p = os.path.join(ROOT, sub)
    if p not in sys.path:
        sys.path.insert(0, p)

from supsisim.qtvers import *  # noqa: E402,F401,F403
from PyQt6.QtGui import QMouseEvent  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402
from supsisim.pyEdit import NewEditorMainWindow  # noqa: E402
from supsisim.port import InPort, OutPort  # noqa: E402
from supsisim.connection import Connection  # noqa: E402
from supsisim.block import Block  # noqa: E402
from supsisim.node import Node  # noqa: E402

app = QApplication.instance() or QApplication(sys.argv[:1])

NOMOD = Qt.KeyboardModifier.NoModifier
CTRL = Qt.KeyboardModifier.ControlModifier


def blk(name, inp, outp, pos, flip=False):
    return {"name": name, "inp": inp, "outp": outp, "inset": False, "outset": False,
            "icon": "MULT", "params": "matmultBlk|Gains: 1:double", "help": "",
            "dims": [80, 60], "flip": flip, "pos": list(pos)}


def standard_blocks(flipB=False):
    return [blk("A", 0, 1, (-300, 0)), blk("B", 1, 1, (0, 150), flipB),
            blk("C", 2, 1, (300, -20)), blk("D", 1, 0, (300, 200))]


def make(blocks, out=None):
    w = NewEditorMainWindow("untitled", out or ROOT, None)
    w.resize(1200, 800)
    w.show()
    w.scene.DictToDgm({"blocks": blocks, "connections": [], "subsystems": []})
    app.processEvents()
    return w


def load_window(path):
    w = NewEditorMainWindow(os.path.splitext(os.path.basename(path))[0],
                            os.path.dirname(path), None)
    app.processEvents()
    return w


def tup(p):
    return (p.x(), p.y())


def conn_route(c):
    return [tup(c.pos1)] + [tup(p) for p in c.connPoints] + [tup(c.pos2)]


def path_points(c):
    p = c.path()
    pts = [(p.elementAt(i).x, p.elementAt(i).y) for i in range(p.elementCount())]
    out = []
    for q in pts:
        if not out or out[-1] != q:
            out.append(q)
    return out


def scene_routes(scene):
    return sorted(conn_route(c) for c in scene.items() if isinstance(c, Connection))


def old_diagrams():
    files = glob.glob(os.path.join(ROOT, 'Tests', 'diagrams', '*.dgm'))
    files += glob.glob(os.path.join(ROOT, 'Tests', 'ControlDesign', '**', '*.dgm'), recursive=True)
    return sorted(files)


class Driver:
    def __init__(self, w):
        self.w, self.v = w, w.view
        self.v.centerOn(QPointF(0, 0))
        app.processEvents()
        self.btn = Qt.MouseButton.NoButton
        self.mods = NOMOD

    # --- raw events -------------------------------------------------------
    def vp(self, x, y):
        return self.v.mapFromScene(QPointF(x, y))

    def _send(self, typ, x, y, button, buttons):
        p = QPointF(self.vp(x, y))
        g = QPointF(self.v.viewport().mapToGlobal(self.vp(x, y)))
        ev = QMouseEvent(typ, p, g, button, buttons, self.mods)
        QApplication.sendEvent(self.v.viewport(), ev)
        app.processEvents()

    def move(self, x, y):
        self._send(QEvent.Type.MouseMove, x, y, Qt.MouseButton.NoButton, self.btn)

    def press(self, x, y, b=Qt.MouseButton.LeftButton, ctrl=False):
        self.mods = CTRL if ctrl else NOMOD
        self.btn = b
        self._send(QEvent.Type.MouseButtonPress, x, y, b, b)

    def release(self, x, y, b=Qt.MouseButton.LeftButton):
        self.btn = Qt.MouseButton.NoButton
        self._send(QEvent.Type.MouseButtonRelease, x, y, b, Qt.MouseButton.NoButton)
        self.mods = NOMOD

    def click(self, x, y, ctrl=False):
        self.move(x, y)
        self.press(x, y, ctrl=ctrl)
        self.release(x, y)

    def glide(self, x0, y0, x1, y1, steps=8):
        for i in range(1, steps + 1):
            self.move(x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps)

    def drag(self, x0, y0, x1, y1):
        self.move(x0, y0)
        self.press(x0, y0)
        self.glide(x0, y0, x1, y1)
        self.release(x1, y1)

    def key(self, k, ctrl=False):
        # QTest goes through the shortcut map, so window actions (Ctrl+Z...) fire
        self.w.activateWindow()
        self.v.setFocus()
        QTest.keyClick(self.v, k, CTRL if ctrl else NOMOD)
        app.processEvents()

    # --- inspection ---------------------------------------------------------
    def connections(self):
        return [c for c in self.w.scene.items()
                if isinstance(c, Connection) and c is not self.w.editor.conn]

    def routes(self):
        return sorted(conn_route(c) for c in self.connections())

    def paths(self):
        return [path_points(c) for c in self.connections()]

    def conn_in_progress(self):
        return self.w.editor.conn

    def route_in_progress(self):
        return self.w.editor.conn.route()

    def shown_path_in_progress(self):
        return path_points(self.w.editor.conn)

    def node_positions(self):
        return [tup(n.scenePos()) for n in self.w.scene.items() if isinstance(n, Node)]

    def block(self, name):
        for b in self.w.scene.items():
            if isinstance(b, Block) and b.name == name:
                return b
        raise KeyError(name)

    def block_rect(self, name):
        return self.w.editor.block_rect(self.block(name))

    def selected_blocks(self):
        return [b for b in self.w.scene.selectedItems() if isinstance(b, Block)]

    def grab_image(self):
        return self.v.viewport().grab().toImage()

    def is_dark(self, img, x, y):
        p = self.vp(x, y)
        r = img.devicePixelRatio()
        return img.pixelColor(int(p.x() * r), int(p.y() * r)).lightness() < 100


def segment_hits_rect(a, b, rect):
    """True if segment a-b passes through the interior of rect."""
    x0, y0, x1, y1 = rect
    if a[0] == b[0]:
        lo, hi = sorted((a[1], b[1]))
        return x0 < a[0] < x1 and lo < y1 and hi > y0
    lo, hi = sorted((a[0], b[0]))
    return y0 < a[1] < y1 and lo < x1 and hi > x0
