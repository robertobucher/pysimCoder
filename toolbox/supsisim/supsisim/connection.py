from supsisim.qtvers import *

import numpy as np
from supsisim.const import LW, DB, GRID, PW
from supsisim.port import InPort, OutPort
from supsisim import wiring

def block_rect(block):
    """(x0, y0, x1, y1) of a block in scene coordinates."""
    c = block.scenePos()
    return (c.x()-block.w/2, c.y()-block.h/2, c.x()+block.w/2, c.y()+block.h/2)


class Connection(QGraphicsPathItem):
    """Connects one port to another."""

    def __init__(self, parent, scene):
        super(Connection, self).__init__(None)
        self.scene = scene
        self.scene.addItem(self)

        self.pos1 = None
        self.pos2 = None

        self.port1 = None
        self.port2 = None
        self.params = None

        self.connPoints = []
        self.draw_color =Qt.GlobalColor.black
        self.setup()

        self.selected = False
        self.hovered = False
        self.setAcceptHoverEvents(True)

    def __str__(self):
        txt  = 'Connection\n'
        txt += 'Position 1 : ' + self.pos1.__str__() + '\n'
        txt += 'Position 2 : ' + self.pos2.__str__() + '\n'
        txt += 'Port1 :   '
        try:
            txt += self.port1.parent.name + '\n'
        except:
            txt +='\n'
        txt += 'Port2 :   '
        try:
            txt += self.port2.parent.name + '\n'
        except:
            txt +='\n'
        for el in self.connPoints:
            txt += el.__str__() + '\n'
        return txt
        
    def setup(self):
        pen = QPen(self.draw_color)
        pen.setWidth(LW)
        self.setPen(pen)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)

    def addPoint(self, pos):
        if len(self.connPoints) == 0:
            y = self.pos1.y()
            pt =QPointF(pos.x(),y)
        else:
            pt_prev = self.connPoints[-1]
            dx = np.abs(pos.x()-pt_prev.x())
            dy = np.abs(pos.y()-pt_prev.y())
            if dx > dy:
                pt = QPointF(pos.x(),pt_prev.y())
            else:
                pt = QPointF(pt_prev.x(),pos.y())
        self.connPoints.append(pt)

    def insPoint(self, pos):
        if len(self.connPoints) == 0:
            y = self.pos2.y()
            pt =QPointF(pos.x(),y)
        else:
            pt_prev = self.connPoints[0]
            dx = np.abs(pos.x()-pt_prev.x())
            dy = np.abs(pos.y()-pt_prev.y())
            if dx > dy:
                pt = QPointF(pos.x(),pt_prev.y())
            else:
                pt = QPointF(pt_prev.x(),pos.y())
        self.connPoints.insert(0, pt)

    def clean(self):
        N = len(self.connPoints)
        if N>2:
            connPoints = self.connPoints.copy()
            # Clean identic points
            self.connPoints = []
            [self.connPoints.append(x) for x in connPoints[0:-1] \
             if x not in self.connPoints]
            self.connPoints.append(connPoints[-1])
            self.cleanXY()
            
    def cleanXY(self):
        #  Clean wrong aligned points in x and y
        N = len(self.connPoints)
        if N>2:
            connPoints = self.connPoints.copy()
            for n in range(1,N-1):
                prev_ptx, prev_pty = self.connPoints[n-1].x(), self.connPoints[n-1].y()
                ptx, pty = self.connPoints[n].x(), self.connPoints[n].y()
                next_ptx, next_pty = self.connPoints[n+1].x(), self.connPoints[n+1].y()
                if prev_ptx==ptx==next_ptx:
                    if pty > prev_pty and pty > next_pty or \
                       pty < prev_pty and pty < next_pty:
                          connPoints.remove(self.connPoints[n])
                if prev_pty==pty==next_pty:
                    if ptx > prev_ptx and ptx > next_ptx or \
                       ptx < prev_ptx and pty < next_ptx:
                          connPoints.remove(self.connPoints[n])                          
            self.connPoints = []
            for el in connPoints:
                self.connPoints.append(el)
                                                          
    def sides(self):
        """wiring.port_side of port1 and port2."""
        s1 = wiring.port_side(False, bool(self.port1.parent.flip)) if self.port1 else -1
        s2 = wiring.port_side(True, bool(self.port2.parent.flip)) if self.port2 else 1
        return s1, s2

    def move(self, i, destPos, route=None):
        """Move segment i of `route` (default: the stored route) to destPos."""
        if route is None:
            route = self.route()
        s1, s2 = self.sides()
        self.set_route(wiring.move_segment(route, i, (destPos.x(), destPos.y()), s1, s2))
        return True

    def update_pos_from_ports(self, moveFlag = False):
        if not moveFlag:
            # One block moved: re-route the end(s) attached to it
            route = self.route()
            s1, s2 = self.sides()
            p1 = self.port1.scenePos()
            p2 = self.port2.scenePos()
            if (p1.x(), p1.y()) != route[0]:
                route = wiring.reroute_end(route, 0, (p1.x(), p1.y()), s1,
                                           block_rect(self.port1.parent), far_side=s2)
            if (p2.x(), p2.y()) != route[-1]:
                route = wiring.reroute_end(route, -1, (p2.x(), p2.y()), s2,
                                           block_rect(self.port2.parent), far_side=s1)
            self.set_route(route)
            return
        pos = self.port1.scenePos()
        delta = pos - self.pos1
        self.pos1 = pos
        N = len(self.connPoints)
        for n in range(0,N):
            self.connPoints[n] = self.connPoints[n]+delta
        self.pos2 = self.port2.scenePos()
        if len(self.connPoints)!=0:
            self.connPoints[0].setY(self.pos1.y())
            self.connPoints[-1].setY(self.pos2.y())
        self.update_path()

    def update_ports_from_pos(self):
        item = self.scene.find_itemAt(self.pos1)
        if isinstance(item, OutPort):
            self.port1 = item
        item = self.scene.find_itemAt(self.pos2)
        if isinstance(item, InPort):
            self.port2 = item
        try:
            self.port1.connections.append(self)
        except:
            pass
        try:
            self.port2.connections.append(self)
        except:
            pass        
        self.update_path()

    def update_path(self):
        p = QPainterPath()
        p.moveTo(self.pos1)
        for el in self.connPoints:
            p.lineTo(el)
        p.lineTo(self.pos2)
        self.setPath(p)

    def route(self):
        """Stored route as (x, y) tuples; pos2 is left out while it is unset."""
        pts = [self.pos1] + list(self.connPoints)
        if self.pos2 is not None:
            pts.append(self.pos2)
        return [(p.x(), p.y()) for p in pts]

    def set_route(self, route):
        """Store `route` (list of (x, y)) as pos1, connPoints, pos2 and redraw."""
        self.pos1 = QPointF(*route[0])
        self.connPoints = [QPointF(*p) for p in route[1:-1]]
        self.pos2 = QPointF(*route[-1])
        self.update_path()

    def show_route(self, route):
        """Draw `route` without storing it (previews)."""
        p = QPainterPath()
        p.moveTo(QPointF(*route[0]))
        for q in route[1:]:
            p.lineTo(QPointF(*q))
        self.setPath(p)

    def setRect(self, p1, p2):
        pt1X = min(p1.x(), p2.x())-DB
        pt2X = max(p1.x(), p2.x())+DB
        pt1Y = min(p1.y(), p2.y())-DB
        pt2Y = max(p1.y(), p2.y())+DB
        return QRectF(QPointF(pt1X, pt1Y), QPointF(pt2X, pt2Y))
        
    def find_exact_pos(self, pos):
        # Find exact point "pos" on the connection
        points = [self.pos1]
        for el in self.connPoints:
            points.append(el)
        points.append(self.pos2)
        N = len(points)
        for n in range(0,N-1):
            p1 = points[n]
            p2 = points[n+1]
            rect = self.setRect(p1, p2)
            if rect.contains(pos):
                if p1.x() == p2.x():
                    pos.setX(p1.x())
                if p1.y() == p2.y():
                    pos.setY(p1.y())
                return n, pos

    def get_direction(self, pos):
        try:
            npos, pos = self.find_exact_pos(QPointF(pos))
        except:
            return
        N = len(self.connPoints)
        if npos == 0 or npos == (N):
            return 'h'
        else:
            pt1 = self.connPoints[npos-1]
            pt2 = self.connPoints[npos]
            if pt1.x()==pt2.x():
                return 'v'
            else:
                return 'h'

    def shape(self):
        # Easier to hover: DB px on either side of the line
        stroker = QPainterPathStroker()
        stroker.setWidth(2*DB)
        return stroker.createStroke(self.path())

    def boundingRect(self):
        # Room for the hover band and the arrowhead
        m = max(DB, PW+2)
        return self.path().boundingRect().adjusted(-m, -m, m, m)

    def hoverEnterEvent(self, event):
        self.hovered = True
        self.update()

    def hoverLeaveEvent(self, event):
        self.hovered = False
        self.update()

    def paint(self, painter, option, widget):
        pen = QPen(self.draw_color)
        pen.setWidth(LW)
        if self.hovered:
            pen.setColor(QColor(0, 90, 200))
            pen.setWidth(LW+1)
        if self.isSelected():
            pen.setStyle(Qt.PenStyle.DotLine)
        painter.setPen(pen)
        painter.drawPath(self.path())
        if self.port2 is not None and self.pos2 is not None:
            # Filled arrowhead pointing into the input port
            prev = self.connPoints[-1] if self.connPoints else self.pos1
            d = 1 if self.pos2.x() >= prev.x() else -1
            tip = self.pos2
            L, H = PW+2, (PW+2)/2
            arrow = QPolygonF([tip, QPointF(tip.x()-d*L, tip.y()-H),
                               QPointF(tip.x()-d*L, tip.y()+H)])
            pen.setStyle(Qt.PenStyle.SolidLine)
            pen.setWidth(1)
            painter.setPen(pen)
            painter.setBrush(QBrush(pen.color()))
            painter.drawPolygon(arrow)

    def setPos(self, *args):
        if len(args) == 1:
            pt = self.gridPos(args[0])
            super(Node, self).setPos(pt)
        else:
            pt = QPointF(args[0],args[1])
            pt = self.gridPos(pt)
            super(Node, self).setPos(pt)
            
    def remove(self):
        try:
            self.port1.connections.remove(self)
        except:
            pass
        try:
            self.port2.connections.remove(self)
        except:
            pass
        self.scene.removeItem(self)
    
    def cleanPts(self):        
        while True:
            N = len(self.connPoints)
            if N==2:
                return
            errPos = []
            for n in range(1, N-1):
                if self.connPoints[n-1].x() == self.connPoints[n].x() == self.connPoints[n+1].x() or \
                self.connPoints[n-1].y() == self.connPoints[n].y() == self.connPoints[n+1].y():
                    errPos.append(self.connPoints[n])
            if len(errPos)==0:
                try:
                    x = self.connPoints[-2].x()
                    y = self.pos2.y()
                    self.connPoints[-1] = QPointF(x,y)
                    x = self.connPoints[1].x()
                    y = self.pos1.y()
                    self.connPoints[0] = QPointF(x,y)
                except:
                    pass
                return
            else:
                self.connPoints.remove(errPos[0])
        
    def save(self):
        self.cleanPts()
        try:
            pos1 = (self.pos1.x(), self.pos1.y())
            pos2 = (self.pos2.x(), self.pos2.y())
            points = []
            for el in self.connPoints:
                points.append((el.x(), el.y()))
                
            keys = ['pos1', 'pos2', 'points']
            vals = [pos1, pos2, points]
            
            return dict(zip(keys, vals))
        except:
            pass

    def load(self, item, dx = 0.0, dy = 0.0):
        try:
            pt1 = QPointF(item['pos1'][0], item['pos1'][1])
            pt2 = QPointF(item['pos2'][0], item['pos2'][1])
            dpt = QPointF(dx, dy)
            self.pos1 = pt1+dpt
            self.pos2 = pt2+dpt
            self.connPoints = []
            for el in item['points']:
                pt = QPointF(el[0], el[1])+dpt
                self.connPoints.append(pt)
            self.cleanPts()
            self.update_ports_from_pos()
        except:
            pass
            
    def gridPos(self, pt):
         gr = GRID
         x = gr * ((pt.x() + gr /2) // gr)
         y = gr * ((pt.y() + gr /2) // gr)
         return QPointF(x,y)
         
    def connSelected(self, pos):
        points = [self.pos1]
        for el in self.connPoints:
            points.append(el)
        points.append(self.pos2)
        N = len(points)
        for n in range(0,N-1):
            p1 = points[n]
            p2 = points[n+1]
            rect = self.setRect(p1, p2)
            if rect.contains(pos):
                return True
        return False
    
    def connInSelection(self, rect):
        if self.selected:
            self.selected = False
            return True
        else:
            points = [self.pos1]
            for el in self.connPoints:
                points.append(el)
            points.append(self.pos2)
            for pt in points:
                if not rect.contains(pt):
                    return False
            return True
            
        
    def mousePressEvent(self, event):
        if self.connSelected(event.scenePos()):
            self.setSelected(True)
            self.selected = True
            event.accept()
        else:
            event.ignore()
                    
