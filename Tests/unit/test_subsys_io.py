"""Qt-free tests of subsystem In/Out numbering and validation (supsisim.subsys_io)."""

import unittest

from supsisim.subsys_io import (check_numbers, default_name, next_free, number_from_name,
                                port_names, renumbered_name, validate_tree)


class TestNumberFromName(unittest.TestCase):
    def test_parses_number_after_prefix(self):
        self.assertEqual(number_from_name('in_3', 'in_'), 3)
        self.assertEqual(number_from_name('out_12', 'out_'), 12)

    def test_unparsable(self):
        self.assertIsNone(number_from_name('in_', 'in_'))
        self.assertIsNone(number_from_name('foo', 'in_'))
        self.assertIsNone(number_from_name('in_x', 'in_'))
        self.assertIsNone(number_from_name('in_0', 'in_'))
        self.assertIsNone(number_from_name('out_1', 'in_'))


class TestNextFree(unittest.TestCase):
    def test_smallest_unused(self):
        self.assertEqual(next_free([]), 1)
        self.assertEqual(next_free([1, 2]), 3)
        self.assertEqual(next_free([2, 3]), 1)
        self.assertEqual(next_free([1, 3]), 2)


class TestCheckNumbers(unittest.TestCase):
    def test_fine(self):
        self.assertEqual(check_numbers([]), [])
        self.assertEqual(check_numbers([2, 1, 3]), [])

    def test_duplicate(self):
        msgs = check_numbers([1, 1])
        self.assertEqual(len(msgs), 1)
        self.assertIn('1', msgs[0])
        self.assertIn('twice', msgs[0])

    def test_gap(self):
        msgs = check_numbers([1, 3])
        self.assertEqual(len(msgs), 1)
        self.assertIn('2', msgs[0])
        self.assertIn('missing', msgs[0])


class TestNames(unittest.TestCase):
    def test_default_name(self):
        self.assertEqual(default_name('in', 3), 'In3')
        self.assertEqual(default_name('out', 1), 'Out1')

    def test_renumbered_default_names(self):
        self.assertEqual(renumbered_name('In1', 'in', 1, 3), 'In3')
        self.assertEqual(renumbered_name('in_1', 'in', 1, 2), 'in_2')
        self.assertEqual(renumbered_name('Out2', 'out', 2, 5), 'Out5')
        self.assertEqual(renumbered_name('out_2', 'out', 2, 5), 'out_5')

    def test_other_names_kept(self):
        self.assertIsNone(renumbered_name('speed', 'in', 1, 3))
        self.assertIsNone(renumbered_name('In2', 'in', 1, 3))
        self.assertIsNone(renumbered_name('Out1', 'in', 1, 3))


class TestPortNames(unittest.TestCase):
    def test_by_number(self):
        self.assertEqual(port_names([(2, 'b'), (1, 'a')], 2), ['a', 'b'])

    def test_missing_is_none(self):
        self.assertEqual(port_names([(1, 'a')], 3), ['a', None, None])


def sub(name, ins=(), outs=(), children=()):
    return {'name': name, 'in': list(ins), 'out': list(outs), 'children': list(children)}


class TestValidateTree(unittest.TestCase):
    def test_valid(self):
        tree = {'name': 'dgm', 'top_io': 0,
                'subsystems': [sub('S', [1, 2], [1], [sub('Inner', [1], [1])])]}
        self.assertEqual(validate_tree(tree), [])

    def test_io_at_top_level(self):
        msgs = validate_tree({'name': 'dgm', 'top_io': 2, 'subsystems': []})
        self.assertEqual(len(msgs), 1)
        self.assertIn('top level', msgs[0])

    def test_duplicate_and_gap_name_the_side(self):
        msgs = validate_tree({'name': 'dgm', 'top_io': 0,
                              'subsystems': [sub('S', [1, 1], [1, 3])]})
        self.assertEqual(len(msgs), 2)
        self.assertTrue(any('S: input 1' in m and 'twice' in m for m in msgs), msgs)
        self.assertTrue(any('S: output 2' in m and 'missing' in m for m in msgs), msgs)

    def test_nested_path(self):
        tree = {'name': 'dgm', 'top_io': 0,
                'subsystems': [sub('Subsystem', [1], [1],
                                   [sub('Inner', [1, 2, 2], [1])])]}
        msgs = validate_tree(tree)
        self.assertEqual(len(msgs), 1)
        self.assertIn('Subsystem/Inner', msgs[0])
        self.assertIn('input 2', msgs[0])
        self.assertIn('twice', msgs[0])

    def test_port_without_io_block(self):
        s = sub('S', [1], [])
        s['nin'], s['nout'] = 2, 1
        msgs = validate_tree({'name': 'dgm', 'top_io': 0, 'subsystems': [s]})
        self.assertEqual(len(msgs), 2, msgs)
        self.assertTrue(any('S: input 2' in m and 'no In block' in m for m in msgs), msgs)
        self.assertTrue(any('S: output 1' in m and 'no Out block' in m for m in msgs), msgs)


if __name__ == '__main__':
    unittest.main()
