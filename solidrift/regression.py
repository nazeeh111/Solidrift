"""Reduce, export or independently rerun a native failure from its source."""
import argparse
import json
import math
from pathlib import Path
import subprocess

from .defects import (blender_case, blender_oracle, canopy, flip_signature,
                      ingest, manifold_oracle, volume)
from . import roundtrip
from .artifact import capture
from .io import MAX_INPUT_BYTES, atomic_json, parse_report, parse_obj, read_input
from .shrink import (Mesh, audit, proposals, search, size, verified_state,
                     with_spread, with_subsets)


def cpp(mesh, signature):
    def flat(rows):
        return ',\n      '.join(', '.join(map(str, row)) for row in rows)
    return f"""// MeshGL64 load regression. Return 0 for correct volume, 1 for drift, 2 for error.
// Targets the API with an explicit mesh.tolerance field.
#include <manifold/manifold.h>
#include <cmath>
#include <iomanip>
#include <iostream>

int main() {{
  manifold::MeshGL64 mesh;
  mesh.numProp = 3;
  mesh.tolerance = {signature['tolerance']};
  mesh.vertProperties = {{
      {flat(mesh.vertices)}}};
  mesh.triVerts = {{
      {flat(mesh.faces)}}};
  const manifold::Manifold solid(mesh);
  const double expected = {volume(mesh)!r};
  if (solid.Status() != manifold::Manifold::Error::NoError ||
      !std::isfinite(solid.Volume())) return 2;
  std::cout << std::setprecision(17) << solid.Volume() << " expected " << expected << '\\n';
  return std::abs(solid.Volume() - expected) <= {abs(signature['delta'])*1e-6!r} ? 0 : 1;
}}
"""


def blender_script(state, signature):
    # No package import or data file is needed in the exported script.
    return f"""# Run in a fresh Blender process with --background --factory-startup --python-exit-code 1.
# Derived from Manifold Offset3/4 when using the demo. Retain the fixture license.
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

operands = {[m.data() for m in state]!r}
point = Vector({signature['probe']!r})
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
"""


def configure(args):
    if args.family == 'roundtrip':
        if (len(args.inputs) != 2 or not args.engine or not args.control
                or args.tolerance is not None or args.probe):
            raise ValueError('roundtrip requires A.obj B.obj --engine OLD --control FIXED')
        raw = [capture(f, MAX_INPUT_BYTES) for f in args.inputs]
        return (*roundtrip.prepare(raw, args.engine, args.control), raw)
    if args.control:
        raise ValueError('--control is only for roundtrip')
    if args.family == 'blender':
        if args.engine or args.tolerance is not None:
            raise ValueError('Blender uses the installed bpy module')
        state, signature = blender_case()
        if args.inputs:
            if len(args.inputs) != 2 or args.probe is None:
                raise ValueError('provide two OBJ inputs and --probe X Y Z')
            state = tuple(Mesh.read(read_input(p)[1]) for p in args.inputs)
        if args.probe:
            if not all(math.isfinite(x) for x in args.probe):
                raise ValueError('nonfinite probe')
            signature['probe'] = args.probe
        return state, signature, blender_oracle(signature), None
    if not args.engine or args.probe or len(args.inputs) > 1:
        raise ValueError('Manifold requires --engine and zero or one OBJ file')
    tolerance = args.tolerance if args.tolerance is not None else .01
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError('expected finite nonnegative tolerance')
    mesh = canopy()
    if args.inputs:
        mesh = Mesh.read(parse_obj(capture(args.inputs[0], MAX_INPUT_BYTES), binary64=True)[0])
    if not mesh.valid():
        raise ValueError('invalid Manifold input')
    signature = flip_signature(mesh, ingest(args.engine, mesh, tolerance), tolerance)
    return (mesh,), signature, manifold_oracle(args.engine, signature), None


def arguments(parser):
    parser.add_argument('family', choices=['manifold', 'blender', 'roundtrip'])
    parser.add_argument('inputs', nargs='*')
    parser.add_argument('--engine', type=Path, help='trusted native executable for the affected build')
    parser.add_argument('--control', type=Path, help='reference roundtrip executable')
    parser.add_argument('--tolerance', type=float)
    parser.add_argument('--probe', type=float, nargs=3)
    parser.add_argument('--budget', type=int, help='candidate trials (30000 for roundtrip, 1500 otherwise)')
    hulls = parser.add_mutually_exclusive_group()
    hulls.add_argument('--allow-hulls', action='store_true',
                       help='try spread convex subsets before contractions')
    hulls.add_argument('--mixed-hulls', action='store_true',
                       help='try spread and fixed-seed sampled convex subsets')
    parser.add_argument('--out', type=Path, help='new directory for trace and native test')
    parser.add_argument('--replay', type=Path, help='check an existing trace or compact recipe')


def execute(parser, args):
    if not args.out and not args.replay:
        parser.error('provide --out NEW_DIRECTORY or --replay TRACE')
    if args.replay and args.budget is not None:
        parser.error('replay checks the saved path and does not run a new search')
    if args.budget is not None and args.budget < 1:
        parser.error('expected positive candidate budget')
    try:
        if args.out and (args.out.exists() or args.out.is_symlink()):
            raise ValueError('choose a new output directory')
        start, signature, oracle, raw = configure(args)
        generator = with_subsets if args.mixed_hulls else with_spread if args.allow_hulls else proposals
        if args.replay:
            report = parse_report(capture(args.replay))
            if report.get('allow_hulls', False) != (generator is not proposals):
                raise ValueError('permitted edits differ from the trace')
            state, result = verified_state(start, report, signature, oracle)
            if not args.out:
                print(json.dumps(result))
                return 0
        else:
            budget = args.budget or (30000 if args.family == 'roundtrip' else 1500)
            state, report = search(start, signature, oracle, budget, generator)
            report['audit'] = audit(state, oracle)
        files = {}
        if args.family == 'roundtrip':
            source, operands, measurements = roundtrip.export(
                state, raw, signature, args.engine, args.control)
            files.update({'A.obj': operands[0], 'B.obj': operands[1],
                          'regression.cpp': source.encode()})
            report['measurements'] = measurements
        elif args.family == 'manifold':
            files['regression.cpp'] = cpp(state[0], signature).encode()
        else:
            files['regression.py'] = blender_script(state, signature).encode()
            if not args.inputs:
                files['LICENSE'] = (Path(__file__).parent / 'fixtures' / 'LICENSE').read_bytes()
        args.out.mkdir()
        for name, content in files.items():
            with (args.out / name).open('xb') as handle:
                handle.write(content)
        atomic_json(args.out / 'trace.json', report)
        print(json.dumps(dict(before=size(start), after=size(state), trials=report['trials'],
                             audit=report['audit'])))
        return 0
    except ModuleNotFoundError as error:
        parser.error(f'missing module {error.name}. Blender reduction requires bpy.')
    except (KeyError, IndexError, TypeError) as error:
        parser.error(f'malformed trace or backend response ({error})')
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as error:
        parser.error(str(error))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    return execute(parser, parser.parse_args())


if __name__ == '__main__':
    raise SystemExit(main())
