"""Check correspondence, input bounds and the adapted counter schedule."""
import unittest
from benchmarks.reflection import read, torus
from benchmarks.counter import counter_order, block_size
from solidrift.io import InputError, parse_obj
from solidrift.defects import canopy, volume
from solidrift.operations import retained, healthy, cpp
from solidrift.roundtrip import obj
from solidrift.shrink import size, contract, edges, length, matching
from tools.check_witness import certificate


class Reflection(unittest.TestCase):
    def test_geometry(self):
        mesh = torus()
        self.assertEqual((len(mesh.vertices), len(mesh.faces)), (77, 154))
        self.assertTrue(mesh.valid())
        self.assertEqual(mesh, read(obj(mesh, b'')))
        self.assertEqual(volume(mesh), certificate((mesh.vertices, mesh.faces)))

    def test_unchanged_other_input_limits(self):
        v = b'v 0 0 0\n'*258
        with self.assertRaisesRegex(InputError, '256 vertices'):
            parse_obj(v+b'f 1 2 3\n')
        self.assertEqual(len(read(v+b'f 1 2 3\n').vertices), 258)
        with self.assertRaisesRegex(InputError, '258 vertices'):
            read(v+b'v 1 1 1\nf 1 2 3\n')
        with self.assertRaisesRegex(InputError, '512 triangles'):
            read(v+b'f 1 2 3\n'*513)

    def test_target_and_reference(self):
        m = canopy(0)
        prefix = [volume(m), 6, 5]
        self.assertTrue(retained('mirror', m, prefix+[15, 5, 14]))
        self.assertTrue(healthy('mirror', m, prefix+[5, 0, 0]))
        for stats in [[15, 0, 9], [5, 1, 1], [6, 2, 5], [5, 0, 1], [10, 2, 0]]:
            with self.subTest(stats=stats):
                self.assertFalse(retained('mirror', m, prefix+stats))
                self.assertFalse(healthy('mirror', m, prefix+stats))
        self.assertIn('result.conflicts', cpp(m, {'operation': 'mirror'}))

    def test_counter_order(self):
        self.assertEqual([block_size(i, 120) for i in range(5)], [9, 6, 3, 2, 1])
        state = (canopy(2),)
        driver = counter_order(lambda: state)
        first = next(driver)
        order = sorted(edges(state), key=lambda e: (length(state, e), e))
        self.assertEqual(first, contract(state, list(matching(order))[:9]))
        for iteration, candidate in enumerate(driver):
            self.assertLess(iteration, 300)
            if candidate and candidate[0].valid():
                self.assertLess(size(candidate), size(state))
                state = candidate
        self.assertEqual(size(state), 4)
