"""
Checks of the block library lists (resources/blocks/blocks).

Run from the repository root:
    python -m unittest discover -s Tests/unit -v
"""

import json
import os
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
BLOCKS = os.path.join(ROOT, 'resources', 'blocks', 'blocks')


class CommonBlocksTests(unittest.TestCase):
    def entries(self):
        with open(os.path.join(BLOCKS, 'common.blks'), encoding='utf-8') as f:
            return [l.rstrip() for l in f if l.strip()]

    def test_removed_stream_blocks_not_listed(self):
        for e in ('output/streamPlot.xblk', 'output/streamLed.xblk'):
            self.assertNotIn(e, self.entries())

    def test_scope_sim_is_common_and_loads(self):
        self.assertIn('output/ScopeSim.xblk', self.entries())
        with open(os.path.join(BLOCKS, 'output', 'ScopeSim.xblk'),
                  encoding='utf-8') as f:
            json.load(f)


if __name__ == '__main__':
    unittest.main()
