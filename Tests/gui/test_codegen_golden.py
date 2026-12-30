"""
The generated code (tmp.py) must stay byte-identical to the output of the
code before the subsystem rework (fixtures/codegen_golden.json, written by
make_codegen_golden.py), and the built subsystem cases must wire every input
to the intended source.

Run from the repository root:
    QT_QPA_PLATFORM=offscreen python -m unittest discover -s Tests/gui -v
"""

import json
import os
import sys
import unittest

try:
    import PyQt6  # noqa: F401
except ImportError:  # pragma: no cover
    raise unittest.SkipTest('PyQt6 not available')

sys.path.insert(0, os.path.dirname(__file__))
import codegen_cases as cc  # noqa: E402

GOLDEN = os.path.join(os.path.dirname(__file__), 'fixtures', 'codegen_golden.json')


class TestCodegenGolden(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(GOLDEN, encoding='utf-8') as f:
            cls.golden = json.load(f)

    def test_identical(self):
        self.assertEqual(sorted(self.golden), sorted(cc.CASES))
        for name, build in sorted(cc.CASES.items()):
            with self.subTest(case=name):
                w = build()
                try:
                    self.assertIsNotNone(self.golden[name], name)
                    self.assertEqual(cc.generate(w.scene), self.golden[name])
                finally:
                    w.hide()

    def test_built_cases_wired_to_intended_sources(self):
        for name in cc.BUILT:
            with self.subTest(case=name):
                self.assertEqual(cc.wiring_errors(name, self.golden[name]), [])


if __name__ == '__main__':
    unittest.main()
