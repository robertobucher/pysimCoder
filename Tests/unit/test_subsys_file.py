"""Qt-free tests of subsystem export / insert dicts (supsisim.subsys_file)."""

import copy
import unittest

from supsisim import dgmformat
from supsisim.const import DGM_FORMAT_VERSION
from supsisim.subsys_file import export_dict, insert_dict


def subsystem():
    blk = {'name': 'Motor', 'inp': 1, 'outp': 1, 'inset': False, 'outset': False,
           'icon': 'SUBSYSTEM', 'params': 'SubsystemBlk', 'help': '', 'dims': [80, 60],
           'flip': False, 'pos': [100.0, 50.0]}
    io = {'name': 'in_1', 'inp': 0, 'outp': 1, 'inset': False, 'outset': False,
          'icon': 'IO', 'params': 'IOBlk', 'help': '', 'dims': [80, 60],
          'flip': False, 'pos': [0.0, 0.0], 'ioport': 1}
    return {'block': blk, 'subitems': {'blocks': [io], 'connections': [], 'subsystems': []}}


class TestExport(unittest.TestCase):
    def test_current_format_with_default_settings(self):
        d = export_dict(subsystem())
        self.assertEqual(dgmformat.get_format(d), DGM_FORMAT_VERSION)
        self.assertEqual(d['simulate'], dgmformat.SIMULATE_DEFAULTS)
        self.assertEqual(d['blocks'], [])
        self.assertEqual(d['connections'], [])
        self.assertEqual(d['subsystems'], [subsystem()])
        # loads as a current diagram, nothing to upgrade
        self.assertEqual(dgmformat.upgrade(d)[1], [])

    def test_input_not_shared(self):
        s = subsystem()
        d = export_dict(s)
        d['subsystems'][0]['block']['name'] = 'X'
        self.assertEqual(s['block']['name'], 'Motor')


class TestInsert(unittest.TestCase):
    def test_settings_stripped(self):
        d = export_dict(subsystem())
        d['SHV'] = {'used': True}
        d['updimg'] = {'method': 'openocd'}
        ins = insert_dict(d)
        for key in ('simulate', 'SHV', 'updimg', 'init'):
            self.assertNotIn(key, ins)
        self.assertEqual(ins['subsystems'], [subsystem()])
        self.assertEqual(ins['blocks'], [])
        self.assertEqual(ins['connections'], [])

    def test_missing_lists_default_empty(self):
        self.assertEqual(insert_dict({'init': {'format': DGM_FORMAT_VERSION}}),
                         {'blocks': [], 'connections': [], 'subsystems': []})

    def test_input_not_modified(self):
        d = export_dict(subsystem())
        before = copy.deepcopy(d)
        insert_dict(d)
        self.assertEqual(d, before)


if __name__ == '__main__':
    unittest.main()
