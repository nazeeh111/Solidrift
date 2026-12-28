"""Reduce, export or independently rerun a native failure from its source."""
import argparse
import json
import math
from pathlib import Path
import subprocess

from .defects import (blender_case, blender_oracle, canopy, flip_signature,
                      ingest, manifold_oracle, volume)
from . import operations, roundtrip
from .artifact import capture
from .io import MAX_INPUT_BYTES, atomic_json, parse_report, parse_obj, read_input
from .shrink import (Mesh, SINGLE, PAIRS, audit, proposals, search, size, verified_state,
                     with_spread, with_subsets)


def cpp(mesh, signature):
    def flat(rows):
        return ',\n      '.join(', '.join(map(str, row)) for row in rows)
    a, c, b, d = (mesh.vertices.index(tuple(p)) for p in signature['patch'])
    return f"""// MeshGL64 load regression. Exit 0 for stable volume, 1 for this defect, 2 otherwise.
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
  if (solid.Status() != manifold::Manifold::Error::NoError || solid.IsEmpty() ||
      !std::isfinite(solid.Volume())) return 2;
  std::cout << std::setprecision(17) << solid.Volume() << " expected " << expected << '\\n';
  constexpr double target = {signature['delta']!r};
  const double difference = solid.Volume() - expected;
  if (std::abs(difference) <= std::abs(target)*1e-6) return 0;
  if (std::abs(difference-target) > std::abs(target)*1e-6) return 2;
  const auto output = solid.GetMeshGL64();
  auto contains = [&](size_t i, size_t j, size_t k) {{
    for (size_t f = 0; f < output.triVerts.size(); f += 3) {{
      int matches = 0;
      for (size_t src : {{i, j, k}}) {{
        for (size_t v = 0; v < 3; ++v) {{
          const auto off = output.numProp*output.triVerts[f+v];
          bool same = true;
          for (int t = 0; t < 3; ++t)
            same &= mesh.vertProperties[src*3+t] == output.vertProperties[off+t];
          if (same) {{ ++matches; break; }}
        }}
      }}
      if (matches == 3) return true;
    }}
    return false;
  }};
  return !contains({a},{c},{b}) && !contains({a},{c},{d}) &&
          contains({b},{d},{a}) && contains({b},{d},{c}) ? 1 : 2;
}}
"""


def blender_script(state, signature):
    # Keep the package-free test body identical to the independent checker.
    body = Path(__file__).with_name('standalone.py').read_text(encoding='utf-8')
    data = tuple((m.vertices, m.faces) for m in state)
    return ("# blender --background --factory-startup --python-exit-code 1 --python regression.py\n"
            "# Keep the supplied license with derived geometry.\n" + body +
            f"\n\noperands = {data!r}\npoint = {signature['probe']!r}\n"
            "\nif __name__ == '__main__':\n    check(operands, point)\n")


