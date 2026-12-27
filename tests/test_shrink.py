from copy import deepcopy
import json
from pathlib import Path
import unittest

from solidrift.defects import (blender_case, canopy, flip_signature, membership,
                               Mesh, volume)
from solidrift.shrink import audit, contract, edges, replay, search, size


class Contract(unittest.TestCase):
    def test_controls(self):
        state = (canopy(1),)
        self.assertIsNone(contract(state, [(0, 0, 1), (0, 1, 2)]))
        self.assertIsNone(contract(state, [(True, 0, 2)]))
        self.assertIsNone(contract(state, [(0, 1, 3)]))
        bad = Mesh(state[0].vertices, state[0].faces[:-1])
        with self.assertRaises(ValueError):
            search((bad,), {}, lambda _: self.fail('invalid input was queried'))
        with self.assertRaises(ValueError):
            search(state, {}, lambda _: False)
        with self.assertRaises(RuntimeError):
            search(state, {}, lambda _: (_ for _ in ()).throw(RuntimeError()))

    def test_minimality_and_replay(self):
        state = (canopy(1),)
        oracle = lambda x: size(x) >= 6
        self.assertFalse(audit(state, oracle)['minimal'])
        end, report = search(state, {}, oracle, budget=100)
        self.assertEqual(size(end), 6)
        report['audit'] = audit(end, oracle)
        self.assertEqual(sum(report['audit']['checked'].values()), len(list(edges(end))))
        self.assertTrue(replay(state, report, {}, oracle)['minimal'])
        for field in ('source', 'witness', 'audit', 'signature'):
            changed = deepcopy(report)
            changed[field] = None
            with self.assertRaises(ValueError):
                replay(state, changed, {}, oracle)
        report['steps'][0]['edits'][0][1] = -1
        with self.assertRaises(ValueError):
            replay(state, report, {}, oracle)

    def test_diagonal(self):
        mesh = canopy(0)
        with self.assertRaises(ValueError):
            flip_signature(mesh, (volume(mesh), mesh), .01)
        out = Mesh(mesh.vertices, ((0, 1, 3), (1, 2, 3), *mesh.faces[2:]))
        sig = flip_signature(mesh, (volume(out), out), .01)
        self.assertGreater(sig['delta'], 0)
        with self.assertRaises(ValueError):
            flip_signature(mesh, (volume(out) + .001, out), .01)

    def test_native_observations(self):
        state, sig = blender_case()
        path = Path(__file__).resolve().parents[1] / 'docs/presentation/case/report.json'
        outputs = json.loads(path.read_bytes())['baseline']['outputs']
        meshes = [*state, Mesh.read(outputs['FLOAT']), Mesh.read(outputs['MANIFOLD'])]
        self.assertEqual([membership(m, sig['probe']) for m in meshes], [0, 1, 0, 1])
        self.assertIsNone(membership(state[0], state[0].vertices[0]))

    def test_subsets_require_permission_and_replay(self):
        from solidrift.shrink import with_subsets, transform
        start = (canopy(1),)
        self.assertIsNone(transform(start, {'side': 0, 'hull': [0, 1, 2, 2]}))
        self.assertIsNone(transform(start, {'side': 1, 'hull': [0, 1, 2, 3]}))
        end, trace = search(start, {}, lambda _: True, generate=with_subsets)
        self.assertIsInstance(trace['steps'][0]['edits'], dict)
        self.assertEqual(size(end), 4)
        trace['audit'] = audit(end, lambda _: True)
        self.assertTrue(replay(start, trace, {}, lambda _: True)['minimal'])
        trace['allow_hulls'] = False
        with self.assertRaises(ValueError):
            replay(start, trace, {}, lambda _: True)

    def test_early_budget_is_not_minimality(self):
        state = (canopy(2),)
        end, trace = search(state, {}, lambda _: True, budget=1)
        self.assertEqual(trace['stop'], 'budget')
        self.assertFalse(audit(end, lambda _: True)['minimal'])

    def test_recorded_omission_path(self):
        from solidrift.shrink import digest
        path = Path(__file__).resolve().parents[1] / 'examples/omission/trace.json'
        trace = json.loads(path.read_bytes())
        state, sig = blender_case()
        self.assertEqual(trace['signature'], sig)
        self.assertEqual(trace['source'], digest(state))
        for step in trace['steps']:
            state = contract(state, step['edits'])
            self.assertEqual(digest(state), step['sha256'])
            self.assertEqual([membership(m, sig['probe']) for m in state], [0, 1])
        self.assertEqual([m.data() for m in state], trace['witness'])
