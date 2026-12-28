"""Inspect a local copy of ofmetal's c.txt. Never publish the attachment.

Run from the repository root as python -m tools.issue1744 FILE OLD FIXED.
All measurements below concern this file, not the generated canopy.
"""
import argparse
from collections import defaultdict
import hashlib
import json
import math
import subprocess
from pathlib import Path

from solidrift.artifact import capture
from solidrift.defects import ingest, membership
from solidrift.guard import check_exact
from solidrift.io import MAX_INPUT_BYTES, parse_obj
from solidrift.shrink import Mesh


def components(mesh):
    """Face sets of vertex-connected components, in first-face order."""
    incident = defaultdict(list)
    for i, face in enumerate(mesh.faces):
        for v in face:
            incident[v].append(i)
    unseen = set(range(len(mesh.faces)))
    while unseen:
        queue, group = [min(unseen)], []
        while queue:
            i = queue.pop()
            if i not in unseen:
                continue
            group.append(i)
            unseen.remove(i)
            for vertex in mesh.faces[i]:
                queue.extend(incident[vertex])
        yield sorted(group)


def part(mesh, faces):
    keep = sorted({k for i in faces for k in mesh.faces[i]})
    index = {k: j for j, k in enumerate(keep)}
    return Mesh(tuple(mesh.vertices[k] for k in keep),
                tuple(tuple(index[k] for k in mesh.faces[i]) for i in faces))


def inspect(mesh):
    if not mesh.faces:
        return dict(valid=False, reasons=['empty'])
    full = check_exact(mesh.vertices, mesh.faces)
    shells = [part(mesh, group) for group in components(mesh)]
    # The original gate rejects all disconnected surfaces. Retain every
    # other check on the entire mesh, including *between* components.
    reasons = [reason for reason in full['reasons']
               if reason != 'single connected shell required; disconnected shell containment not certified']
    if not reasons and len(shells) > 1:
        if not all(m.valid() for m in shells):
            reasons.append('invalid component')
        else:
            # Disjoint connected shells are either exterior or nested.
            # It suffices to classify one point from each other shell.
            for i, shell in enumerate(shells):
                for j, other in enumerate(shells):
                    if i != j and membership(other, shell.vertices[0]) != 0:
                        reasons.append('nested or ambiguous')
    return dict(valid=not reasons, reasons=sorted(set(reasons)),
                vertices=len(mesh.vertices), faces=len(mesh.faces),
                component_faces=[len(m.faces) for m in shells],
                contacts=len(full['intersections']), integral=full['signed_volume'])


def compare(raw, before, fixed):
    mesh = Mesh.read(parse_obj(raw, binary64=True)[0])
    result = dict(sha256=hashlib.sha256(raw).hexdigest(), source=inspect(mesh))
    if (len(mesh.vertices), len(mesh.faces)) != (131, 246):
        raise ValueError('unexpected attachment geometry counts')
    if not result['source']['valid']:
        return result
    for label, engine in [('affected', before), ('control', fixed)]:
        measurement = ingest(engine, mesh, 0.)
        if measurement is None:
            raise ValueError(f'{label} load rejected the source')
        value, out = measurement
        result[label] = dict(native_volume=value, observed=inspect(out),
                             delta=value-result['source']['integral'])
    return result


def original_pair(files, engines):
    measurements = {}
    payload = bytearray()
    for label, path in zip(('a', 'b'), files):
        data = capture(path, MAX_INPUT_BYTES)
        mesh = Mesh.read(parse_obj(data, binary64=True, max_faces=512)[0])
        measurements[label] = dict(sha256=hashlib.sha256(data).hexdigest(), **inspect(mesh))
        payload.extend(f'{len(data)}\n'.encode() + data)
    if not all(m['valid'] for m in measurements.values()):
        return measurements
    for label, exe in zip(('affected', 'control'), engines):
        lines = subprocess.check_output([str(Path(exe).resolve())], input=payload,
                                        timeout=30).decode('ascii').splitlines()
        if len(lines) != 4:
            raise ValueError('unexpected roundtrip response')
        result = {}
        for name, line in zip(('a', 'b', 'c', 'd'), lines):
            status, vertices, faces, value = line.split()
            if not math.isfinite(float(value)):
                raise ValueError('nonfinite operation')
            result[name] = dict(status=int(status), vertices=int(vertices),
                                faces=int(faces), volume=float(value))
        result['delta'] = result['d']['volume'] - result['c']['volume']
        measurements[label] = result
    return measurements


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('before')
    parser.add_argument('fixed')
    parser.add_argument('--sha256', help='expected input identity')
    parser.add_argument('--pair', nargs=4, metavar=('A', 'B', 'OLD_PIPELINE', 'FIXED_PIPELINE'))
    args = parser.parse_args()
    data = capture(args.file, MAX_INPUT_BYTES)
    if args.sha256 and hashlib.sha256(data).hexdigest() != args.sha256:
        parser.error('attachment changed')
    print('attachment inspection', json.dumps(compare(data, args.before, args.fixed), sort_keys=True))
    if args.pair:
        pair = original_pair(args.pair[:2], args.pair[2:])
        print('operand inspection', json.dumps(pair, sort_keys=True))


if __name__ == '__main__':
    main()
