"""Check archived alternatives, distinct point observations and face-count bounds."""
from fractions import Fraction as Q
import ast
import json
from pathlib import Path
import unittest

from solidrift.defects import blender_case, membership, volume
from solidrift.operations import cpp, healthy, retained
from solidrift.regression import blender_script
from solidrift.shrink import Mesh, digest, size, transform
from tools.check_diagonal import det
from tools.check_witness import certificate, double_neighbors, neighbors

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'examples'


class Cases(unittest.TestCase):
    def test_joint_and_contractions(self):
        original, signature = blender_case()
        for name, n in [('compact', 10),('minimum', 8)]:
            path = DATA/'omission'/name
            data = json.loads((path/'trace.json').read_bytes())
            self.assertEqual(data['source'], digest(original))
            self.assertEqual(data['signature'], signature)
            state = original
            for step in data['steps']:
                state = transform(state, step['edits'])
                self.assertEqual(digest(state), step['sha256'])
                self.assertTrue(all(m.valid() for m in state))
                self.assertEqual([membership(m, signature['probe']) for m in state], [0,1])
            self.assertEqual(size(state), n)
            self.assertEqual([m.data() for m in state], data['witness'])
            self.assertEqual(blender_script(state, signature), (path/'regression.py').read_text())
            self.assertEqual((path/'LICENSE').read_bytes(), (ROOT/'solidrift/fixtures/LICENSE').read_bytes())
            pair = tuple((m.vertices,m.faces) for m in state)
            self.assertEqual([volume(m) for m in state], list(map(certificate, pair)))
            for moves, key in [(neighbors,'checked'),(double_neighbors,'pairs')]:
                candidates = [all(map(certificate, p)) for _, p in moves(pair)]
                audit = data['audit'][key]
                self.assertEqual(len(candidates),sum(audit.values()))
                self.assertEqual(candidates.count(False),audit['invalid'])
            controls = json.loads((path/'controls.json').read_bytes())['observations']
            self.assertEqual(len(controls),len(data['steps'])+1)
            for item in controls:
                self.assertEqual([item['solvers'][solver][1] for solver in
                                  ('FLOAT','EXACT','MANIFOLD')], [0,1,1])
                self.assertTrue(item['solvers']['MANIFOLD'][2])

    def test_tetrahedral_coordinates(self):
        path = DATA/'omission/minimum'
        data = json.loads((path/'trace.json').read_bytes())
        point = data['signature']['probe']
        definitions = {node.targets[0].id: ast.literal_eval(node.value)
                       for node in ast.parse((path/'extent.py').read_text()).body
                       if isinstance(node, ast.Assign)}
        for side, (key, face) in enumerate([('A','F'),('B','G')]):
            m = Mesh.read(data['witness'][side])
            self.assertEqual(m.vertices, tuple(definitions[key]))
            self.assertEqual(m.faces, tuple(definitions[face]))
            v = m.vertices
            weights = [det(*(point if k==i else v[k] for k in range(4)))/det(*v)
                       for i in range(4)]
            self.assertEqual(sum(weights), Q(1))
            self.assertEqual(min(weights)>0, bool(side))
            if side:
                self.assertGreater(min(weights), Q(27,1000))

    def test_total_matchings(self):
        pair = json.loads((DATA/'issue1744/compact.json').read_bytes())
        checked = json.loads((DATA/'issue1744/batches.json').read_bytes())
        self.assertTrue(checked['minimal'])
        self.assertEqual(sum(checked['all'].values()), 781070)
        for k,n in checked['all'].items():
            self.assertEqual(n, checked['invalid'][k]+checked['changed'].get(k,0))
        for k, field in [('1','checked'),('2','pairs')]:
            self.assertEqual(pair['audit'][field],
                             {s:checked[s][k] for s in ('invalid','changed')})
        earlier = json.loads((DATA/'issue1744/recipe.json').read_bytes())
        self.assertEqual(earlier['signature'], pair['signature'])
        self.assertEqual(earlier['source'], pair['source'])

    def test_mirror(self):
        from benchmarks.reflection import read
        root = DATA/'mirror'
        mesh = read((root/'input.obj').read_bytes())
        data = json.loads((root/'trace.json').read_bytes())
        record = json.loads((ROOT/'benchmarks/results/reflection/sphere32.json').read_bytes())
        self.assertEqual(data['source'], digest((mesh,)))
        self.assertEqual(data['source'], record['source'])
        self.assertTrue(retained('mirror',mesh,record['constructor']['affected']))
        self.assertTrue(healthy('mirror',mesh,record['constructor']['control']))
        final, = transform((mesh,), data['steps'][0]['edits'])
        self.assertEqual(digest((final,)),data['steps'][0]['sha256'])
        self.assertEqual(len(final.faces), 4)
        self.assertIsNotNone(certificate((final.vertices,final.faces)))
        self.assertEqual(cpp(final,data['signature']), (root/'regression.cpp').read_text())

    def test_legacy_trace_still_requires_the_exact_audit(self):
        from solidrift.shrink import replay
        original, signature = blender_case()
        path = DATA/'omission/trace.json'
        data = json.loads(path.read_text())
        self.assertNotIn('counts', data)
        expected = {data['source']} | {s['sha256'] for s in data['steps']}
        # Offline test of the old container. Native CI repeats the real solver.
        known = lambda pair: digest(pair) in expected
        self.assertTrue(replay(original, data, signature, known)['minimal'])
        data['audit']['checked']['invalid'] += 1
        with self.assertRaisesRegex(ValueError, 'audit mismatch'):
            replay(original, data, signature, known)
