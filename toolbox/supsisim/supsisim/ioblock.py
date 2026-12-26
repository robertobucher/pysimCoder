"""
Subsystem In/Out blocks and the ports that link through subsystem borders.

An In block inside a subsystem stands for the subsystem's input port with
the same number; an Out block for its output port. Code generation reads
port node IDs; the output port of an In block and the output ports of a
subsystem block are LinkedOutPorts, whose node ID is the node ID of the real
source behind them. The diagram itself is never rewired.
"""

import sys
import traceback

from supsisim.qtvers import *

from supsisim.block import Block
from supsisim.port import InPort, OutPort
from supsisim import subsys_io


def real_scene(item):
    """The scene an item is in (Block shadows QGraphicsItem.scene())."""
    return QGraphicsItem.scene(item)


def owner_of(scene):
    """The subsystem block whose inside is this scene, or None."""
    return getattr(scene, 'owner', None)


def top_scene(scene):
    """The diagram's top scene above a (subsystem) scene."""
    while owner_of(scene) is not None:
        up = real_scene(owner_of(scene))
        if up is None:
            break
        scene = up
    return scene


def below(scene, top):
    """True if scene is a subsystem scene somewhere inside top."""
    while owner_of(scene) is not None:
        scene = real_scene(owner_of(scene))
        if scene is None:
            return False
        if scene is top:
            return True
    return False


def detached(scene):
    """True if a subsystem scene (or one above it) belongs to a subsystem
    block that is no longer in any diagram (deleted, or replaced by undo)."""
    while owner_of(scene) is not None:
        scene = real_scene(owner_of(scene))
        if scene is None:
            return True
    return False


def is_subsystem(block):
    return hasattr(block, 'sceneSubs')


def source_node(in_port, seen):
    """Node ID feeding an input port, as the code generation loop finds it."""
    if not in_port.connections:
        return '0'
    c = in_port.connections[0]
    while not isinstance(c.port1, OutPort):
        try:
            c = c.port1.parent.port_in.connections[0]
        except (AttributeError, ValueError):
            raise ValueError('Problem in diagram: outputs connected together!')
    p = c.port1
    if isinstance(p, LinkedOutPort):
        return p.resolve(seen)
    return p.nodeID


class LinkedOutPort(OutPort):
    """Output port whose node ID is the one of the source behind it."""

    @property
    def nodeID(self):
        if self.linked():
            try:
                return self.resolve(set())
            except Exception:
                traceback.print_exc(file=sys.stderr)
                raise
        return self._nodeID

    @nodeID.setter
    def nodeID(self, value):
        self._nodeID = value

    def linked(self):
        b = self.parent
        if is_subsystem(b):
            return True
        if isinstance(b, IOBlock):
            return owner_of(real_scene(b)) is not None
        return False

    def inner_port(self):
        """The input port this port stands for (None if there is none)."""
        b = self.parent
        if is_subsystem(b):
            # output port k of a subsystem -> Out block k inside
            k = b.getPorts()[1].index(self) + 1
            outs = b.ioBlocks()[1]
            for io in outs:
                if io.ioport == k:
                    return io.getPorts()[0][0]
            return None
        # In block k inside subsystem S -> input port k of S
        sub = owner_of(real_scene(b))
        ins = sub.getPorts()[0]
        if 1 <= b.ioport <= len(ins):
            return ins[b.ioport - 1]
        return None

    def resolve(self, seen):
        if id(self) in seen:
            raise ValueError('Problem in diagram: subsystem ports form a loop!')
        seen.add(id(self))
        p = self.inner_port()
        if p is None:
            return '0'
        return source_node(p, seen)


