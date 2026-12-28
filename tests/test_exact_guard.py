"""Exact decisions must not depend on cache history or coordinate scaling."""
from fractions import Fraction as Q
import unittest

from solidrift import gate, guard

TETRA = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]]
FACES = [[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]]


class GuardTests(unittest.TestCase):
    def test_cache_keeps_boolean_and_integer_roles_separate(self):
        self.assertTrue(gate.check_exact(TETRA, FACES)['valid'])
        for bad in (False, 0.0, Q(0)):
            faces = [[bad, 2, 1], *FACES[1:]]
            self.assertFalse(gate.check_exact(TETRA, faces)['valid'])
        self.assertFalse(gate.check_exact([[False, 0, 0], *TETRA[1:]], FACES)['valid'])

    def test_caller_cannot_mutate_the_next_verdict(self):
        first = gate.check_exact(TETRA, FACES)
        first['valid'] = False
        first['components'][0]['faces'] = 9
        self.assertEqual(gate.check_exact(TETRA, FACES), guard.check_exact(TETRA, FACES))

    def test_binary_and_mixed_denominators_have_exact_volume(self):
        for scale in ((0.1, 0.2, 1e-15), (Q(1, 3), Q(1, 5), Q(1, 7))):
            with self.subTest(scale=scale):
                vertices = [[x*s for x, s in zip(v, scale)] for v in TETRA]
                result = guard.check_exact(vertices, FACES)
                self.assertTrue(result['valid'])
                expected = Q(scale[0]) * Q(scale[1]) * Q(scale[2]) / 6
                self.assertEqual(Q(result['volume_exact']), expected)

    def test_fractional_crossing_point_and_touching_bounds(self):
        # At z=0 the slanted edge crosses at (1/3, 0, 0).
        vertices = [[0, 0, 0], [1, 0, 0], [0, 0.5, 0],
                    [0, 0, -1], [1, 0, 2], [0, -1, -1]]
        pair = [[0, 1, 2], [3, 4, 5]]
        result = guard.check_exact(vertices, pair)
        self.assertEqual(result['intersections'], [
            {'pair': [0, 1], 'kind': 'transverse', 'point': [['1/3', '0', '0']]}])
        vertices[4][1] = -1e-32
        self.assertEqual(guard.check_exact(vertices, pair)['intersections'], [])

    def test_coplanar_shared_edge_does_not_hide_overlap(self):
        vertices = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0.25, 0.25, 0]]
        faces = [[0, 1, 2], [1, 0, 3]]
        overlap = guard.check_exact(vertices, faces)
        self.assertEqual(overlap['prohibited_pairs'], [[0, 1]])
        self.assertEqual(overlap['intersections'][0]['point'], [['1/4', '1/4', '0']])
        vertices[3][2] = 1e-32
        self.assertEqual(guard.check_exact(vertices, faces)['prohibited_pairs'], [])

    def test_sweep_matches_closed_boxes(self):
        import random
        rng = random.Random(2917)
        boxes = [[sorted(rng.choices(range(-4, 4), k=2)) for _ in range(3)]
                 for _ in range(75)]
        wanted = [(i, j) for i in range(len(boxes)) for j in range(i+1, len(boxes))
                  if all(hi >= a and b >= lo for (lo, hi), (a, b) in zip(boxes[i], boxes[j]))]
        self.assertEqual(sorted(guard._box_pairs(boxes)), wanted)

    def test_contact_cache_must_distinguish_shared_indices(self):
        v = TETRA
        f = FACES[:2]
        gate.clear_cache()
        self.assertFalse(guard.inspect(v, f)['intersections'])
        self.assertTrue(guard.inspect(v+[v[0]], [f[0], [4,1,3]])['intersections'])
        self.assertFalse(guard.inspect(v, f)['intersections'])
        self.assertGreater(guard._contact.cache_info().hits, 0)
        gate.clear_cache()
        self.assertEqual(guard._contact.cache_info().currsize, 0)
