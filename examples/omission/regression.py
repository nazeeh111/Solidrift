# Run in a fresh Blender process with --background --factory-startup --python-exit-code 1.
# Derived from Manifold Offset3/4 when using the demo. Retain the fixture license.
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

operands = [{'vertices': [[-32.5, 21.650634765625, -4.330127239227295], [-25.0, 34.641014099121094, -4.330127239227295], [-25.0, 30.310888290405273, -2.565320471603627e-07], [30.0, 21.650634765625, -2.565320471603627e-07], [25.0, 34.641014099121094, -4.330127239227295]], 'faces': [[0, 2, 1], [4, 0, 1], [3, 2, 0], [4, 3, 0], [4, 1, 2], [4, 2, 3]]}, {'vertices': [[-26.25, 28.14582633972168, -4.330126762390137], [-27.5, 30.310888290405273, -4.330126762390137], [-25.0, 25.980762481689453, 4.330127239227295], [-23.75, 28.14582633972168, 8.660253524780273], [-17.5, 47.63139724731445, 17.32050895690918], [26.25, 32.4759521484375, -4.330126762390137], [17.79161834716797, 46.70555877685547, 10.320219993591309]], 'faces': [[1, 0, 2], [4, 1, 2], [0, 5, 2], [1, 5, 0], [4, 5, 1], [2, 6, 3], [4, 2, 3], [3, 6, 4], [2, 5, 6], [4, 6, 5]]}]
point = Vector([0, 40, 10])
objects = []
for data in operands:
    mesh = bpy.data.meshes.new("operand")
    mesh.from_pydata(data["vertices"], [], data["faces"])
    mesh.update()
    obj = bpy.data.objects.new("operand", mesh)
    bpy.context.collection.objects.link(obj)
    objects.append(obj)


def measure(mesh):
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bmesh.ops.triangulate(bm, faces=list(bm.faces))
        near = BVHTree.FromBMesh(bm).find_nearest(point)
        if near[0] is None:
            raise RuntimeError("empty surface")
        return bm.calc_volume(signed=True), (point - near[0]).dot(near[1])
    finally:
        bm.free()


(a, da), (b, db) = [measure(obj.data) for obj in objects]
if not (0 < a and b >= 1.1 * a and da > 0 > db):
    raise RuntimeError("input control failed")
mod = objects[0].modifiers.new("union", "BOOLEAN")
mod.object, mod.operation, mod.solver = objects[1], "UNION", "FLOAT"
bpy.context.view_layer.update()
result = objects[0].evaluated_get(bpy.context.evaluated_depsgraph_get())
v, d = measure(result.data)
print(bpy.app.version_string, bpy.app.build_hash, a, b, v, d)
if 0 < v < .9*b and abs(v-a) <= 1e-5*b and d > 0:
    raise AssertionError("FLOAT dropped the second operand at the probe")
if v < b*(1-1e-5) or d >= 0:
    raise RuntimeError("unexpected union result")
