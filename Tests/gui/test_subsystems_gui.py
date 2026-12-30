"""
Offscreen GUI tests of subsystems: In/Out blocks, code generation through
subsystem boundaries, port sync, windows, export/insert.

Run from the repository root:
    QT_QPA_PLATFORM=offscreen python -m unittest discover -s Tests/gui -v
"""

import json
import os
import sys
import tempfile
import unittest
from unittest import mock

try:
    import PyQt6  # noqa: F401
except ImportError:  # pragma: no cover
    raise unittest.SkipTest('PyQt6 not available')

sys.path.insert(0, os.path.dirname(__file__))
import harness as h  # noqa: E402
import codegen_cases as cc  # noqa: E402
from harness import QPointF  # noqa: E402
from supsisim.connection import Connection  # noqa: E402
from supsisim.subsblock import subsBlock  # noqa: E402

GOLDEN = os.path.join(os.path.dirname(__file__), 'fixtures', 'codegen_golden.json')
with open(GOLDEN, encoding='utf-8') as _f:
    GOLD = json.load(_f)


def scenes(scene):
    """The scene and all subsystem scenes below it."""
    out = [scene]
    for b in scene.items():
        if isinstance(b, subsBlock):
            out += scenes(b.sceneSubs)
    return out


def wiring_snapshot(scene):
    snap = []
    for s in scenes(scene):
        for it in s.items():
            if isinstance(it, Connection):
                snap.append(('c', id(it), id(it.port1), id(it.port2)))
            elif isinstance(it, h.Block):
                for p in it.ports():
                    snap.append(('p', id(p), tuple(id(c) for c in p.connections)))
    return sorted(snap)


def subsystems(scene):
    return [b for b in scene.items() if isinstance(b, subsBlock)]


def io_blocks(scene):
    return [b for b in scene.items() if isinstance(b, h.Block) and b.params == 'IOBlk']


class TestCodegenThroughSubsystems(unittest.TestCase):
    def test_codegen_twice_identical_and_wires_untouched(self):
        for case in ('nested', 'fan_in_out', 'two_copies'):
            with self.subTest(case=case):
                w = cc.BUILT[case]()
                before = wiring_snapshot(w.scene)
                first = cc.generate(w.scene)
                self.assertEqual(wiring_snapshot(w.scene), before)
                second = cc.generate(w.scene)
                self.assertEqual(wiring_snapshot(w.scene), before)
                self.assertEqual(first, GOLD[case])
                self.assertEqual(second, first)
                w.hide()

    def test_renamed_io_block_codegen(self):
        w = cc.build_subsys_to_subsys()
        s1 = [s for s in subsystems(w.scene) if s.sceneSubs.items() and
              any(b.name == 'B' for b in s.sceneSubs.items() if isinstance(b, h.Block))][0]
        io_in = [b for b in io_blocks(s1.sceneSubs) if b.outp == 1][0]
        io_in.name = 'speed'
        io_in.label.setPlainText('speed')
        self.assertEqual(cc.generate(w.scene), GOLD['subsys_to_subsys'])
        w.hide()

    def test_copied_io_block_codegen_no_crash(self):
        from supsisim.ioblock import IOBlock
        w = cc.build_subsys_to_subsys()
        sub = subsystems(w.scene)[0]
        io_in = [b for b in io_blocks(sub.sceneSubs) if b.outp == 1][0]
        before = set(io_blocks(sub.sceneSubs))
        io_in.clone(QPointF(0, 100))
        new = [b for b in io_blocks(sub.sceneSubs) if b not in before]
        self.assertEqual(len(new), 1)
        self.assertIsInstance(new[0], IOBlock)
        self.assertEqual(new[0].ioport, 2)
        self.assertEqual(cc.generate(w.scene), GOLD['subsys_to_subsys'])
        w.hide()

    def test_move_after_codegen_moves_wire(self):
        w = cc.build_subsys_to_subsys()
        cc.generate(w.scene)
        d = cc.find(w.scene, 'D')
        w.scene.clearSelection()
        d.setSelected(True)
        d.setPos(d.pos() + QPointF(100, 60))
        w.editor.redrawSelectedItems()
        d_in = d.getPorts()[0][0]
        visible = [c for c in w.scene.items() if isinstance(c, Connection) and c.port2 is d_in]
        self.assertEqual(len(visible), 1)
        end = visible[0].route()[-1]
        self.assertEqual(end, (d_in.scenePos().x(), d_in.scenePos().y()))
        self.assertIn(visible[0], d_in.connections)
        w.hide()


