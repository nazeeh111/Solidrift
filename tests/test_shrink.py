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
