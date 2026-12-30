"""
Diagrams used to pin the generated code (tmp.py) of the code generator.

generate(scene) runs the real code generation (scene.codegen(False)) in a
temporary directory and returns tmp.py with the repository root replaced by
<ROOT>. CASES maps a case name to a function building the window: every old
diagram plus a few built subsystem layouts. EXPECTED_WIRING states, for the
built cases, which source block feeds each input (checked on the generated
RCPblk calls, see wiring_errors).
"""

import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))
import harness as h  # noqa: E402
from harness import QPointF  # noqa: E402
from supsisim.connection import Connection  # noqa: E402
from supsisim.subsblock import subsBlock  # noqa: E402


def generate(scene):
    """tmp.py written by scene.codegen(False), or None if codegen failed."""
    old = os.getcwd()
    with tempfile.TemporaryDirectory() as d:
        os.chdir(d)
        try:
            ok = scene.codegen(False)
            if not ok or not os.path.exists('tmp.py'):
                return None
            with open('tmp.py', encoding='utf-8') as f:
                txt = f.read()
        finally:
            os.chdir(old)
    return txt.replace(h.ROOT, '<ROOT>')


# --- building diagrams ------------------------------------------------------

def wire(scene, out_port, in_port):
    c = Connection(None, scene)
    c.port1, c.port2 = out_port, in_port
    c.pos1, c.pos2 = out_port.scenePos(), in_port.scenePos()
    xm = (c.pos1.x() + c.pos2.x()) / 2
    c.connPoints = [QPointF(xm, c.pos1.y()), QPointF(xm, c.pos2.y())]
    out_port.connections.append(c)
    in_port.connections.append(c)
    c.update_path()
    return c


def ports(b):
    return b.getPorts()


def find(scene, name):
    for b in scene.items():
        if isinstance(b, h.Block) and b.name == name:
            return b
    raise KeyError(name)


def make_subsystem(w, blocks):
    before = {id(b) for b in w.scene.items() if isinstance(b, subsBlock)}
    w.scene.clearSelection()
    for b in blocks:
        b.setSelected(True)
    w.editor.createSubsystem()
    w.scene.clearSelection()
    new = [b for b in w.scene.items() if isinstance(b, subsBlock) and id(b) not in before]
    assert len(new) == 1, new
    return new[0]


def chain(w, names):
    """Wire out port 0 of each block to in port 0 of the next."""
    s = w.scene
    for a, b in zip(names, names[1:]):
        wire(s, ports(find(s, a))[1][0], ports(find(s, b))[0][0])


def build_nested():
    # A -> [Outer: B -> [Inner: C] -> D] -> E
    w = h.make([h.blk('A', 0, 1, (-400, 0)), h.blk('B', 1, 1, (-200, 0)),
                h.blk('C', 1, 1, (0, 0)), h.blk('D', 1, 1, (200, 0)),
                h.blk('E', 1, 0, (400, 0))])
    chain(w, 'ABCDE')
    inner = make_subsystem(w, [find(w.scene, 'C')])
    make_subsystem(w, [find(w.scene, 'B'), inner, find(w.scene, 'D')])
    return w


def build_subsys_to_subsys():
    # A -> [S1: B] -> [S2: C] -> D
    w = h.make([h.blk('A', 0, 1, (-400, 0)), h.blk('B', 1, 1, (-200, 0)),
                h.blk('C', 1, 1, (0, 0)), h.blk('D', 1, 0, (200, 0))])
    chain(w, 'ABCD')
    make_subsystem(w, [find(w.scene, 'B')])
    make_subsystem(w, [find(w.scene, 'C')])
    return w


def build_fan_in_out():
    # A feeds B and C inside S (one In block, fan-out inside);
    # B, C -> G (2 inputs) inside; G feeds D and E outside (one Out block)
    w = h.make([h.blk('A', 0, 1, (-400, 0)), h.blk('B', 1, 1, (-200, -100)),
                h.blk('C', 1, 1, (-200, 100)), h.blk('G', 2, 1, (0, 0)),
                h.blk('D', 1, 0, (300, -100)), h.blk('E', 1, 0, (300, 100))])
    s = w.scene
    a_out = ports(find(s, 'A'))[1][0]
    wire(s, a_out, ports(find(s, 'B'))[0][0])
    wire(s, a_out, ports(find(s, 'C'))[0][0])
    g_in = ports(find(s, 'G'))[0]
    wire(s, ports(find(s, 'B'))[1][0], g_in[0])
    wire(s, ports(find(s, 'C'))[1][0], g_in[1])
    g_out = ports(find(s, 'G'))[1][0]
    wire(s, g_out, ports(find(s, 'D'))[0][0])
    wire(s, g_out, ports(find(s, 'E'))[0][0])
    make_subsystem(w, [find(s, n) for n in 'BCG'])
    return w