def in_blocks(scene):
    return sorted([b for b in io_blocks(scene) if b.outp == 1], key=lambda b: b.ioport)


class TestValidationBeforeCodegen(unittest.TestCase):
    def run_act(self, w, act='codegenAct', target='codegen'):
        import supsisim.pyEdit as pe
        with mock.patch.object(pe.QMessageBox, 'warning') as warn, \
                mock.patch.object(w.scene, target, return_value=True) as spy:
            getattr(w, act)()
        w.hide()
        return warn, spy

    def assert_blocked(self, warn, spy, *texts):
        spy.assert_not_called()
        self.assertEqual(warn.call_count, 1)
        msg = warn.call_args[0][2]
        for t in texts:
            self.assertIn(t, msg)

    def test_io_block_at_top_level(self):
        io = dict(h.blk('in_1', 0, 1, (0, 0)), icon='IO', params='IOBlk')
        w = h.make([io, h.blk('X', 1, 0, (200, 0))])
        self.assert_blocked(*self.run_act(w), 'top level')

    def test_io_block_at_top_level_blocks_simulation(self):
        io = dict(h.blk('in_1', 0, 1, (0, 0)), icon='IO', params='IOBlk')
        w = h.make([io])
        self.assert_blocked(*self.run_act(w, 'runAct', 'simrun'), 'top level')

    def test_duplicate_number(self):
        w = cc.build_subsys_to_subsys()
        sub = subsystems(w.scene)[0]
        c = in_blocks(sub.sceneSubs)[0].clone(QPointF(0, 100))
        c.ioport = 1
        self.assert_blocked(*self.run_act(w), sub.name + ': input 1', 'twice')

    def test_gap(self):
        w = cc.build_subsys_to_subsys()
        sub = subsystems(w.scene)[0]
        c = in_blocks(sub.sceneSubs)[0].clone(QPointF(0, 100))
        c.ioport = 3
        self.assert_blocked(*self.run_act(w), sub.name + ': input 2', 'missing')

    def test_nested_path(self):
        w = cc.build_nested()
        outer = subsystems(w.scene)[0]
        inner = subsystems(outer.sceneSubs)[0]
        c = in_blocks(inner.sceneSubs)[0].clone(QPointF(0, 100))
        c.ioport = 1
        self.assert_blocked(*self.run_act(w), outer.name + '/' + inner.name + ': input 1')

    def test_valid_diagram_generates(self):
        w = cc.build_nested()
        warn, spy = self.run_act(w)
        warn.assert_not_called()
        spy.assert_called_once_with(True)


_LIB = []


def library():
    """One library window for the whole module (built once, kept alive)."""
    if not _LIB:
        from supsisim.library import Library
        _LIB.append(Library())
    return _LIB[0]


def palette_block(name):
    """The drag data of a block in the library's Subsystem tab (Block.save())."""
    lib = library()
    for i in range(lib.tabs.count()):
        if lib.tabs.tabText(i) != 'Subsystem':
            continue
        view = lib.tabs.widget(i).findChild(h.QGraphicsView)
        for b in view.scene().items():
            if isinstance(b, h.Block) and b.name == name:
                return b.save()
    raise KeyError(name)


def drop(scene, data, pos):
    d = dict(data)
    d['pos'] = pos
    scene.DgmToUndo()
    scene.loadBlock(d)


def ios(scene, kind):
    return sorted((b.ioport, b.name) for b in io_blocks(scene) if b.kind == kind)


