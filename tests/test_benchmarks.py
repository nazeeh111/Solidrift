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

    def test_entire_release_and_faults(self):
        import copy
        from benchmarks.models import METHODS
        from benchmarks.validate import all_panels, case
        root = Path(__file__).resolve().parents[1]/'benchmarks/results'
        self.assertEqual(all_panels(root), 195)
        source = json.loads(next((root/'models/runs').glob('*.json')).read_bytes())
        for mutation in ('duplicate', 'drift', 'budget', 'missing', 'observation', 'path'):
            d = copy.deepcopy(source)
            row = d['runs'][0]
            if mutation == 'duplicate':
                d['runs'][1] = row
            elif mutation == 'drift':
                row['affected'][3] = 0
            elif mutation == 'budget':
                d['max_trials'] = 50
            elif mutation == 'missing':
                d['runs'].pop()
            elif mutation == 'observation':
                d['control'][3] = 1
            elif mutation == 'path':
                row['path'] = []
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                case(d, METHODS, 300, external=True)

    def test_cpu_and_transfers(self):
        from benchmarks.validate import reflection, development
        from benchmarks.costs import summarize as timing
        from benchmarks.compare import compare
        root = Path(__file__).resolve().parents[1]/'benchmarks/results'
        self.assertEqual(reflection(root/'reflection'), 72)
        self.assertEqual(sum(len(x) for x in development(root/'development').values()), 14)
        with redirect_stdout(StringIO()):
            for folder in ('cpu','cpu-prior'):
                for panel, n in [('barrel',8),('models',3)]:
                    stats = timing(root/folder,panel)
                    self.assertEqual(len(stats),24)
                    self.assertTrue(all(len(group) == n for group in stats.values()))
        self.assertEqual(compare(root,root),195)
        self.assertEqual(compare(root/'reflection',root/'reflection',mirror=True),72)
