import unittest

from solidrift.shrink import Mesh
from solidrift.defects import canopy
from tools.issue1744 import inspect, part, components


def tetra(offset, scale):
    return Mesh(tuple(tuple(offset+scale*x for x in v) for v in
                      ((0,0,0), (1,0,0), (0,1,0), (0,0,1))),
                ((0,2,1), (0,1,3), (1,2,3), (0,3,2)))


def join(a, b):
    return Mesh(a.vertices+b.vertices,
                a.faces+tuple(tuple(k+len(a.vertices) for k in face) for face in b.faces))


class AttachmentTests(unittest.TestCase):
    def test_disjoint_only(self):
        a = tetra(0, 10)
        b = tetra(20, 1)
        for bad in (tetra(1, 1), tetra(0, -1), tetra(2, 10)):
            self.assertFalse(inspect(join(a, bad))['valid'])
        pair = join(a, b)
        self.assertTrue(inspect(pair)['valid'])
        self.assertEqual([part(pair, group) for group in components(pair)], [a, b])
        self.assertFalse(inspect(Mesh(pair.vertices, pair.faces[:-1]))['valid'])
        self.assertTrue(inspect(canopy())['valid'])