class TestLibraryIOBlocks(unittest.TestCase):
    def test_library_has_subsystem_tab(self):
        lib = library()
        tabs = [lib.tabs.tabText(i) for i in range(lib.tabs.count())]
        self.assertIn('Subsystem', tabs)
        sub = [(el['name'], el['ip'], el['op'], el['params'], el['icon'])
               for el in lib.libConfig if el['lib'] == 'Subsystem']
        self.assertEqual(sorted(sub), [('In', 0, 1, 'IOBlk', 'IO'), ('Out', 1, 0, 'IOBlk', 'IO')])

    def test_drop_numbers_and_names(self):
        w = h.make([])
        drop(w.scene, palette_block('In'), (0, 0))
        drop(w.scene, palette_block('In'), (0, 200))
        drop(w.scene, palette_block('Out'), (300, 0))
        self.assertEqual(ios(w.scene, 'in'), [(1, 'In1'), (2, 'In2')])
        self.assertEqual(ios(w.scene, 'out'), [(1, 'Out1')])
        from supsisim.ioblock import IOBlock
        self.assertTrue(all(isinstance(b, IOBlock) for b in io_blocks(w.scene)))
        w.hide()

    def test_paste_takes_next_free_number(self):
        w = h.make([])
        drop(w.scene, palette_block('In'), (0, 0))
        drop(w.scene, palette_block('In'), (0, 200))
        w.scene.clearSelection()
        [b for b in io_blocks(w.scene) if b.ioport == 1][0].setSelected(True)
        w.copyAct()
        w.pasteAct()
        self.assertEqual(ios(w.scene, 'in'), [(1, 'In1'), (2, 'In2'), (3, 'In3')])
        w.hide()

    def test_load_keeps_numbers(self):
        # file load / undo keep duplicates as they are (validation reports them)
        io = dict(h.blk('a', 0, 1, (0, 0)), icon='IO', params='IOBlk', ioport=1)
        io2 = dict(h.blk('b', 0, 1, (0, 200)), icon='IO', params='IOBlk', ioport=1)
        w = h.make([io, io2])
        self.assertEqual(ios(w.scene, 'in'), [(1, 'a'), (1, 'b')])
        w.hide()

    def test_clone_gives_next_free_io_block(self):
        from supsisim.ioblock import IOBlock
        w = h.make([])
        drop(w.scene, palette_block('In'), (0, 0))
        drop(w.scene, palette_block('In'), (0, 200))
        src = [b for b in io_blocks(w.scene) if b.ioport == 1][0]
        w.scene.item = src
        w.editor.cloneBlock()
        self.assertEqual(ios(w.scene, 'in'), [(1, 'In1'), (2, 'In2'), (3, 'In3')])
        self.assertTrue(all(isinstance(b, IOBlock) for b in io_blocks(w.scene)))
        w.hide()

    def test_port_number_dialog(self):
        import supsisim.editor as ed
        w = h.make([])
        drop(w.scene, palette_block('In'), (0, 0))
        b = io_blocks(w.scene)[0]
        w.scene.item = b
        n = len(w.scene.undoList)
        with mock.patch.object(ed.QInputDialog, 'getInt', return_value=(5, True)):
            w.editor.ioPortNumber()
        self.assertEqual(b.ioport, 5)
        self.assertEqual(len(w.scene.undoList), n + 1)
        w.undoAct()
        self.assertEqual(ios(w.scene, 'in'), [(1, 'In1')])
        w.hide()

    def test_io_block_menu(self):
        w = h.make([])
        texts = [a.text() for a in w.editor.menuIOPort.actions()]
        self.assertEqual(texts, ['Port number...', 'Flip Block', 'Change Name',
                                 'Copy Block', 'Delete Block'])
        w.hide()


def two_input_subsystem():
    """A1, A2 -> [S: G (2 inputs)] -> D; returns (window, subsystem)."""
    w = h.make([h.blk('A1', 0, 1, (-400, -60)), h.blk('A2', 0, 1, (-400, 60)),
                h.blk('G', 2, 1, (0, 0)), h.blk('D', 1, 0, (300, 0))])
    s = w.scene
    g_in = cc.ports(cc.find(s, 'G'))[0]
    cc.wire(s, cc.ports(cc.find(s, 'A1'))[1][0], g_in[0])
    cc.wire(s, cc.ports(cc.find(s, 'A2'))[1][0], g_in[1])
    cc.wire(s, cc.ports(cc.find(s, 'G'))[1][0], cc.ports(cc.find(s, 'D'))[0][0])
    sub = cc.make_subsystem(w, [cc.find(s, 'G')])
    h.app.processEvents()
    return w, sub


def visible_connections(scene):
    return [c for c in scene.items() if isinstance(c, Connection)]


