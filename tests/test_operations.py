"""Exercise the two extra native operation contracts using the stored controls."""
import json
from pathlib import Path
from unittest import TestCase

from solidrift.io import parse_obj
from paper.tables import tables
from solidrift.operations import cpp, retained, healthy
from solidrift.shrink import Mesh, digest, transform
from tools.check_witness import certificate


class TestOperations(TestCase):
    def test_examples(self):
        root = Path(__file__).resolve().parents[1]
        for name, file in [('warp','warp-2-10.json'),('hull','hull-3-14.json')]:
            path = root/'examples'/name
            data = json.loads((path/'trace.json').read_bytes())
            record = json.loads((root/'benchmarks/results/barrel'/file).read_bytes())
            original, _ = parse_obj((path/'input.obj').read_bytes(), binary64=True)
            state = Mesh.read(original),
            self.assertEqual(data['source'], digest(state))
            self.assertEqual(data['source'], record['source'])
            self.assertTrue(retained(name, state[0], record['affected']))
            self.assertTrue(healthy(name, state[0], record['control']))
            if name == 'hull':
                self.assertFalse(retained('hull-deficit', state[0], record['affected']))
            for step in data['steps']:
                state = transform(state, step['edits'])
                self.assertEqual(digest(state), step['sha256'])
                self.assertIsNotNone(certificate((state[0].vertices, state[0].faces)))
            row, = [r for r in record['runs'] if r['method'] == 'spread']
            self.assertEqual(row['final'], digest(state))
            self.assertTrue(retained(name, state[0], row['affected']))
            self.assertFalse(retained(name, state[0], row['control']))
            self.assertTrue(healthy(name, state[0], row['control']))
            self.assertEqual((path/'regression.cpp').read_text(), cpp(state[0], data['signature']))
            self.assertTrue(data['audit']['minimal'])
            self.assertEqual(sum(data['audit']['checked'].values()), 3*len(state[0].faces))

    def test_recorded_comparators(self):
        root = Path(__file__).resolve().parents[1]/'examples/omission'
        observations = json.loads((root/'controls.json').read_text())['observations']
        self.assertEqual([item['step'] for item in observations], list(range(29)))
        for state in observations:
            self.assertGreater(state['transverse'], 0)
            solvers = state['solvers']
            self.assertEqual(solvers['FLOAT'][1:], [0, False])
            self.assertEqual(solvers['EXACT'][1:], [1, False])
            self.assertEqual(solvers['MANIFOLD'][1:], [1, True])

    def test_paper_tables_match_unrounded_data(self):
        root = Path(__file__).resolve().parents[1]/'paper'
        for filename, expected in tables():
            self.assertEqual((root/filename).read_text(), expected)
