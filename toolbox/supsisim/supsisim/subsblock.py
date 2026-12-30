from supsisim.qtvers import *

from supsisim.block import Block
from supsisim import portlabels
from supsisim.connection import Connection
from supsisim.port import Port, InPort, OutPort
from supsisim.ioblock import IOBlock, LinkedOutPort, io_blocks, real_scene
from supsisim import subsys_io
from supsisim.const import GRID, PW, LW, BWmin, BHmin, BHstep, PD, respath

import sys
import traceback


class IOWarning(QGraphicsTextItem):
    """Red '!' on a subsystem whose In/Out port numbers are not valid."""
    def __init__(self, parent):
        super(IOWarning, self).__init__('!', parent)
        f = QFont()
        f.setBold(True)
        f.setPointSizeF(14)
        self.setFont(f)
        self.setDefaultTextColor(Qt.GlobalColor.red)
        self.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.hide()

class subsBlock(Block):
    def __init__(self, *args):
        self.parent = args[0]
        self.scene = args[1]
        self.sceneSubs = self.scene.mainw.getScene()
        self.sceneSubs.owner = self
        self._ioSig = None
        self._ioWarning = None
        self.sceneSubs.changed.connect(self.syncIO)

        if len(args)==12:
            self.parent, self.scene, name, inp, outp, insetble, outsetble, \
            icon, params, helpTxt, dims, flip = args
            super(subsBlock, self).__init__(self.parent, self.scene, name,
                        inp, outp, insetble, outsetble, icon,
                        params, helpTxt, dims, flip)

        elif len(args)==3:
            self.parent = args[0]
            self.scene = args[1]

            blksList = args[2]
            self.blksList = [el for el in blksList if el.params != 'IOBlk' and isinstance(el, Block)]

            self.setupIO()
            inp = len(self.inpP)
            outp = len(self.outpP)

            name = 'Subsystem'
            icon = 'SUBSYSTEM'
            params = 'SubsystemBlk'
            helpTxt = 'Superblock'
            dims = [BWmin, BHmin]
            flip = False
            insetble = False
            outsetble = False

            super(subsBlock, self).__init__(self.parent, self.scene, name,
                        inp, outp, insetble, outsetble, icon,
                        params, helpTxt, dims, flip)

            self.blksNames = []
            for el in self.blksList:
                self.blksNames.append(el.name)

            SubsPosition = self.getPosition()
            self.setPos(SubsPosition)

            for el in self.blksList:
                self.scene.removeItem(el)
                self.sceneSubs.addItem(el)

            self.setIOPorts()

    def __str__(self):
        txt  = 'Name         :' + self.name.__str__() +'\n'
        txt += 'Input ports  :' + self.inp.__str__() + '\n'
        txt += 'Output ports :' + self.outp.__str__() + '\n'
        try:
            txt += 'Blocks in subsystem\n'
            for el in self.blksList:
                txt += el.name + '\n'
        except:
            pass
        return txt

    def getPosition(self):
        N = len(self.blksList)
        p = QPointF(0,0)
        for el in self.blksList:
            p += el.pos()
        return p/N

        return(QPointF(0,0))

    def setupIO(self):
        # Find number of inputs and outputs
        # Insert IO block
        inpP = []
        outpP = []

        # First find not connected ports

        for item in self.blksList:
            outPorts = [p for p in item.childItems() if isinstance(p, OutPort)]
            for p in outPorts:
                if not p.connections:
                    pPos = p.scenePos().y()
                    pDict = {'port' : p, 'pos'  : pPos, 'orphan' : True}
                    outpP.append(pDict)

            inPorts = [p for p in item.childItems() if isinstance(p, InPort)]
            for p in inPorts:
                if not p.connections:
                    pPos = p.scenePos().y()
                    pDict = {'port' : p, 'pos'  : pPos, 'orphan' : True}
                    inpP.append(pDict)

        # Find connections outside of the superblock

        # Search for blocks outside of superblock, connected to block in superblock
        items = [item for item in self.scene.items() \
        if isinstance(item, Block) and item not in self.blksList]

        for item in items:
            outPorts = [p for p in item.childItems() if isinstance(p, OutPort)]
            cin = []
            for p in outPorts:
                cin = [c for c in p.connections if c.port2.parent in self.blksList]
                try:
                    cin = list(set(cin))
                    if len(cin) != 0:
                        pPos = min([c.port2.scenePos().y() for c in cin])
                        pDict = {'port' : p, 'pos'  : pPos, 'orphan' : False}
                        inpP.append(pDict)
                except:
                    pass

        # Search for blocks in superblock, connected to block outside
        for item in self.blksList:
            outPorts = [p for p in item.childItems() if isinstance(p, OutPort)]
            cout = []
            for p in outPorts:
                cout = [c for c in p.connections if c.port2.parent not in self.blksList]
                try:
                    cout = list(set(cout))
                    if len(cout) != 0:
                        pPos = min(c.port2.scenePos().y() for c in cout)
                        pDict = {'port' : p, 'pos'  : pPos, 'orphan' : False}
                        outpP.append(pDict)
                except:
                    pass

        inpP.sort(key=lambda p: p.get('pos'))
        self.inpP = []
        for item in inpP:
            self.inpP.append(item)
        self.outpP = []
        outpP.sort(key=lambda p: p.get('pos'))
        for item in outpP:
            self.outpP.append(item)

    def hideElements(self):
        for block in self.blksList:
            for el in block.childItems():
                try:
                    for conn in el.connections:
                        try:
                            self.scene.removeItem(conn)
                            self.sceneSubs.addItem(conn)
                        except:
                            pass
                except:
                    pass

    def newConn(self, port1, port2, scene):
        c = Connection(None, scene)
        c.port1 = port1
        c.pos1 = port1.scenePos()
        c.port2 = port2
        c.pos2 = port2.scenePos()
        if c.pos1.x() > c.pos2.x():
            p1 = self.gridPos(QPointF(c.pos1.x()+40, c.pos1.y()))
            p2 = self.gridPos(QPointF(c.pos1.x()+40, c.pos1.y()+200))
            p3 = self.gridPos(QPointF(c.pos2.x()-40, c.pos1.y()+200))
            p4 = self.gridPos(QPointF(c.pos2.x()-40, c.pos2.y()))
            c.connPoints.append(p1)
            c.connPoints.append(p2)
            c.connPoints.append(p3)
            c.connPoints.append(p4)
        else:
            p1 = self.gridPos(QPointF((c.pos1.x()+c.pos2.x())/2, c.pos1.y()))
            p2 = self.gridPos(QPointF((c.pos1.x()+c.pos2.x())/2, c.pos2.y()))
            c.connPoints.append(p1)
            c.connPoints.append(p2)
        c.update_ports_from_pos()
        c.update_path()
        return c

    def setIOPorts(self):
        # Find internal connections and put them in sceneSubs
        for block in self.sceneSubs.items():
            for p in block.childItems():
                if isinstance(p, OutPort):
                    for c in p.connections:
                        if c.port1.parent in self.sceneSubs.items() and \
                        c.port2.parent in self.sceneSubs.items():
                            self.scene.removeItem(c)
                            self.sceneSubs.addItem(c)

        # Subsystems ports
        subsIn, subsOut = self.getPorts()

        # Inputs ports
        for item in self.inpP:
            el = item['port']
            n = self.inpP.index(item)
            name = 'in_' + str(n+1)
            b = IOBlock(self.parent, self.sceneSubs, name,
                     0, 1, False, False, 'IO',
                     'IOBlk', 'IO for subsystem', BWmin, False, ioport=n+1)
            pPos = el.scenePos()-QPointF(100.0,0.0)
            b.setPos(pPos)

            if item['orphan']:
                pIO = [p for p in b.childItems() if isinstance(p, OutPort)][0]
                cnew = self.newConn(pIO, el, self.sceneSubs)
                pIO.connections.append(cnew)
                el.connections.append(cnew)
            else:
                pIO = [p for p in b.childItems() if isinstance(p, OutPort)][0]
                pSub = subsIn[n]

                # Set all the connections related to this port
                c2sub = [c for c in el.connections if c.port2.parent in self.sceneSubs.items()]

                # Connection to subsystem
                cnew = self.newConn(el, pSub, self.scene)
                el.connections.append(cnew)
                el.connections = list(set(el.connections))
                pSub.connections.append(cnew)
                pSub.connections = list(set(pSub.connections))

                # Connections in subsystem
                for c in c2sub:
                    inPort2 = c.port2
                    cnew = self.newConn(pIO, inPort2, self.sceneSubs)
                    pIO.connections.append(cnew)
                    pIO.connections = list(set(pIO.connections))
                    inPort2.connections.append(cnew)
                    inPort2.connections = list(set(inPort2.connections))

                    c.remove()

        # Output ports
        for item in self.outpP:
            el = item['port']
            n = self.outpP.index(item)
            name = 'out_' + str(n+1)
            b = IOBlock(self.parent, self.sceneSubs, name,
                     1, 0, False, False, 'IO',
                     'IOBlk', 'IO for subsystem', BWmin, False, ioport=n+1)
            pPos = el.scenePos()+QPointF(100.0,0.0)
            b.setPos(pPos)

            if item['orphan']:
                pIO = [p for p in b.childItems() if isinstance(p, InPort)][0]
                cnew = self.newConn(el, pIO, self.sceneSubs)
                pIO.connections.append(cnew)
                el.connections.append(cnew)
            else:
                pIO = [p for p in b.childItems() if isinstance(p, InPort)][0]
                pSub = subsOut[n]

                # Set all the connections related to this port
                c2out = [c for c in el.connections if c.port2.parent in self.scene.items()]

                # Connection in subsystem
                cnew = self.newConn(el, pIO, self.sceneSubs)
                el.connections.append(cnew)
                el.connections = list(set(el.connections))
                pIO.connections.append(cnew)
                pIO.connections = list(set(pIO.connections))

                # Connection from subsystem
                for c in c2out:
                    outPort2 = c.port2
                    cnew = self.newConn(pSub, outPort2, self.scene)
                    pSub.connections.append(cnew)
                    pSub.connections = list(set(pSub.connections))
                    outPort2.connections.append(cnew)
                    outPort2.connections = list(set(outPort2.connections))

                    c.remove()

    def add_outPort(self, n):
        # Same geometry as Block.add_outPort; the port links to the Out block
        # inside (see ioblock.LinkedOutPort)
        L = self.outp
        dExt, dSpc = self.getPPos(L)
        pos = -self.h/2 + dExt + dSpc*n
        port = LinkedOutPort(self, self.scene)
        port.block = self
        xpos = (self.w)/2
        port.setPos(xpos, pos)
        return port

    def ioBlocks(self):
        """(In blocks, Out blocks) inside, each sorted by port number."""
        key = lambda b: b.ioport
        return (sorted(io_blocks(self.sceneSubs, 'in'), key=key),
                sorted(io_blocks(self.sceneSubs, 'out'), key=key))

    def portLabels(self):
        """Ports are labelled with the names of the In/Out blocks inside,
        matched by port number (a missing or empty name gives the number)."""
        try:
            ins, outs = self.ioBlocks()
        except (AttributeError, RuntimeError):
            ins, outs = [], []
        res = []
        for blks, n in ((ins, self.inp), (outs, self.outp)):
            names = subsys_io.port_names([(b.ioport, b.name) for b in blks], n)
            names = [nm if nm else str(k + 1) for k, nm in enumerate(names)]
            res.append(portlabels.labels(n, names))
        return tuple(res)

    # --- ports follow the In/Out blocks inside --------------------------------

    def ioSignature(self):
        ins, outs = self.ioBlocks()
        return (tuple((b.ioport, b.name) for b in ins),
                tuple((b.ioport, b.name) for b in outs))

    def ioWarning(self):
        if self._ioWarning is None:
            self._ioWarning = IOWarning(self)
        return self._ioWarning

    def syncIO(self, *args):
        """Called when the inside changes: ports, labels and the warning
        marker follow the In/Out blocks."""
        if real_scene(self) is None:
            return      # removed from its diagram (e.g. replaced by undo)
        try:
            sig = self.ioSignature()
            if sig == self._ioSig:
                return
            self._ioSig = sig
            ins, outs = self.ioBlocks()
            inP, outP = self.getPorts()
            changed = False
            if len(inP) != len(ins) or len(outP) != len(outs):
                inP = self.fitPorts(inP, [b.ioport for b in ins], len(ins), self.add_inPort, 'inp')
                outP = self.fitPorts(outP, [b.ioport for b in outs], len(outs), self.add_outPort, 'outp')
                self.relayout(inP, outP)
                changed = True
            bad = subsys_io.check_numbers([b.ioport for b in ins]) + \
                subsys_io.check_numbers([b.ioport for b in outs])
            marker = self.ioWarning()
            marker.setPos(self.w/2 - 4, -self.h/2 - 22)
            marker.setToolTip('\n'.join(bad))
            marker.setVisible(bool(bad))
            self.update()
            if changed:
                try:
                    real_scene(self).mainw.editor.redrawNodes()
                except AttributeError:
                    pass
        except Exception:
            traceback.print_exc(file=sys.stderr)
            raise

    def fitPorts(self, ports, numbers, n, add, attr):
        """Remove or add ports (top to bottom = port 1, 2, ...) so there are n.
        Ports without an In/Out block go first; their outside wires are
        deleted. New ports are added at the bottom."""
        ports = list(ports)
        while len(ports) > n:
            unused = [k for k in range(len(ports), 0, -1) if k not in numbers]
            k = unused[0] if unused else len(ports)
            p = ports.pop(k - 1)
            for c in p.connections.copy():
                for q in (c.port1, c.port2):
                    if q is not None and c in q.connections:
                        q.connections.remove(c)
                sc = real_scene(c)
                if sc is not None:
                    sc.removeItem(c)
            p.setParentItem(None)
            sc = real_scene(p)
            if sc is not None:
                sc.removeItem(p)
        setattr(self, attr, n)
        while len(ports) < n:
            ports.append(add(len(ports)))
        return ports

    def relayout(self, inP, outP):
        """Grow if needed and place the ports like a freshly created block."""
        N = max(len(inP), len(outP))
        self.prepareGeometryChange()
        self.dims[1] = max(self.dims[1], BHmin + PD*max(N-1, 0))
        self.minH = BHstep * (N+1)
        self.w, self.h = self.dims
        p = QPainterPath()
        p.addRect(-self.w/2, -self.h/2, self.w, self.h)
        self.setPath(p)
        for ports, x in ((inP, -self.w/2), (outP, self.w/2)):
            dExt, dSpc = self.getPPos(len(ports))
            for n, port in enumerate(ports):
                port.setPos(x, -self.h/2 + dExt + dSpc*n)
        self.updateHandles()
        self.updateLabel(QPointF(-self.w/2, -self.h/2), QPointF(self.w/2, self.h/2))
        self.old_center = self.boundingRect().center()
        for port in inP + outP:
            for c in port.connections:
                c.update_pos_from_ports()

    def openSubsystem(self):
        self.sceneSubs.mainw.openSubs(self.name, self.sceneSubs)

    def save(self):
        subs = {}
        pos = (self.pos().x(), self.pos().y())
        vals = [self.name, self.inp, self.outp, self.insetble, self.outsetble,
                self.icon, self.params, self.helpTxt, self.dims, self.flip, pos]
        keys = ['name', 'inp', 'outp', 'inset', 'outset', 'icon', 'params',
        'help', 'dims', 'flip', 'pos']
        subs['block'] = dict(zip(keys, vals))
        subitems = {}
        self.sceneSubs.saveItems(subitems)
        subs['subitems'] = subitems
        return subs

    def load(self, subs):
        self.sceneSubs.DictToDgm(subs['subitems'])

    def getInternalBlocks(self):
        items = []
        for item in self.sceneSubs.items():
            if isinstance(item, subsBlock):
                blk = item.getInternalBlocks()
                for el in blk:
                    el.setSysPath(item.syspath)
                    items.append(el)
            elif isinstance(item, Block):
                item.subsParent = self
                items.append(item)
            else:
                pass

        return items

    def gridPos(self, pt):
         gr = GRID
         x = gr * ((pt.x() + gr /2) // gr)
         y = gr * ((pt.y() + gr /2) // gr)
         return QPointF(x,y)