class TestPortsFollowIOBlocks(unittest.TestCase):
    def test_drop_in_adds_port_and_label(self):
        w, sub = two_input_subsystem()
        self.assertEqual(sub.inp, 2)
        drop(sub.sceneSubs, palette_block('In'), (-300, 200))
        h.app.processEvents()
        self.assertEqual(sub.inp, 3)
        self.assertEqual(len(sub.getPorts()[0]), 3)
        self.assertEqual(sub.portLabels()[0], ['in_1', 'in_2', 'In3'])
        # the block grew to hold three ports
        self.assertGreaterEqual(sub.dims[1], 60 + 40 * 2)
        w.hide()

    def test_delete_wired_in_block_removes_port_and_wire(self):
        w, sub = two_input_subsystem()
        n_conn = len(visible_connections(w.scene))
        in2 = [b for b in io_blocks(sub.sceneSubs) if b.name == 'in_2'][0]
        port2 = sub.getPorts()[0][1]
        self.assertEqual(len(port2.connections), 1)
        in2.remove()
        h.app.processEvents()
        self.assertEqual(sub.inp, 1)
        self.assertEqual(len(sub.getPorts()[0]), 1)
        conns = visible_connections(w.scene)
        self.assertEqual(len(conns), n_conn - 1)
        a2_out = cc.ports(cc.find(w.scene, 'A2'))[1][0]
        self.assertEqual(a2_out.connections, [])
        for c in conns:
            self.assertIn(c.port2, c.port2.parent.ports())
            self.assertIn(c, c.port2.connections)
        d = {}
        w.scene.DgmToDict(d)
        self.assertEqual(len(d['connections']), n_conn - 1)
        self.assertEqual(d['subsystems'][0]['block']['inp'], 1)
        w.hide()

    def test_rename_changes_label(self):
        w, sub = two_input_subsystem()
        in1 = [b for b in io_blocks(sub.sceneSubs) if b.name == 'in_1'][0]
        in1.setName('speed')
        h.app.processEvents()
        self.assertEqual(sub.portLabels()[0], ['speed', 'in_2'])
        w.hide()

    def test_duplicate_numbers_show_marker(self):
        w, sub = two_input_subsystem()
        self.assertFalse(sub.ioWarning().isVisible())
        in2 = [b for b in io_blocks(sub.sceneSubs) if b.name == 'in_2'][0]
        in2.ioport = 1
        h.app.processEvents()
        self.assertTrue(sub.ioWarning().isVisible())
        in2.ioport = 2
        h.app.processEvents()
        self.assertFalse(sub.ioWarning().isVisible())
        w.hide()

    def test_nested_subsystem_updates_parent(self):
        w = cc.build_nested()
        h.app.processEvents()
        outer = subsystems(w.scene)[0]
        inner = subsystems(outer.sceneSubs)[0]
        self.assertEqual(inner.inp, 1)
        drop(inner.sceneSubs, palette_block('In'), (-300, 200))
        h.app.processEvents()
        self.assertEqual(inner.inp, 2)
        self.assertEqual(len(inner.getPorts()[0]), 2)
        self.assertEqual(outer.inp, 1)
        w.hide()

    def test_codegen_unchanged_after_sync(self):
        for case in cc.BUILT:
            with self.subTest(case=case):
                w = cc.BUILT[case]()
                h.app.processEvents()
                self.assertEqual(cc.generate(w.scene), GOLD[case])
                w.hide()


def windows_of(scene):
    return [win for win in library().mainWins if win.scene is scene]


