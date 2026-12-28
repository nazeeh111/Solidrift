"""Verify completeness, score inputs, and comparison accounting."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import unittest

from benchmarks.summary import summarize
from benchmarks.run import ddmin
from solidrift.shrink import search, replay, audit, with_spread, size
from solidrift.defects import canopy


class Panels(unittest.TestCase):
    def test_panels(self):
        root = Path(__file__).resolve().parents[1]/'benchmarks/results'
        for name, files, methods, matches in [('initial',6,5,6), ('skew',6,7,3),
                                              ('ripple',8,7,8), ('barrel',8,8,8)]:
            folder = root/name
            rows = list(folder.glob('*.json'))
            self.assertEqual(len(rows), files)
            with redirect_stdout(StringIO()):
                scores = summarize(folder)
            self.assertEqual(len(scores), methods)
            for runs in scores.values():
                self.assertEqual(len(runs), matches)
            for path in rows:
                data = json.loads(path.read_bytes())
                if data['runs']:
                    self.assertEqual({x['method'] for x in data['runs']}, set(scores))
                    self.assertEqual(data['initial'], 2*data['rings']*data['sectors'])
            if name == 'barrel':
                self.assertEqual(sum(x[1] for x in scores['spread']), 40)
                self.assertAlmostEqual(sum(x[0] for x in scores['spread'])/matches,
                                       .10399, places=5)

    def test_partitions(self):
        groups = list(ddmin(list(range(8))))
        self.assertIn([0, 1, 2, 3], groups)
        self.assertIn([0, 1, 2, 3, 6, 7], groups)
        self.assertIn([6], groups)

    def test_spread_replay(self):
        start = (canopy(1),)
        end, trace = search(start, {}, lambda _: True, generate=with_spread)
        self.assertEqual(size(end), 4)
        trace['audit'] = audit(end, lambda _: True)
        self.assertTrue(replay(start, trace, {}, lambda _: True)['minimal'])