def build_two_copies():
    # A -> [S: B] -> D and A2 -> [copy of S] -> D2
    w = h.make([h.blk('A', 0, 1, (-400, 0)), h.blk('B', 1, 1, (0, 0)),
                h.blk('D', 1, 0, (400, 0)),
                h.blk('A2', 0, 1, (-400, 300)), h.blk('D2', 1, 0, (400, 300))])
    s = w.scene
    chain(w, ['A', 'B', 'D'])
    sub = make_subsystem(w, [find(s, 'B')])
    before = {id(b) for b in s.items() if isinstance(b, subsBlock)}
    s.DictToDgm({'blocks': [], 'connections': [], 'subsystems': [sub.save()]}, 0, 300)
    copy = [b for b in s.items() if isinstance(b, subsBlock) and id(b) not in before][0]
    wire(s, ports(find(s, 'A2'))[1][0], ports(copy)[0][0])
    wire(s, ports(copy)[1][0], ports(find(s, 'D2'))[0][0])
    return w


BUILT = {
    'nested': build_nested,
    'subsys_to_subsys': build_subsys_to_subsys,
    'fan_in_out': build_fan_in_out,
    'two_copies': build_two_copies,
}

# block -> list of source blocks, one per input (in port order).
# Code names in tmp.py are <name>_<ident>; two_copies has two B blocks, the
# check uses all blocks with that name.
EXPECTED_WIRING = {
    'nested': {'B': ['A'], 'C': ['B'], 'D': ['C'], 'E': ['D']},
    'subsys_to_subsys': {'B': ['A'], 'C': ['B'], 'D': ['C']},
    'fan_in_out': {'B': ['A'], 'C': ['A'], 'G': ['B', 'C'], 'D': ['G'], 'E': ['G']},
    'two_copies': {'D': ['B'], 'D2': ['B']},
}


# pairs of blocks whose inputs must come from different nodes
DISTINCT_INPUTS = {'two_copies': [('D', 'D2')]}


def _old_case(path):
    return lambda: h.load_window(path)


CASES = {}
for _f in h.old_diagrams():
    CASES[os.path.relpath(_f, h.ROOT)] = _old_case(_f)
CASES.update(BUILT)


# --- checking the generated calls -----------------------------------------

CALL = re.compile(r'^(\w+)_(\d+) = \w+\((.*)\)$', re.M)


def calls(txt):
    """[(name, ident, [in nodes], [out nodes])] of the block instances."""
    out = []
    for name, ident, args in CALL.findall(txt):
        lists = re.findall(r'\[([0-9,]*)\]', args)
        out.append((name, int(ident), lists))
    return out


def wiring_errors(case, txt):
    """Messages for inputs not fed by the expected source (built cases)."""
    blocks = calls(txt)
    exp = EXPECTED_WIRING[case]
    errs = []
    two = {b: [x for x in blocks if x[0] == b] for b in {x[0] for x in blocks}}
    for (name, ident, lists) in blocks:
        if name not in exp:
            continue
        inputs = lists[0].split(',') if lists and lists[0] else []
        for k, src in enumerate(exp[name]):
            got = inputs[k] if k < len(inputs) else None
            src_nodes = []
            for (n2, i2, l2) in two.get(src, []):
                outs = l2[-1].split(',') if l2 else []
                src_nodes.extend(outs)
            if got not in src_nodes or got == '0':
                errs.append('%s: %s_%d input %d = %s, expected an output of %s (%s)'
                            % (case, name, ident, k + 1, got, src, src_nodes))
    for a, b in DISTINCT_INPUTS.get(case, []):
        ia = [x[2][0] for x in blocks if x[0] == a]
        ib = [x[2][0] for x in blocks if x[0] == b]
        if not ia or not ib or ia[0] == ib[0]:
            errs.append('%s: %s and %s must be fed by different nodes (%s, %s)' % (case, a, b, ia, ib))
    return errs
