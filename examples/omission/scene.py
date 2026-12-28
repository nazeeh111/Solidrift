"""Create or independently reopen a minimal, script-free Boolean modifier scene.

blender -b --factory-startup -Y --python-exit-code 2 --python scene.py -- save omission.blend
blender -b --factory-startup -Y --python-exit-code 2 --python scene.py -- verify omission.blend
"""
from pathlib import Path
import runpy
import sys

import bpy  # Initializes bmesh and mathutils in the standalone Python wheel.
import bmesh
from mathutils import Vector


def geometry(obj):
    return (tuple(tuple(v.co) for v in obj.data.vertices),
            tuple(tuple(f.vertices) for f in obj.data.polygons))


def generate(operands, point):
    if bpy.data.filepath or not bpy.app.background:
        raise RuntimeError('run in a fresh background process')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objects = []
    for name, (v, f) in zip(('A', 'B'), operands):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(v, [], f)
        mesh.update()
        ob = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(ob)
        objects.append(ob)
    a, b = objects
    b.display_type = 'WIRE'
    b.show_in_front = True
    mod = a.modifiers.new('Union with B', 'BOOLEAN')
    mod.operation, mod.solver, mod.object = 'UNION', 'FLOAT', b
    bpy.context.scene.cursor.location = point
    bpy.context.scene.unit_settings.system = 'NONE'
    a.select_set(True)
    bpy.context.view_layer.objects.active = a
    pts = [Vector(p) for v, f in operands for p in v]
    center = sum(pts, Vector((0., 0., 0.)))/len(pts)
    extent = max((p-center).length for p in pts)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'PROPERTIES':
                area.spaces.active.context = 'MODIFIER'
            if area.type == 'VIEW_3D':
                view = area.spaces.active.region_3d
                view.view_location = center
                view.view_distance = 3.5*extent
                view.view_perspective = 'ORTHO'
                view.view_rotation = Vector((-1, 1.6, -.8)).to_track_quat('-Z', 'Y')
    bpy.context.view_layer.update()


def verify(test):
    if len(bpy.data.objects) != 2 or len(bpy.data.meshes) != 2 or bpy.data.texts:
        raise RuntimeError('unexpected scene data')
    a, b = (bpy.data.objects[key] for key in ('A', 'B'))
    if (geometry(a), geometry(b)) != test['operands']:
        raise RuntimeError('stored geometry changed')
    if any(not obj.matrix_world.is_identity for obj in (a, b)):
        raise RuntimeError('operands must be untransformed')
    mod, = a.modifiers
    if (mod.operation, mod.solver, mod.object) != ('UNION', 'FLOAT', b) or b.modifiers:
        raise RuntimeError('wrong modifier')
    point = tuple(bpy.context.scene.cursor.location)
    if point != tuple(test['point']):
        raise RuntimeError('probe changed')
    out = a.evaluated_get(bpy.context.evaluated_depsgraph_get())
    bm = bmesh.new()
    try:
        bm.from_mesh(out.data)
        bmesh.ops.triangulate(bm, faces=list(bm.faces))
        bm.verts.index_update()
        result = ([tuple(v.co) for v in bm.verts],
                  [tuple(v.index for v in f.verts) for f in bm.faces])
    finally:
        bm.free()
    measure = test['measure']
    (x, pa), (y, pb), (v, po) = [measure(m, point) for m in (geometry(a), geometry(b), result)]
    if not (pa == po == 0 and pb == 1 and 0 < v < .9*y and y >= 1.1*x > 0 and abs(v-x) <= 1e-5*y):
        raise RuntimeError(f'expected omission, got {x}, {y}, {v}, {pa}, {pb}, {po}')
    print('scene checked', bpy.app.version_string, bpy.app.build_hash, x, y, v)


def main(action, path, directory=None):
    if not bpy.app.background or bpy.data.filepath:
        raise RuntimeError('use factory startup in background mode')
    path = Path(path).absolute()
    if path.is_symlink():
        raise ValueError('use a regular .blend file')
    folder = Path(directory) if directory else Path(__file__).parent
    test = runpy.run_path(str(folder/'regression.py'))
    if action == 'save':
        if path.suffix != '.blend' or path.exists():
            raise ValueError('use a new .blend path')
        generate(test['operands'], test['point'])
        verify(test)
        bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)
    elif action == 'verify':
        bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
        verify(test)
    else:
        raise ValueError('choose save or verify')


if __name__ == '__main__':
    main(*sys.argv[sys.argv.index('--')+1:])