class IOBlock(Block):
    """In (0 inputs, 1 output) or Out (1 input, 0 outputs) block of a subsystem."""

    def __init__(self, *args, ioport=None):
        super(IOBlock, self).__init__(*args)
        if ioport is None:
            ioport = subsys_io.next_free(
                b.ioport for b in io_blocks(self.scene, self.kind) if b is not self)
        self.ioport = ioport

    @property
    def ioport(self):
        return self._ioport

    @ioport.setter
    def ioport(self, n):
        # repaint: the scene's change makes the subsystem block re-sync
        self._ioport = n
        self.update()

    @property
    def kind(self):
        return 'in' if self.outp == 1 else 'out'

    def add_outPort(self, n):
        L = self.outp
        dExt, dSpc = self.getPPos(L)
        pos = -self.h/2 + dExt + dSpc*n
        port = LinkedOutPort(self, self.scene)
        port.block = self
        xpos = (self.w)/2
        port.setPos(xpos, pos)
        return port

    def save(self):
        d = super(IOBlock, self).save()
        d['ioport'] = self.ioport
        return d

    def clone(self, pt):
        n = subsys_io.next_free(b.ioport for b in io_blocks(self.scene, self.kind))
        name = subsys_io.renumbered_name(self.name, self.kind, self.ioport, n) or self.name
        b = IOBlock(None, self.scene, name, self.inp, self.outp,
                    self.insetble, self.outsetble, self.icon, self.params,
                    self.helpTxt, self.dims, self.flip, ioport=n)
        b.setPos(self.scenePos().__add__(pt))
        return b

    def setName(self, name):
        """Rename and re-center the label (as the Change Name dialog does)."""
        self.name = name
        self.label.setPlainText(name)
        w = self.label.boundingRect().width()
        self.label.setPos(-w/2, self.h/2+5)


def io_blocks(scene, kind=None):
    """IO blocks in a scene (of one kind if given)."""
    return [b for b in scene.items()
            if isinstance(b, IOBlock) and (kind is None or b.kind == kind)]


def io_tree(scene):
    """Port numbers of all subsystems below a scene, in the shape of
    subsys_io.validate_tree."""
    def subs(sc):
        out = []
        for b in sc.items():
            if is_subsystem(b):
                ins, outs = b.getPorts()
                out.append({'name': b.name,
                            'in': [io.ioport for io in io_blocks(b.sceneSubs, 'in')],
                            'out': [io.ioport for io in io_blocks(b.sceneSubs, 'out')],
                            'nin': len(ins), 'nout': len(outs),
                            'children': subs(b.sceneSubs)})
        return sorted(out, key=lambda d: d['name'])
    return {'name': getattr(getattr(scene, 'mainw', None), 'filename', ''),
            'top_io': len(io_blocks(scene)), 'subsystems': subs(scene)}


def renumber_new(scene, before):
    """After a paste: IO blocks not in `before` whose number is already used
    take the next free number (and the matching default name)."""
    new = [b for b in io_blocks(scene) if b not in before]
    for kind in ('in', 'out'):
        used = [b.ioport for b in before if b.kind == kind]
        for b in sorted((b for b in new if b.kind == kind), key=lambda b: b.ioport):
            if b.ioport in used:
                n = subsys_io.next_free(used)
                # the name as pasted (Block.setLabel may have de-duplicated it)
                name = subsys_io.renumbered_name(getattr(b, 'loadedName', b.name),
                                                 kind, b.ioport, n)
                b.ioport = n
                if name:
                    b.setName(name)
            used.append(b.ioport)


def load_io_block(scene, item):
    """IOBlock from a block dict ('ioport' missing -> number from an old
    in_N/out_N name if free, else the next free number)."""
    try:
        kind = 'in' if item['outp'] == 1 else 'out'
        used = [b.ioport for b in io_blocks(scene, kind)]
        n = item.get('ioport')
        name = item['name']
        if n is None:
            n = subsys_io.number_from_name(name, kind + '_')
            if n is None or n in used:
                n = subsys_io.next_free(used)
            if name in ('In', 'Out'):
                # dropped from the library
                name = subsys_io.default_name(kind, n)
        b = IOBlock(None, scene, name, item['inp'], item['outp'],
                    item['inset'], item['outset'], item['icon'],
                    item['params'], item['help'], item['dims'], item['flip'],
                    ioport=n)
        b.loadedName = name
        return b
    except Exception:
        traceback.print_exc(file=sys.stderr)
        raise
