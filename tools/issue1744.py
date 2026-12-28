"""Inspect a local copy of ofmetal's c.txt. Never publish the attachment.

Run from the repository root as python -m tools.issue1744 FILE OLD FIXED.
All measurements below concern this file, not the generated canopy.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('before')
    parser.add_argument('fixed')
    parser.add_argument('--sha256', help='expected input identity')
    args = parser.parse_args()
    with args.file.open('rb') as f:
        data = f.read(MAX_INPUT_BYTES + 1)
    if args.sha256 and hashlib.sha256(data).hexdigest() != args.sha256:
        parser.error('attachment changed')
    print('attachment inspection', json.dumps(compare(data, args.before, args.fixed), sort_keys=True))


if __name__ == '__main__':
    main()
