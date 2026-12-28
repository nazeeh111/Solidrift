"""Direct bounding-box observation without triangulation or ray casting.

Run in a fresh background Blender process. Keep the accompanying Apache
license with these vertices derived from Manifold's Offset3 and Offset4.
"""
import bpy
import sys

A = [(-32.5, 21.650634765625, -4.330127239227295),
     (-25.0, 34.641014099121094, -4.330127239227295),
     (-23.75, 32.4759521484375, -2.565320471603627e-7),
     (-26.25, 28.145824432373047, -15.245190620422363)]
B = [(-26.25, 28.14582633972168, -4.330126762390137),
     (-27.5, 25.980762481689453, 0.0),
     (-27.5, 30.310888290405273, -4.330126762390137),
     (17.79161834716797, 46.70555877685547, 18.980472564697266)]
F = [(0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3)]
G = [(0, 1, 2), (0, 3, 1), (0, 2, 3), (1, 3, 2)]


def operand(name, points, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


if __name__ == '__main__':
    left, right = operand('A', A, F), operand('B', B, G)
    mod = left.modifiers.new('Union', 'BOOLEAN')
    mod.operation, mod.object = 'UNION', right
    print('extent build', bpy.app.version_string, bpy.app.build_hash)
    bounds = {}
    for solver in ('FLOAT', 'EXACT', 'MANIFOLD'):
        mod.solver = solver
        bpy.context.view_layer.update()
        result = left.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        points = [tuple(result.vertices[i].co) for f in result.polygons for i in f.vertices]
        if not points:
            raise RuntimeError('empty result')
        bounds[solver] = [(min(col), max(col)) for col in zip(*points)]
        print('extent', solver, len(result.polygons), bounds[solver])
    limits = [(min(col), max(col)) for col in zip(*(A+B))]
    if bounds['EXACT'] != limits or bounds['MANIFOLD'] != limits:
        raise RuntimeError('unexpected bounds on the comparison solvers')
    omitted = bounds['FLOAT'] == [(min(col), max(col)) for col in zip(*A)]
    if '--expect-omission' in sys.argv:
        if not omitted:
            raise RuntimeError('the recorded omission did not reproduce')
    elif omitted:
        raise AssertionError('FLOAT union stops at x = -23.75, excluding B at x = 0')
    elif bounds['FLOAT'] != limits:
        raise RuntimeError('other change in the union bounds')
