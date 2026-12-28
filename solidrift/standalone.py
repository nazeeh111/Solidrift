"""Standalone Blender union observation. Uses bpy only inside union()."""
from fractions import Fraction
import math


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x-y for x, y in zip(a, b))


def cross(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def measure(mesh, probe):
    """Count ray/plane intersections with integer edge half-space tests."""
    vertices, faces = mesh
    if not vertices or not faces:
        return None, None
    points = [*vertices, probe]
    scale = max(x.as_integer_ratio()[1] for p in points for x in p)
    positions = [tuple(int(Fraction(x)*scale) for x in p) for p in points]
    origin = positions.pop()
    base = positions[0]
    total = 0
    directions = ((31, 13, 7), (-11, 29, 5), (3, -17, 37))
    counts = [0] * len(directions)
    ambiguous = False
    for face in faces:
        a, b, c = [positions[i] for i in face]
        total += dot(sub(a, base), cross(sub(b, base), sub(c, base)))
        n = cross(sub(b, a), sub(c, a))
        if not any(n):
            continue
        distance = dot(sub(a, origin), n)
        for i, direction in enumerate(directions):
            denom = dot(direction, n)
            if not denom:
                if not distance:
                    ambiguous = True
                continue
            if distance*denom < 0:
                continue
            # Test each directed edge at the ray-plane intersection, without
            # dividing by the signed denominator.
            values = []
            for p, q in ((a, b), (b, c), (c, a)):
                offset = [denom*(x-y)+distance*d for x, y, d in zip(origin, p, direction)]
                values.append(dot(n, cross(sub(q, p), offset))*denom)
            if min(values) >= 0:
                if not distance or min(values) == 0:
                    ambiguous = True
                counts[i] += 1
    parity = {n % 2 for n in counts}
    inside = None if ambiguous or len(parity) != 1 else parity.pop()
    return float(Fraction(total, 6*scale**3)), inside


def union(pair):
    import bpy
    import bmesh
    objects, meshes = [], []
    try:
        for vertices, faces in pair:
            data = bpy.data.meshes.new('operand')
            meshes.append(data)
            data.from_pydata(vertices, [], faces)
            data.update()
            if ([tuple(v.co) for v in data.vertices] != list(map(tuple, vertices)) or
                    [tuple(f.vertices) for f in data.polygons] != list(map(tuple, faces))):
                raise RuntimeError('input changed on import')
            obj = bpy.data.objects.new('operand', data)
            objects.append(obj)
            bpy.context.collection.objects.link(obj)
        mod = objects[0].modifiers.new('union', 'BOOLEAN')
        mod.object, mod.operation, mod.solver = objects[1], 'UNION', 'FLOAT'
        bpy.context.view_layer.update()
        evaluated = objects[0].evaluated_get(bpy.context.evaluated_depsgraph_get())
        bm = bmesh.new()
        try:
            bm.from_mesh(evaluated.data)
            bmesh.ops.triangulate(bm, faces=list(bm.faces))
            bm.verts.index_update()
            return ([tuple(v.co) for v in bm.verts],
                    [tuple(v.index for v in face.verts) for face in bm.faces])
        finally:
            bm.free()
    finally:
        for obj in objects:
            bpy.data.objects.remove(obj, do_unlink=True)
        for mesh in meshes:
            if not mesh.users:
                bpy.data.meshes.remove(mesh)


def classify(pair, point):
    (a, pa), (b, pb) = [measure(m, point) for m in pair]
    if pa != 0 or pb != 1 or not (0 < a and b >= 1.1*a):
        return 'input control failed', (a, b)
    v, p = measure(union(pair), point)
    if v is None or not math.isfinite(v) or p is None:
        return 'empty or ambiguous output', (a, b, v)
    if 0 < v < .9*b and abs(v-a) <= 1e-5*b and p == 0:
        return 'omission', (a, b, v)
    if b*(1-1e-5) <= v <= (a+b)*(1+1e-5) and p == 1:
        return 'healthy', (a, b, v)
    return 'different outcome', (a, b, v)


def check(pair, point):
    import bpy
    verdict, values = classify(pair, point)
    print(bpy.app.version_string, bpy.app.build_hash, verdict, values)
    if verdict == 'omission':
        raise AssertionError('FLOAT dropped the second operand at the probe')
    if verdict != 'healthy':
        raise RuntimeError(verdict)
