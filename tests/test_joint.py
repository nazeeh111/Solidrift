from copy import deepcopy
import unittest

from solidrift.defects import blender_case
from solidrift.joint import attempt, minimize
from solidrift.shrink import Mesh, audit, digest, replay, size, transform
from tools.check_witness import certificate


class Tetrahedra(unittest.TestCase):
    def test_joint_edits_preserve_shells_and_require_both_sides(self):
        state, _ = blender_case()
        ids = [[5, 12, 14, 8], [0, 1, 2, 39]]
        result = transform(state, {'joint': ids})
        self.assertEqual(size(result), 8)
        self.assertTrue(all(m.valid() and certificate((m.vertices, m.faces)) for m in result))
        for bad in [None, ids[:1], [ids[0], [1,1,1,1]], [ids[0], [0,1,2,3,4]], [False, ids[1]]]:
            self.assertIsNone(transform(state, {'joint': bad}))
        self.assertIsNone(transform(state, {'joint': ids, 'side': 0}))

    def test_neighborhood_budget(self):
        start, sig = blender_case()
        from pathlib import Path
        import json
        short = json.loads((Path(__file__).parents[1]/'examples/omission/compact/trace.json').read_bytes())
        seed = tuple(map(Mesh.read, short['witness']))
        expected = transform(start, {'joint': [[5,12,14,8],[0,1,2,39]]})
        target = lambda pair: pair == expected
        answer, counts = attempt(start, seed, sig['probe'], target, 30000)
        self.assertEqual(answer[0], expected)
        used = sum(counts.values())
        before, counts = attempt(start, seed, sig['probe'], target, used-1)
        self.assertIsNone(before)
        self.assertEqual(sum(counts.values()), used-1)

    def test_no_disabled_or_conflicting_replay(self):
        from solidrift.defects import canopy
        start = (canopy(0), canopy(0))
        sig = {'family': 'float-union-omission-v1', 'probe': [0,40,10]}
        keep = lambda state: True
        result, record = minimize(start, sig, keep, 50, pairs=True)
        record['audit'] = audit(result, keep, pairs=True)
        self.assertTrue(replay(start, record, sig, keep, pairs=True, joint=True)['minimal'])
        with self.assertRaises(ValueError):
            replay(start, record, sig, keep, pairs=True)
        for mutate in ('pilot','trials','retained'):
            bad = deepcopy(record)
            if mutate == 'pilot':
                bad['pilot']['source'] = digest(result)
            else:
                bad['joint_counts'][mutate] = 999
            with self.assertRaises(ValueError):
                replay(start, bad, sig, keep, pairs=True, joint=True)