def configure(args):
    if args.family in ('hull', 'warp', 'mirror'):
        if (len(args.inputs) != 1 or not args.engine or not args.control
                or args.tolerance is not None or args.probe):
            raise ValueError('provide one OBJ, --engine OLD and --control FIXED')
        raw = capture(args.inputs[0], MAX_INPUT_BYTES)
        limits = dict(max_vertices=258, max_faces=512) if args.family == 'mirror' else {}
        mesh = Mesh.read(parse_obj(raw, binary64=True, **limits)[0])
        return operations.prepare(mesh, args.family, args.engine, args.control)
    if args.family == 'roundtrip':
        if (len(args.inputs) != 2 or not args.engine or not args.control
                or args.tolerance is not None or args.probe):
            raise ValueError('roundtrip requires A.obj B.obj --engine OLD --control FIXED')
        raw = [capture(f, MAX_INPUT_BYTES) for f in args.inputs]
        return (*roundtrip.prepare(raw, args.engine, args.control), raw)
    if args.control:
        raise ValueError('--control requires roundtrip, hull, warp or mirror')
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
    parser.add_argument('family', choices=['manifold', 'blender', 'roundtrip', 'hull', 'warp', 'mirror'])
    parser.add_argument('inputs', nargs='*')
    parser.add_argument('--engine', type=Path, help='trusted native executable for the affected build')
    parser.add_argument('--control', type=Path, help='trusted native executable for the control build')
    parser.add_argument('--tolerance', type=float)
    parser.add_argument('--probe', type=float, nargs=3)
    parser.add_argument('--budget', type=int, help='candidate trials (30000 for roundtrip, joint or multistart, 1500 otherwise)')
    parser.add_argument('--pairs', action='store_true',
                        help='also search and audit all disjoint pairs of directed edges')
    hulls = parser.add_mutually_exclusive_group()
    hulls.add_argument('--joint-hulls', action='store_true',
                       help='use a pilot descent to propose two tetrahedra jointly (Blender)')
    hulls.add_argument('--multistart', action='store_true',
                       help='compare independent endpoint orders within one budget')
    hulls.add_argument('--allow-hulls', action='store_true',
                       help='try spread convex subsets before contractions')
    hulls.add_argument('--mixed-hulls', action='store_true',
                       help='try spread and fixed-seed sampled convex subsets')
    parser.add_argument('--out', type=Path, help='new directory for trace and native test')
    parser.add_argument('--replay', type=Path, help='check an existing trace or compact recipe')


def execute(parser, args):
    if not args.out and not args.replay:
        parser.error('provide --out NEW_DIRECTORY or --replay TRACE')
    if args.joint_hulls and args.family != 'blender':
        parser.error('joint tetrahedra require the Blender probe')
    if args.replay and args.multistart:
        parser.error('replay takes the selected edits directly from the trace')
    if args.replay and args.budget is not None:
        parser.error('replay checks the saved path and does not run a new search')
    if args.budget is not None and args.budget < 1:
        parser.error('expected positive candidate budget')
    try:
        if args.out and (args.out.exists() or args.out.is_symlink()):
            raise ValueError('choose a new output directory')
        start, signature, oracle, raw = configure(args)
        generator = proposals
        if args.allow_hulls:
            generator = with_spread
        elif args.mixed_hulls:
            generator = with_subsets
        if args.replay:
            report = parse_report(capture(args.replay))
            if report.get('allow_hulls', False) != (generator is not proposals):
                raise ValueError('permitted edits differ from the trace')
            extend = args.pairs and report['criterion'] == SINGLE
            state, result = verified_state(start, report, signature, oracle,
                                           pairs=args.pairs and not extend, joint=args.joint_hulls)
            if extend:
                result = audit(state, oracle, pairs=True)
                report.update(criterion=PAIRS, audit=result)
            if args.family == 'roundtrip':
                roundtrip.verify_measurements(state, raw, report, args.engine, args.control)
            if not args.out:
                print(json.dumps(result))
                return 0
        else:
            budget = args.budget or (30000 if args.family == 'roundtrip' or args.multistart or args.joint_hulls else 1500)
            if args.joint_hulls:
                from .joint import minimize
                state, report = minimize(start, signature, oracle, budget, pairs=args.pairs)
            elif args.multistart:
                from .orders import multistart
                state, report = multistart(start, signature, oracle, budget, pairs=args.pairs)
            else:
                state, report = search(start, signature, oracle, budget, generator, pairs=args.pairs)
            report['audit'] = audit(state, oracle, pairs=args.pairs)
        files = {}
        if args.family == 'roundtrip':
            source, operands, measurements = roundtrip.export(
                state, raw, signature, args.engine, args.control)
            files.update({'A.obj': operands[0], 'B.obj': operands[1],
                          'regression.cpp': source.encode()})
            report['measurements'] = measurements
        elif args.family in ('hull', 'warp', 'mirror'):
            files['regression.cpp'] = operations.cpp(state[0], signature).encode()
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
