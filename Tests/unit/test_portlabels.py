"""Qt-free tests of port label texts (supsisim.portlabels)."""

import glob
import json
import os
import tempfile
import unittest

from supsisim import dgmformat, portlabels
from supsisim.portlabels import block_labels, labels, subsystem_labels


class TestLabels(unittest.TestCase):
    def test_single_port_has_no_labels(self):
        self.assertIsNone(labels(1, None))
        self.assertIsNone(labels(0, ['a']))

    def test_numbers_by_default(self):
        self.assertEqual(labels(2, None), ['1', '2'])

    def test_names_used_when_count_matches(self):
        self.assertEqual(labels(2, ['a', 'b']), ['a', 'b'])

    def test_numbers_when_count_differs(self):
        self.assertEqual(labels(3, ['a', 'b']), ['1', '2', '3'])


class TestBlockLabels(unittest.TestCase):
    def test_park_forward(self):
        self.assertEqual(block_labels('park_forwardBlk', 'FORWARD_PARK', 3, 2),
                         (['α', 'β', 'θ'], ['d', 'q']))

    def test_sum_numbers_inputs_only(self):
        self.assertEqual(block_labels('sumBlk|Gains: [1,1]:double', 'SUM', 2, 1),
                         (['1', '2'], None))

    def test_ports_changed_by_parameters(self):
        self.assertEqual(block_labels('sumBlk', 'SUM', 3, 1),
                         (['1', '2', '3'], None))

    def test_unknown_single_port_block(self):
        self.assertEqual(block_labels('unknownBlk', 'X', 1, 1), (None, None))

    def test_library_names_have_right_length(self):
        for fn in glob.glob(os.path.join(dgmformat.library_dirs()[0], '**', '*.xblk'),
                            recursive=True):
            with open(fn, encoding='utf-8') as f:
                d = json.load(f)
            for key, n in (('inNames', d['ip']), ('outNames', d['op'])):
                if key in d:
                    self.assertEqual(len(d[key]), n, fn)


class TestMalformedLibrary(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        blk = {'lib': 'x', 'name': 'Bad', 'ip': 2, 'op': 2, 'stin': 0, 'stout': 0,
               'icon': 'BAD', 'params': 'badBlk', 'help': '',
               'inNames': 'ab', 'outNames': ['y', 3]}
        with open(os.path.join(self.tmp.name, 'Bad.xblk'), 'w') as f:
            json.dump(blk, f)
        with open(os.path.join(self.tmp.name, 'Broken.xblk'), 'w') as f:
            f.write('{not json')
        weird = dict(blk, icon=['not', 'a', 'string'], inNames=['a', 'b'])
        with open(os.path.join(self.tmp.name, 'Weird.xblk'), 'w') as f:
            json.dump(weird, f)
        self.orig = dgmformat.library_dirs
        dgmformat.library_dirs = lambda: [self.tmp.name]
        portlabels._cache = None

    def tearDown(self):
        dgmformat.library_dirs = self.orig
        portlabels._cache = None
        self.tmp.cleanup()

    def test_unhashable_icon_is_skipped(self):
        self.assertEqual(block_labels('badBlk', 'X', 2, 1), (['1', '2'], None))

    def test_bad_names_fall_back_to_numbers(self):
        self.assertEqual(block_labels('badBlk', 'BAD', 2, 2),
                         (['1', '2'], ['1', '2']))


class TestSubsystemLabels(unittest.TestCase):
    def test_io_names(self):
        self.assertEqual(subsystem_labels(['in_1', 'in_2'], 'in_', 2), ['in_1', 'in_2'])

    def test_unparsable_io_name_gives_number(self):
        self.assertEqual(subsystem_labels(['in_', 'in_2'], 'in_', 2), ['1', 'in_2'])

    def test_single_port(self):
        self.assertIsNone(subsystem_labels([], 'out_', 1))


if __name__ == '__main__':
    unittest.main()