class TestSubsystemWindows(unittest.TestCase):
    """Top window with Outer -> Inner subsystems opened in their own windows."""

    def setUp(self):
        # a modal dialog would block the offscreen run: make it fail instead
        for cls, name in ((h.QFileDialog, 'getSaveFileName'), (h.QMessageBox, 'question'),
                          (h.QMessageBox, 'warning')):
            p = mock.patch.object(cls, name, side_effect=AssertionError('modal dialog: ' + name))
            p.start()
            self.addCleanup(p.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.top = cc.build_nested()
        self.top.library = library()
        library().mainWins.append(self.top)
        self.top.filename = 'topdgm'
        self.top.filePath = self.tmp.name
        self.top.modified = False
        self.outer = subsystems(self.top.scene)[0]
        self.inner = subsystems(self.outer.sceneSubs)[0]
        self.outer.openSubsystem()
        self.wo = windows_of(self.outer.sceneSubs)[0]
        self.inner.openSubsystem()
        self.wi = windows_of(self.inner.sceneSubs)[0]

    def tearDown(self):
        for win in list(library().mainWins):
            win.modified = False
            win.hide()
            if win in library().mainWins:
                library().mainWins.remove(win)
        self.tmp.cleanup()

    def test_top_window(self):
        self.assertIs(self.wi.topWindow(), self.top)
        self.assertIs(self.wo.topWindow(), self.top)
        self.assertIs(self.top.topWindow(), self.top)

    def test_save_in_nested_window_saves_top_file(self):
        self.top.modified = True
        self.wi.saveFile()
        self.assertEqual(os.listdir(self.tmp.name), ['topdgm.dgm'])
        self.assertFalse(self.top.modified)
        with open(os.path.join(self.tmp.name, 'topdgm.dgm')) as f:
            d = json.load(f)
        self.assertEqual(len(d['subsystems']), 1)

    def test_save_as_delegates(self):
        with mock.patch.object(self.top, 'saveFileAs') as spy:
            self.wi.saveFileAs()
        spy.assert_called_once_with()

    def test_edit_in_sub_window_marks_top_modified(self):
        self.wi.scene.DgmToUndo()
        self.assertTrue(self.top.modified)

    def test_open_twice_gives_one_window(self):
        self.outer.openSubsystem()
        self.inner.openSubsystem()
        self.assertEqual(len(windows_of(self.outer.sceneSubs)), 1)
        self.assertEqual(len(windows_of(self.inner.sceneSubs)), 1)

    def test_parent_undo_closes_sub_windows(self):
        self.top.scene.DgmToUndo()
        self.top.undoAct()
        self.assertEqual(windows_of(self.outer.sceneSubs), [])
        self.assertEqual(windows_of(self.inner.sceneSubs), [])
        self.assertFalse(self.wo.isVisible())
        self.assertFalse(self.wi.isVisible())

    def test_undo_in_outer_window_closes_inner_only(self):
        self.wo.scene.DgmToUndo()
        self.wo.undoAct()
        self.assertEqual(windows_of(self.inner.sceneSubs), [])
        self.assertIn(self.wo, library().mainWins)

    def test_scene_undo_closes_sub_windows(self):
        # Editor.P09 (Esc / right click while drawing a wire) calls undoDgm directly
        self.top.scene.DgmToUndo()
        self.top.scene.undoDgm()
        self.assertEqual(windows_of(self.outer.sceneSubs), [])
        self.assertEqual(windows_of(self.inner.sceneSubs), [])

    def test_deleting_subsystem_closes_its_windows(self):
        self.top.scene.item = self.outer
        self.top.editor.deleteBlock()
        self.assertEqual(windows_of(self.outer.sceneSubs), [])
        self.assertEqual(windows_of(self.inner.sceneSubs), [])
        self.assertIn(self.top, library().mainWins)

    def test_deleting_selected_subsystem_closes_its_windows(self):
        self.top.scene.clearSelection()
        self.outer.setSelected(True)
        self.top.editor.deleteSelected()
        self.assertEqual(windows_of(self.outer.sceneSubs), [])
        self.assertEqual(windows_of(self.inner.sceneSubs), [])

    def test_parent_close_closes_sub_windows(self):
        self.top.modified = False
        self.top.close()
        self.assertEqual(windows_of(self.outer.sceneSubs), [])
        self.assertEqual(windows_of(self.inner.sceneSubs), [])

    def test_codegen_from_sub_window_runs_on_top(self):
        with mock.patch.object(self.top.scene, 'codegen', return_value=True) as spy, \
                mock.patch.object(self.wi.scene, 'codegen', return_value=True) as sub_spy:
            self.wi.codegenAct()
        spy.assert_called_once_with(True)
        sub_spy.assert_not_called()

    def test_settings_from_sub_window_act_on_top(self):
        for act, target in (('runAct', 'simrun'), ('setcodegenAct', 'codegenDlg'),
                            ('setSHVAct', 'SHVSetDlg'), ('setupdimgAct', 'updimgDlg')):
            with self.subTest(act=act):
                with mock.patch.object(self.top.scene, target) as spy, \
                        mock.patch.object(self.wi.scene, target) as sub_spy:
                    getattr(self.wi, act)()
                spy.assert_called_once_with()
                sub_spy.assert_not_called()


class TestExportInsert(unittest.TestCase):
    def setUp(self):
        import supsisim.editor as ed
        self.ed = ed
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, 'motor.dgm')
        p = mock.patch.object(h.QMessageBox, 'warning', side_effect=AssertionError('warning'))
        p.start()
        self.addCleanup(p.stop)
        self.wins = []

    def tearDown(self):
        for w in self.wins:
            w.modified = False
            w.hide()
        self.tmp.cleanup()

    def window(self, w):
        self.wins.append(w)
        return w

    def export(self):
        src = self.window(cc.build_subsys_to_subsys())
        sub = [b for b in subsystems(src.scene)
               if any(x.name == 'B' for x in sub_blocks(b))][0]
        src.scene.item = sub
        with mock.patch.object(self.ed.QFileDialog, 'getSaveFileName',
                               return_value=(self.path, '*.dgm')):
            src.editor.exportSubsystem()
        return src, sub

    def insert(self, target, pos=(0, 300)):
        target.scene.evpos = QPointF(*pos)
        with mock.patch.object(self.ed.QFileDialog, 'getOpenFileName',
                               return_value=(self.path, '*.dgm')):
            target.editor.insertFromFile()
        h.app.processEvents()

    def test_exported_file_opens_as_diagram(self):
        self.export()
        w = self.window(h.load_window(self.path))
        subs = subsystems(w.scene)
        self.assertEqual(len(subs), 1)
        self.assertEqual(sorted(b.name for b in sub_blocks(subs[0])), ['B', 'in_1', 'out_1'])

    def test_insert_is_independent_copy(self):
        src, sub = self.export()
        with open(self.path, 'rb') as f:
            file_bytes = f.read()
        target = self.window(h.make([h.blk('X', 0, 1, (-300, 0))]))
        target.scene.Ts = '0.05'
        target.scene.template = 'nuttx.tmf'
        n_undo = len(target.scene.undoList)
        self.insert(target)
        self.assertEqual(len(target.scene.undoList), n_undo + 1)
        self.assertEqual((target.scene.Ts, target.scene.template), ('0.05', 'nuttx.tmf'))
        copies = subsystems(target.scene)
        self.assertEqual(len(copies), 1)
        b = [x for x in sub_blocks(copies[0]) if x.name == 'B'][0]
        b.name = 'B_changed'
        self.assertIn('B', [x.name for x in sub_blocks(sub)])
        with open(self.path, 'rb') as f:
            self.assertEqual(f.read(), file_bytes)
        # undo removes the inserted copy
        target.undoAct()
        self.assertEqual(subsystems(target.scene), [])

    def test_inserted_codegen_equals_pasted(self):
        src, sub = self.export()
        t1 = self.window(h.make([]))
        self.insert(t1)
        src.scene.clearSelection()
        sub.setSelected(True)
        src.copyAct()
        t2 = self.window(h.make([]))
        t2.pasteAct()
        h.app.processEvents()
        out1, out2 = cc.generate(t1.scene), cc.generate(t2.scene)
        self.assertIsNotNone(out1)
        self.assertEqual(out1, out2)

    def test_inserted_io_numbers_kept_in_their_scene(self):
        self.export()
        target = self.window(h.make([]))
        self.insert(target)
        copy = subsystems(target.scene)[0]
        self.assertEqual(ios(copy.sceneSubs, 'in'), [(1, 'in_1')])
        self.assertEqual(copy.inp, 1)

    def test_export_write_error_warns(self):
        src = self.window(cc.build_subsys_to_subsys())
        src.scene.item = subsystems(src.scene)[0]
        bad = os.path.join(self.tmp.name, 'missing_dir', 'x.dgm')
        with mock.patch.object(self.ed.QFileDialog, 'getSaveFileName', return_value=(bad, '')), \
                mock.patch.object(h.QMessageBox, 'warning') as warn:
            src.editor.exportSubsystem()
        self.assertEqual(warn.call_count, 1)

    def test_menus(self):
        w = self.window(h.make([]))
        self.assertIn('Export subsystem...', [a.text() for a in w.editor.menuSubsBlk.actions()])
        self.assertIn('Insert from file...', [a.text() for a in w.editor.subMenuEditor.actions()])


def sub_blocks(sub):
    return [b for b in sub.sceneSubs.items() if isinstance(b, h.Block)]


if __name__ == '__main__':
    unittest.main()
