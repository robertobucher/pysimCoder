from supsisim.qtvers import *

from supsisim.port import Port, InPort, OutPort
from supsisim.connection import Connection, block_rect
from supsisim.subsblock import subsBlock
from supsisim.ioblock import IOBlock, io_blocks, renumber_new
from supsisim import dgmformat
from supsisim.subsys_file import export_dict, insert_dict
import os
from supsisim.block import Block
from supsisim.dialg import BlockName_Dialog
import supsisim.RCPDlg as pDlg
from supsisim.const import GRID, DB, DP
from supsisim.node import Node
from supsisim import wiring
import json
from shv import SHVDecimal
from decimal import Decimal, ROUND_DOWN


# States
IDLE = 0
LEFTMOUSEPRESSED    = 1
ITEMSELECTED        = 2
DRAWFROMOUTPORT     = 3
DRAWFROMINPORT      = 4
DRAWFROMCONNECTION  = 5
MOVECONN            = 6

MOUSEMOVE = 0
LEFTMOUSEPRESSED    = 1
RIGHTMOUSEPRESSED   = 2
MOUSERELEASED       = 3
MOUSEDOUBLECLICK    = 4
KEY_DEL             = 5
KEY_ESC             = 6
    
class Editor(QObject):
    """ Editor to handles events"""
    def __init__(self, parent):
        super(Editor, self).__init__(parent)
        self.mainw = parent
        self.conn = None
        self.scene = None
        self.movBlk = False
        self.event = None
        self.state = IDLE
        self.active = True
        self.consume = False
        self.branchDir = None
        self.branchLen = 0

        self.menuIOBlk = QMenu()
        parBlkAction = self.menuIOBlk.addAction('Block I/Os')
        paramsBlkAction = self.menuIOBlk.addAction('Block Parameters')
        flpBlkAction = self.menuIOBlk.addAction('Flip Block')
        nameBlkAction = self.menuIOBlk.addAction('Change Name')
        cloneBlkAction = self.menuIOBlk.addAction('Clone Block')
        copyBlkAction = self.menuIOBlk.addAction('Copy Block')
        deleteBlkAction = self.menuIOBlk.addAction('Delete Block')
        shvBlkAction = self.menuIOBlk.addAction('Tune parameters')
        
        # Subsystem In/Out blocks: the port number replaces I/Os and parameters
        self.menuIOPort = QMenu()
        portIOAction = self.menuIOPort.addAction('Port number...')
        flpIOAction = self.menuIOPort.addAction('Flip Block')
        nameIOAction = self.menuIOPort.addAction('Change Name')
        copyIOAction = self.menuIOPort.addAction('Copy Block')
        deleteIOAction = self.menuIOPort.addAction('Delete Block')
        portIOAction.triggered.connect(self.ioPortNumber)
        flpIOAction.triggered.connect(self.flipBlock)
        nameIOAction.triggered.connect(self.nameBlock)
        copyIOAction.triggered.connect(self.copyBlock)
        deleteIOAction.triggered.connect(self.deleteBlock)

        self.menuSubsBlk = QMenu()
        opensubsBlkAction = self.menuSubsBlk.addAction('Open subsystem')
        flpsubBlkAction = self.menuSubsBlk.addAction('Flip Block')
        namesubBlkAction = self.menuSubsBlk.addAction('Change Name')
        copysubBlkAction = self.menuSubsBlk.addAction('Copy Block')
        deletesubBlkAction = self.menuSubsBlk.addAction('Delete Block')
        exportsubBlkAction = self.menuSubsBlk.addAction('Export subsystem...')
        exportsubBlkAction.triggered.connect(self.exportSubsystem)
        # shvBlkAction = self.menuSubsBlk.addAction('Tune parameters')
          
        parBlkAction.triggered.connect(self.parBlock)
        flpBlkAction.triggered.connect(self.flipBlock)
        nameBlkAction.triggered.connect(self.nameBlock)
        paramsBlkAction.triggered.connect(self.paramsBlock)
        cloneBlkAction.triggered.connect(self.cloneBlock)
        copyBlkAction.triggered.connect(self.copyBlock)
        deleteBlkAction.triggered.connect(self.deleteBlock)
        opensubsBlkAction.triggered.connect(self.openSubsystem)
        flpsubBlkAction.triggered.connect(self.flipBlock)
        copysubBlkAction.triggered.connect(self.copyBlock)
        namesubBlkAction.triggered.connect(self.nameBlock)
        deletesubBlkAction.triggered.connect(self.deleteBlock)
        shvBlkAction.triggered.connect(self.shvAction)
        
        self.subMenuConn = QMenu()
        connAddAction = self.subMenuConn.addAction('Add connection')
        connDelAction = self.subMenuConn.addAction('Delete connection')
        connAddAction.triggered.connect(self.addConn)
        connDelAction.triggered.connect(self.deleteConn)

        self.subMenuEditor = QMenu()
        pasteAction = self.subMenuEditor.addAction('Paste')
        pasteAction.triggered.connect(self.pasteBlock)
        insertAction = self.subMenuEditor.addAction('Insert from file...')
        insertAction.triggered.connect(self.insertFromFile)

        self.subMenuSubsystem = QMenu()
        subcopyAction = self.subMenuSubsystem.addAction('Copy')
        subsystemAction = self.subMenuSubsystem.addAction('Create subsystem')
        subcopyAction.triggered.connect(self.copyBlock)
        subsystemAction.triggered.connect(self.createSubsystem)

        # Matrix has two index [state, event]
        # States:
        # IDLE                0
        # LEFTMOUSEPRESSED    1
        # ITEMSELECTED        2
        # DRAWFROMOUTPORT     3
        # DRAWFROMINPORT      4
        # DRAWFROMCONNECTION  5
        # MOVECONN            6
        
        # Events
        # MOUSEMOVE           0
        # LEFTMOUSEPRESSED    1
        # RIGHTMOUSEPRESSED   2
        # MOUSERELEASED       3
        # MOUSEDOUBLECLICK    4
        # KEY_DEL             5
        # KEY_ESC             6

        self.Fun = [[self.P00, self.P01, self.P02, self.PDM, self.P03, self.P04, self.P05],
                    [self.P06, self.PDM, self.PDM, self.P07, self.PDM, self.PDM, self.PDM],
                    [self.P11, self.P01, self.P02, self.PDM, self.P03, self.P04, self.P05],
                    [self.P10, self.P08, self.P09, self.P17, self.PDM, self.PDM, self.P09],
                    [self.P15, self.P14, self.P09, self.P14, self.PDM, self.PDM, self.P09],
                    [self.P10, self.P16, self.P09, self.P17, self.PDM, self.PDM, self.P09],
                    [self.P12, self.PDM, self.PDM, self.P13, self.PDM, self.PDM, self.PDM]]
              
    def install(self, scene):
        scene.installEventFilter(self)
        self.scene = scene
        
    # Menu actions for blocks and subblocks
    
    def parBlock(self):
        self.scene.DgmToUndo()
        ok = self.scene.mainw.parBlock()
        if not ok:
            self.scene.clearLastUndo()
    
    def flipBlock(self):
        self.scene.DgmToUndo()
        item = self.scene.item
        item.flip = not item.flip
        item.setFlip()
        
    def nameBlock(self):
        self.scene.DgmToUndo()
        item = self.scene.item
        dialog = BlockName_Dialog(self.scene.mainw)
        dialog.name.setText(item.name)
        res = dialog.exec()
        if res == 1:
            item.name = str(dialog.name.text())
            item.label.setPlainText(item.name)
            w = item.label.boundingRect().width()
            item.label.setPos(-w/2, item.h/2+5)
        else:
            self.scene.clearLastUndo()
        
    def paramsBlock(self):
        item = self.scene.item
        params = item.params.split('|')
        blk = params[0]

        blk = blk.replace('Blk','Dlg')

        streV = 'import dialogs.' + blk +  ' as dlg'
        try:
            exec(streV)
            name =  item.name.replace(' ','_') + '_' + str(item.ident)
            cmd = 'dlg.' + blk + '(' + str(item.inp) + ',' + str(item.outp) + \
                  ',  "' + item.params + '"' +  ',"' +  name + '")'
            pars = exec(cmd)

        except:
            self.scene.DgmToUndo()
            pars = pDlg.parsDialog(item.params, item.helpTxt)

            if pars != item.params:
                item.params = pars
            else:
                self.scene.clearLastUndo()
            
    def cloneBlock(self):
        self.scene.DgmToUndo()
        item = self.scene.item
        item.clone(QPointF(DP, DP))

    def ioPortNumber(self):
        item = self.scene.item
        n, ok = QInputDialog.getInt(self.mainw, 'Port number',
                                    'Port number of %s:' % item.name,
                                    item.ioport, 1)
        if ok and n != item.ioport:
            self.scene.DgmToUndo()
            item.ioport = n
            self.scene.update()

    def copyBlock(self):
        self.mainw.copyAct()

    def copysubBlock(self):
        self.mainw.copyAct()

    def pasteBlock(self):
        self.scene.DgmToUndo()
        before = io_blocks(self.scene)
        try:
            msg = QApplication.clipboard().text()
            data = json.loads(msg)
            n = 0
            px = 0
            py = 0
            for item in data['blocks']:
                n += 1
                px += item['pos'][0]
                py += item['pos'][1]
            for item in data['subsystems']:
                n += 1
                px += item['block']['pos'][0]
                py += item['block']['pos'][1]
            px = px/n
            py = py/n
            DPx = self.scene.evpos.x()-px
            DPy = self.scene.evpos.y()-py
            gr = GRID
            DPx = gr * ((DPx + gr /2) // gr)
            DPy = gr * ((DPy + gr /2) // gr)            
            self.scene.DictToDgm(data, DPx, DPy)
            self.deselect_all()
        except:
            pass
        renumber_new(self.scene, before)
       
    def deleteBlock(self):
        self.scene.DgmToUndo()
        item = self.scene.item
        item.remove()
        self.removeNodes()
        self.redrawNodes()
        self.mainw.closeOrphanWindows()

    def shvAction(self):
        if not self.scene.SHV.tuned:
            dlg = QMessageBox()
            dlg.setWindowTitle("Warning!")
            dlg.setText("Enable tuning option")
            dlg.setStandardButtons(QMessageBox.StandardButton.Ok)
            dlg.setIcon(QMessageBox.Icon.Warning)
            dlg.exec()
            return

        connection = self.scene.getBrokerConnection()

        if not connection.is_connected():
            dlg = QMessageBox()
            dlg.setWindowTitle("Warning!")
            dlg.setText("No connection to broker")
            dlg.setStandardButtons(QMessageBox.StandardButton.Ok)
            dlg.setIcon(QMessageBox.Icon.Warning)
            dlg.exec()
            return

        # get corret name.ident values for the SHV paths to blocks
        self.scene.findAllItems(self.scene)

        item = self.scene.item
        params = item.params.split('|')
        blk = params[0]
        name =  item.name.replace(' ','_') + '_' + str(item.ident)
        items = item.params.split('|')
        parr = ""
        try:
            for i in range(1,len(items)):
                par = items[i].split(':')
                if par[2].replace(" ", "") == "double":
                    res = connection.get_parameter_value(par[0], name)
                    par[1] = str(float(res))
                    items[i] = ':'.join(par)
            name =  item.name.replace(' ','_') + '_' + str(item.ident)
            parr = '|'.join(items)
            if parr != item.params:
                params = parr
        except:
            print("Error connecting to the broker!")


        # params = it.em.params.split('|')
        blk = params[0]

        blk = blk.replace('Blk','Dlg')

        streV = 'import dialogs.' + blk +  ' as dlg'
        try:
            exec(streV)
            name =  item.name.replace(' ','_') + '_' + str(item.ident)
            cmd = 'dlg.' + blk + '(' + str(item.inp) + ',' + str(item.outp) + \
                ',  "' + params + '"' +  ',"' +  name + '")'
            pars = exec(cmd)

        except:
            items = parr.split('|')
            show = items[0]
            for i in range(1,len(items)):
                par = items[i].split(':')
                if par[2].replace(" ", "") == "double":
                    show += '|' + items[i]

            pars = pDlg.parsDialog(show, item.helpTxt)

            if pars != params and pars != "":
                params = pars
                items = params.split('|')

                for i in range(1,len(items)):
                    par = items[i].split(':')
                    parameter = par[1]
                    if par[2].replace(" ", "") == "double":
                        # parameter = SHVFloat(par[1])
                        try:
                            parameter = SHVDecimal(par[1]).quantize(Decimal('1.000000000'), rounding=ROUND_DOWN)
                        except:
                            print("Wrong data type")
                    else:
                        continue
                    connection.set_parameter_value(par[0], name, parameter)
            else:
                self.scene.clearLastUndo()
    
    def flipSelected(self):
        blocks = [b for b in self.scene.selectedItems() if isinstance(b, Block)]
        if not blocks:
            return
        self.scene.DgmToUndo()
        for b in blocks:
            b.flip = not b.flip
            b.setFlip()
        self.redrawSelectedItems()
        self.redrawNodes()

    def fitView(self):
        rect = self.scene.itemsBoundingRect().adjusted(-20, -20, 20, 20)
        self.mainw.view.fitInView(rect, Qt.AspectRatioMode.KeepAspectRatio)

    # Subsystems

    def createSubsystem(self):
        self.scene.DgmToUndo()
        # Create subsystem Block        
                
        blocks = []
                
        for item in self.scene.selectedItems():
            blocks.append(item)
        b = subsBlock(None, self.scene, blocks)
        
        self.redrawNodes()
                                    
    def openSubsystem(self):
        item = self.scene.item
        item.openSubsystem()

    def exportSubsystem(self):
        """Write the subsystem as its own diagram file."""
        item = self.scene.item
        fname, _ = QFileDialog.getSaveFileName(
            self.mainw, 'Export subsystem',
            os.path.join(self.mainw.workingFolder, item.name), filter='*.dgm')
        if fname == '':
            return
        if not fname.endswith('.dgm'):
            fname += '.dgm'
        try:
            with open(fname, 'w', encoding='utf-8') as f:
                f.write(json.dumps(export_dict(item.save())))
        except OSError as e:
            QMessageBox.warning(self.mainw, 'Export subsystem', str(e))

    def insertFromFile(self):
        """Insert the content of a diagram file as a copy at the cursor."""
        fname, _ = QFileDialog.getOpenFileName(
            self.mainw, 'Insert from file', self.mainw.workingFolder, filter='*.dgm')
        if fname == '':
            return
        try:
            d, steps = dgmformat.load_dict(fname)
        except dgmformat.DgmFormatError as e:
            QMessageBox.warning(self.mainw, 'Insert from file', str(e))
            return
        data = insert_dict(d)
        pos = [b['pos'] for b in data['blocks']] + \
            [s['block']['pos'] for s in data['subsystems']]
        if pos:
            gr = GRID
            DPx = self.scene.evpos.x() - sum(p[0] for p in pos)/len(pos)
            DPy = self.scene.evpos.y() - sum(p[1] for p in pos)/len(pos)
            DPx = gr * ((DPx + gr /2) // gr)
            DPy = gr * ((DPy + gr /2) // gr)
        else:
            DPx = DPy = 0
        self.scene.DgmToUndo()
        before = io_blocks(self.scene)
        self.scene.DictToDgm(data, DPx, DPy)
        renumber_new(self.scene, before)
        self.deselect_all()
        
    # Connections and ports
    
    # Wire routing helpers (logic lives in supsisim.wiring)

    def _tup(self, p):
        return (p.x(), p.y())

    def _side(self, port):
        return wiring.port_side(isinstance(port, InPort), bool(port.parent.flip))

    def block_rect(self, block):
        return block_rect(block)

    def _fixed(self, backward=False):
        # Committed part of the wire being drawn, starting at its port
        r = self.conn.route()
        if backward:
            r = r[::-1]
        while len(r) >= 2 and r[-1] == r[-2]:
            r.pop()
        return r

    def _branch_dir(self, fixed):
        # A branch started from the menu first leaves its wire at right angles
        if self.state == DRAWFROMCONNECTION and len(fixed) == self.branchLen:
            return self.branchDir
        return None

    def _finish(self, fixed, start_port, target):
        # Route from the committed points into the target port
        dst = self._tup(target.scenePos())
        avoid = self.block_rect(target.parent)
        if len(fixed) == 1:
            return wiring.auto_route(fixed[0], self._side(start_port), dst,
                                     self._side(target), avoid)
        return wiring.route_to_port(fixed, dst, self._side(target), avoid,
                                    last_dir=self._branch_dir(fixed))

    def _preview(self, fixed, pos, port):
        return wiring.preview(fixed, self._tup(pos), 'h', side=self._side(port),
                              last_dir=self._branch_dir(fixed))

    def _commit_corner(self, event, backward=False):
        port = self.conn.port2 if backward else self.conn.port1
        r = self._preview(self._fixed(backward), event.scenePos(), port)
        r = wiring.simplify(r)
        self.conn.set_route(r[::-1] if backward else r)

    def _finish_at_inport(self, item):
        self.connectInPort(item)
        self.redrawNodes()
        self.state = IDLE
        self.mainw.view.setDragMode(QGraphicsView.DragMode.RubberBandDrag)

    def _drop_target(self, pos, want_input, source_block):
        # Nearest free port of the wanted kind on the block under pos
        blk = self.findBlockAt(pos)
        if blk is None or blk is source_block:
            return None
        cls = InPort if want_input else OutPort
        ports = [(p, self._tup(p.scenePos()), len(p.connections)==0 or not want_input)
                 for p in blk.childItems() if isinstance(p, cls)]
        return wiring.nearest_free_port(ports, self._tup(pos))

    def _inport_target(self, pos):
        # Free input under pos, or the nearest free input of the block under pos
        item = self.findInPortAt(pos)
        if isinstance(item, InPort) and len(item.connections)==0:
            return item
        return self._drop_target(pos, True, self.conn.port1.parent)

    def _ctrl_connect(self, pos):
        # Selected block's first free output -> nearest free input of the clicked block
        sel = [b for b in self.scene.selectedItems() if isinstance(b, Block)]
        if len(sel) != 1:
            return False
        target = self.findBlockAt(pos)
        if target is None or target is sel[0]:
            return False
        outs = sorted([p for p in sel[0].childItems() if isinstance(p, OutPort)],
                      key=lambda p: p.scenePos().y())
        if not outs:
            return False
        free = [p for p in outs if len(p.connections)==0]
        out = free[0] if free else outs[0]
        inp = self._drop_target(pos, True, sel[0])
        if inp is None:
            return False
        self.scene.DgmToUndo()
        conn = Connection(None, self.scene)
        conn.port1, conn.port2 = out, inp
        conn.set_route(wiring.auto_route(self._tup(out.scenePos()), self._side(out),
                                         self._tup(inp.scenePos()), self._side(inp),
                                         self.block_rect(target)))
        out.connections.append(conn)
        inp.connections.append(conn)
        self.redrawNodes()
        return True

    def connectInPort(self, item):
        if len(item.connections)==0:
            self.conn.port2 = item
            route = self._finish(self._fixed(), self.conn.port1, item)
            self.conn.set_route(route)
            self.conn.port1.connections.append(self.conn)
            self.conn.port2.connections.append(self.conn)
        self.conn = None

    def connectOutPort(self, item):
        self.conn.port1 = item
        route = self._finish(self._fixed(backward=True), self.conn.port2, item)
        self.conn.set_route(route[::-1])
        self.conn.port1.connections.append(self.conn)
        self.conn.port2.connections.append(self.conn)
        self.conn = None
 
    def deleteConn(self):
        try:
            self.scene.DgmToUndo()
            self.scene.item.remove()
            self.removeNodes()
            self.redrawNodes()
        except:
            pass
        
    def addConn(self):
        self.scene.DgmToUndo()
        c = self.scene.item
        route = c.route()
        i, p, self.branchDir = wiring.branch_point(route, self._tup(self.scene.evpos))
        prefix = route[:i+1] + [p]
        self.branchLen = len(prefix)
        self.conn = Connection(None, self.scene)
        self.conn.port1 = c.port1
        self.conn.pos1 = QPointF(*prefix[0])
        self.conn.connPoints = [QPointF(*q) for q in prefix[1:]]
        self.state = DRAWFROMCONNECTION
        self.firstTime = True

    def _branch_route(self, c, pos):
        # Route of the wire being drawn from an input when it joins wire c at pos
        tail = self._fixed(backward=True)[::-1]
        port = self.conn.port2
        return wiring.branch(c.route(), self._tup(pos), tail, self._side(port),
                             self.block_rect(port.parent))

    def link2Connection(self, c, pos):
        route = self._branch_route(c, pos)
        self.conn.port1 = c.port1
        self.conn.set_route(route)
        self.conn.port1.connections.append(self.conn)
        self.conn.port2.connections.append(self.conn)
        self.conn = None
        
    # Functions on diagram items
    
    def redrawSelectedItems(self):
        if len(self.scene.selectedItems())==1:
            mvFlag = False
        else:
            mvFlag = True
        
        for item in self.scene.selectedItems():
            if isinstance(item, Block):
                item.setPos(item.scenePos())
                for el in item.childItems():
                    try:
                        for conn in el.connections:
                            conn.clean()
                            conn.update_pos_from_ports(mvFlag)
                    except:
                        pass

    def getNumOfItems(self):
        tot = 0
        for item in self.scene.selectedItems():
            if isinstance(item, Block):
                tot += 1
        return tot
        
    def itemAt(self, pos):
        rect = QRectF(pos+QPointF(-DB,-DB), QSizeF(2*DB,2*DB))
        items =  self.scene.items(rect)
        return items

    def itemByDraw(self, pos):
        rect = QRectF(pos-QPointF(DB,DB), QSizeF(2*DB,2*DB))
        items =  self.scene.items(QRectF(pos-QPointF(DB,DB), QSizeF(2*DB,2*DB)))
        for item in items:
            if isinstance(item, Port):
                return(item)
        if self.conn is not None and self.conn.port1 is None:
            # Drawing from an input: a wire under the cursor is a branch target
            c = self.findOtherConnectionAt(pos, self.conn)
            if c is not None and c is not self.conn:
                return c
        return None
    
    def findInPortAt(self, pos):
        items =  self.scene.items(QRectF(pos-QPointF(DB,DB), QSizeF(2*DB,2*DB)))
        for el in items:
            if isinstance(el, InPort):
                return el
        return None

    def findOutPortAt(self, pos):
        items =  self.scene.items(QRectF(pos-QPointF(DB,DB), QSizeF(2*DB,2*DB)))
        for el in items:
            if isinstance(el, OutPort):
                return el
        return None

    def findBlockAt(self, pos):
        items =  self.scene.items(QRectF(pos-QPointF(DB,DB), QSizeF(2*DB,2*DB)))
        for el in items:
            if isinstance(el, Block):
                return el
        return None
        
    def setRect(self, p1, p2, delta):
        pt1X = min(p1.x(), p2.x())-delta
        pt2X = max(p1.x(), p2.x())+delta
        pt1Y = min(p1.y(), p2.y())-delta
        pt2Y = max(p1.y(), p2.y())+delta
        return QRectF(QPointF(pt1X,pt1Y), QPointF(pt2X, pt2Y))
            
    def findConnectionAt(self, pos):
        items =  self.scene.items(QRectF(pos-QPointF(DB,DB), QSizeF(2*DB,2*DB)))
        for c in items:
            if isinstance(c, Connection):
                points = [c.pos1]
                for el in c.connPoints:
                    points.append(el)
                points.append(c.pos2)
                N = len(points)
                for n in range(0,N-1):
                    p1 = points[n]
                    p2 = points[n+1]
                    rect = self.setRect(p1, p2, DB)
                    if rect.contains(pos):
                        return c
        return None
    
    def findOtherConnectionAt(self, pos, orig_c):
        items =  self.scene.items(QRectF(pos-QPointF(DB,DB), QSizeF(2*DB,2*DB)))
        for c in items:
            if isinstance(c, Connection) and isinstance(c.port1, OutPort):
                points = [c.pos1]
                for el in c.connPoints:
                    points.append(el)
                points.append(c.pos2)
                N = len(points)
                for n in range(0,N-1):
                    p1 = points[n]
                    p2 = points[n+1]
                    rect = self.setRect(p1, p2, DB)
                    if rect.contains(pos):
                        return c               
        return None

    def deleteSelected(self):
        self.removeNodes()
        
        dgmBlocks = []
        dgmSubsystems = []                
        
        items = self.scene.selectedItems()
        for item in items:
            if isinstance(item, subsBlock):
                dgmSubsystems.append(item)
            elif isinstance(item, Block):
                dgmBlocks.append(item)
            elif isinstance(item, Connection):
                self.scene.item = item
                self.deleteConn()
            else:
                pass
        for item in dgmBlocks:
            item.remove()
        for item in dgmSubsystems:
            item.remove()

        self.redrawNodes()
        self.mainw.closeOrphanWindows()
        
    def deselect_all(self):
        for el in self.scene.items():
            el.setSelected(False)
            
    # Connections points

    def clean_points(self, pts, m):
        N = len(pts)
        remPt = []
        for n in range(1,N-1):
            if m=='x':
                if pts[n-1].x() == pts[n].x() == pts[n+1].x():
                    remPt.append(pts[n])
            elif m=='y':
                if pts[n-1].y() == pts[n].y() == pts[n+1].y():
                    remPt.append(pts[n])
                
        for el in remPt:
            pts.remove(el)
        return pts
        
    def ptInLine(self, pt, p1, p2):
        rect = self.setRect(p1, p2, 0.5)
        if rect.contains(pt):
            return True
        else:
            return False
        
    # Functions for nodes
    
    def setNode(self, pts1, pts2):
        pts1 = self.clean_points(pts1, 'x')
        pts1 = self.clean_points(pts1, 'y')
        pts2 = self.clean_points(pts2, 'x')
        pts2 = self.clean_points(pts2, 'y')
        
        n = 0
        N = min(len(pts1), len(pts2))
        try:
            while pts1[n] == pts2[n] and n<N:
                n +=1
            p1_prev = pts1[n-1]
            p1 = pts1[n]
            p2_prev = pts2[n-1]
            p2 = pts2[n]
 
            if self.ptInLine(p1, p2_prev, p2):
                pos = p1
            elif self.ptInLine(p2, p1_prev, p1):
                pos = p2
            else:
                pos = p1_prev
            
            node = Node(None, self.scene)
            node.setPos(pos)
        except:
            pass

    def redrawNodesFromPort(self, p):
        N = len(p.connections)
        for n in range(0,N):
            if p.connections[n].port2.parent in self.scene.items():
                pts1 = [p.connections[n].pos1]
                for el in p.connections[n].connPoints:
                    pts1.append(el)
                pts1.append(p.connections[n].pos2)
                for m in range(n+1,N):
                    pts2 = [p.connections[m].pos1]
                    for el in p.connections[m].connPoints:
                        pts2.append(el)
                    pts2.append(p.connections[m].pos2)
                try:
                    self.setNode(pts1, pts2)
                except:
                    pass
               
    def redrawNodes(self):
        self.removeNodes()
        for item in self.scene.items():
            if isinstance(item, Block):
                for p in item.childItems():
                    if isinstance(p, OutPort):
                        if len(p.connections) > 1:
                            self.redrawNodesFromPort(p) 
                                            
    def removeNodes(self):
        for el in self.scene.items():
            if isinstance(el, Node):
                el.remove()
                
    # Positions functions
                
    def gridPos(self, pt):
         gr = GRID
         x = gr * ((pt.x() + gr /2) // gr)
         y = gr * ((pt.y() + gr /2) // gr)
         return QPointF(x,y)
                                
    # Mouse icons
                
    def setMouseInitDraw(self, pos):
        pointer = Qt.CursorShape.ArrowCursor
        itemB = self.findBlockAt(pos)
        itemOP = self.findOutPortAt(pos)
        itemIP = self.findInPortAt(pos)
        itemC = self.findConnectionAt(pos)
        if isinstance(itemB, Block):
            pointer = Qt.CursorShape.ArrowCursor
        elif isinstance(itemOP, OutPort) and len(itemOP.connections)==0:
            pointer = Qt.CursorShape.CrossCursor
        elif isinstance(itemIP, InPort) and len(itemIP.connections)==0:
            pointer = Qt.CursorShape.CrossCursor
        elif isinstance(itemC, Connection):
            seg = wiring.segment_at(itemC.route(), self._tup(pos), DB)
            if seg is not None and seg[1] == 'v':
                pointer = Qt.CursorShape.SizeHorCursor
            elif seg is not None:
                pointer = Qt.CursorShape.SizeVerCursor
            else:
                pointer = Qt.CursorShape.PointingHandCursor
        else:
            pointer = Qt.CursorShape.ArrowCursor
        self.scene.mainw.view.setCursor(pointer)        
            
    def setMouseByDraw(self, item):
        if isinstance(item, InPort) and len(item.connections)==0:
            pointer = Qt.CursorShape.CrossCursor
        elif isinstance(item, OutPort):
            pointer = Qt.CursorShape.CrossCursor
        elif isinstance(item, Connection) and self.state==DRAWFROMINPORT:
            pointer = Qt.CursorShape.CrossCursor            
        else:
            pointer = Qt.CursorShape.DragLinkCursor
        self.scene.mainw.view.setCursor(pointer) 
        
    # =================  State events functions  ========================
            
    def PDM(self, obj, event):    
        # Dummy function - No action
        pass

    def P00(self, obj, event):                                   
        # IDLE + MOUSEMOVE
        # Mouse is moving and blocks are selected if mouse over them
        self.setMouseInitDraw(event.scenePos())
        
        item = self.itemAt(event.scenePos())
        if item == None:
            self.deselect_all()
        else:
            try:
                item.setSelected(True)
            except:
                pass
        self.scene.updateDgm()
 
    def P01(self, obj, event):                                     
        # IDLE, ITEMSELECTED + LEFTMOUSEPRESSED
        # Look for connections and ports and begin drawing from them
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if self._ctrl_connect(event.scenePos()):
                self.consume = True
                return
        item = self.findConnectionAt(event.scenePos())
        if item != None:
            self.scene.currentItem = item
            self.currentPos = event.scenePos()
            self.moveRoute = item.route()
            self.pressPos = QPointF(event.scenePos())
            self.moveSeg = wiring.segment_at(self.moveRoute, self._tup(event.scenePos()), DB)
            self.deselect_all()
            self.scene.DgmToUndo()
            self.state = MOVECONN

        elif self.findOutPortAt(event.scenePos()) != None:
            item = self.findOutPortAt(event.scenePos())
            self.scene.DgmToUndo()
            self.state = DRAWFROMOUTPORT
            self.conn = Connection(None, self.scene)
            self.mainw.view.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.conn.port1 = item
            self.conn.pos1 = QPointF(item.scenePos())
            self.conn.pos2 = QPointF(item.scenePos())
            self.firstTime = True
            
        elif self.findInPortAt(event.scenePos()) != None:
            item = self.findInPortAt(event.scenePos())
            self.scene.DgmToUndo()
            self.state = DRAWFROMINPORT
            self.conn = Connection(None, self.scene)
            self.mainw.view.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.conn.port2 = item
            self.conn.pos1 = QPointF(item.scenePos())
            self.conn.pos2 = QPointF(item.scenePos())
            self.firstTime = True
            
        else:
            self.state = LEFTMOUSEPRESSED
            
    def P02(self, obj, event):                                     
        # IDLE, ITEMSELECTED + RIGHTMOUSEPRESSED
        # Check if more blocks are selected
        NumOfItems = self.getNumOfItems()
        if NumOfItems>1:
            self.scene.evpos = event.scenePos()
            self.subMenuSubsystem.exec(event.screenPos())            
            self.deselect_all()
            return
        
        items = self.itemAt(event.scenePos())
        blks = [b for b in items if isinstance(b, Block)]
        conn = [c for c in items if isinstance(c, Connection)]
        if blks:
            item = blks[0]
            item.setSelected(True)
            self.scene.item = item
            self.scene.evpos = event.scenePos()           
            if isinstance(item, subsBlock):
                self.menuSubsBlk.exec(event.screenPos())
            elif isinstance(item, IOBlock):
                self.menuIOPort.exec(event.screenPos())
            else:
                self.menuIOBlk.exec(event.screenPos())
                
        elif conn:                
#             self.scene.item = conn[0]
            self.scene.item = self.findConnectionAt(event.scenePos())  # New
            if self.scene.item in conn:
                self.scene.evpos = event.scenePos()
                try:
                    self.subMenuConn.exec(event.screenPos())
                except:
                    pass
            else:
                self.scene.evpos = event.scenePos()
                self.subMenuEditor.exec(event.screenPos())
                
        else:      
            self.scene.evpos = event.scenePos()
            self.subMenuEditor.exec(event.screenPos())
        self.deselect_all()
            
    def P03(self, obj, event):                                     
        # IDLE, ITEMSELECTED + MOUSEDOUBLECLICK
        item = self.findBlockAt(event.scenePos())
        self.deselect_all()
        if isinstance(item,subsBlock):
            self.scene.item = item
            self.openSubsystem()        

        elif isinstance(item, IOBlock):
            item.setSelected(True)
            self.scene.item = item
            self.ioPortNumber()
        
        elif isinstance(item, Block):
            item.setSelected(True)
            self.scene.item = item
            self.scene.evpos = event.scenePos()
            self.paramsBlock()
            
        else:
            pass
            
    def P04(self, obj, event):                                     
        # ITEMSELECTED + KEY_DEL
        self.deleteSelected()
        self.state = IDLE
        self.redrawNodes()

    def P05(self, obj, event):                                     
        # ITEMSELECTED + KEY_ESC
        self.state = IDLE

    def P06(self, obj, event):                                     
        # LEFTMOUSEPRESSED + MOUSEMOVE
        self.redrawSelectedItems()
        self.removeNodes()
                        
    def P07(self, obj, event):                                      
        # LEFTMOUSEPRESSED + MOUSERELEASED        
        self.redrawSelectedItems()
        self.redrawNodes()
        if self.scene.selectedItems():
            self.state = ITEMSELECTED
        else:
            self.state = IDLE
        
    def P08(self, obj, event):                                      
        # DRAWFROMOUTPORT + LEFTMOUSEPRESSED
        item = self._inport_target(event.scenePos())
        if item is not None:
            self._finish_at_inport(item)
        else:
            self._commit_corner(event)

    def P17(self, obj, event):
        # DRAWFROMOUTPORT, DRAWFROMCONNECTION + MOUSERELEASED
        # Releasing only finishes the wire on a free input (drag-to-connect)
        item = self._inport_target(event.scenePos())
        if item is not None:
            self._finish_at_inport(item)

    def P09(self, obj, event):                                     
        # DRAWFROMOUTPORT + RIGHTMOUSEPRESSED, KEY_ESC
        try:
            self.conn.remove()
            self.scene.undoDgm()
        except:
            pass
        self.conn = None
        self.state = IDLE
       
    def P10(self, obj, event):                                      
        # DRAWFROMOUTPORT + MOUSEMOVE
        item = self.itemByDraw(event.scenePos())
        self.setMouseByDraw(item)
        fixed = self._fixed()
        if isinstance(item, InPort) and len(item.connections)==0:
            route = self._finish(fixed, self.conn.port1, item)
        else:
            route = self._preview(fixed, event.scenePos(), self.conn.port1)
        self.conn.show_route(route)
                    
    def P11(self, obj, event):                                      
        # ITEMSELECTED + MOUSEMOVE
        self.setMouseInitDraw(event.scenePos())

    def _drag_segment(self, event):
        # Move the grabbed segment by the distance the mouse moved since the press
        item = self.scene.currentItem
        if item is None or self.moveSeg is None:
            return
        delta = event.scenePos() - self.pressPos
        if delta.x() == 0 and delta.y() == 0:
            item.set_route(self.moveRoute)
            return
        base = self.moveRoute[self.moveSeg[0]]
        item.move(self.moveSeg[0], QPointF(base[0]+delta.x(), base[1]+delta.y()), self.moveRoute)

    def P12(self, obj, event):
        # MOVECONN + MOUSEMOVE
        self._drag_segment(event)
        self.currentPos = event.scenePos()

    def P13(self, obj, event):
        # MOVECONN + MOUSERELEASE
        self.state = IDLE
        self._drag_segment(event)
        self.redrawNodes()
        self.scene.currentItem = None

    def P14(self, obj, event):                          
        # DRAWFROMINPORT + LEFTMOUSEPRESSED  OR MOUSERELEASED
        item1 = self.findOutPortAt(event.scenePos())
        if not isinstance(item1, OutPort):
            item1 = self._drop_target(event.scenePos(), False, self.conn.port2.parent)
        if isinstance(item1,OutPort):
            self.connectOutPort(item1)  
            self.redrawNodes()
            self.state = IDLE
            self.mainw.view.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
            return
        
        try:
            item2 = self.findOtherConnectionAt(event.scenePos(), self.conn)
        except:
            pass
            
        if isinstance(item2, Connection):
            self.link2Connection(item2, event.scenePos())
            self.redrawNodes()
            self.state = IDLE
            self.mainw.view.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        elif event.type() == QEvent.Type.GraphicsSceneMousePress:
            self._commit_corner(event, backward=True)

    def P15(self, obj, event):
        # DRAWFROMINPORT + MOUSEMOVE
        item = self.itemByDraw(event.scenePos())
        self.setMouseByDraw(item)
        fixed = self._fixed(backward=True)
        if isinstance(item, OutPort):
            route = self._finish(fixed, self.conn.port2, item)
        elif isinstance(item, Connection) and isinstance(item.port1, OutPort):
            self.conn.show_route(self._branch_route(item, event.scenePos()))
            return
        else:
            route = self._preview(fixed, event.scenePos(), self.conn.port2)
        self.conn.show_route(route[::-1])
        
    def P16(self, obj, event):                                      
        # DRAWFROMCONNECTION + LEFTMOUSEPRESSED
        item = self._inport_target(event.scenePos())
        if item is not None:
            self._finish_at_inport(item)
        else:
            self._commit_corner(event)
                
    def eventFilter(self, obj, event):
        if self.active:
            ev = -1
            if event.type() ==  QEvent.Type.GraphicsSceneMouseMove:
                ev = MOUSEMOVE
                
            if event.type() ==  QEvent.Type.GraphicsSceneMousePress:
                self.mainw.statusLabel.setText('')
                if event.button() == Qt.MouseButton.LeftButton:
                    ev = LEFTMOUSEPRESSED
                if event.button() == Qt.MouseButton.RightButton:
                    ev = RIGHTMOUSEPRESSED
            
            if event.type() == QEvent.Type.GraphicsSceneMouseRelease:
                ev = MOUSERELEASED
                    
            if event.type() == QEvent.Type.GraphicsSceneMouseDoubleClick:
                self.mainw.statusLabel.setText('')
                ev = MOUSEDOUBLECLICK
    
            if event.type() == QEvent.Type.KeyPress and self.state not in \
               (DRAWFROMOUTPORT, DRAWFROMINPORT, DRAWFROMCONNECTION):
                ctrl = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
                if ctrl and event.key() == Qt.Key.Key_I:
                    self.flipSelected()
                    return True
                if not ctrl and event.key() == Qt.Key.Key_Space:
                    self.fitView()
                    return True

            if event.type() == QEvent.Type.KeyPress:
                self.mainw.statusLabel.setText('')
                if event.key() == Qt.Key.Key_Delete:
                    ev = KEY_DEL
                if event.key() == Qt.Key.Key_Escape:
                    ev = KEY_ESC
            if ev != -1:
                drawing = self.state in (DRAWFROMOUTPORT, DRAWFROMINPORT, DRAWFROMCONNECTION)
                fun = self.Fun[self.state][ ev]
                self.consume = False
                fun(obj, event)
                if self.consume:
                    return True
                # Clicks while drawing a wire belong to the editor only
                if drawing and ev in (LEFTMOUSEPRESSED, MOUSERELEASED):
                    return True

        return False

