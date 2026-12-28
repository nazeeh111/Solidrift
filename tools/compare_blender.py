"""Cross-check the reported omission on all stored input states.

Use Python 3.13 with bpy==5.2.1 and the package installed. A comparison
solver is an observation. It cannot certify a mathematically exact union.
"""
from collections import Counter
from itertools import combinations, product
import json
import sys
from pathlib import Path

from solidrift.defects import blender_case, membership, volume
from solidrift.guard import _scaled, normal, tri_intersection
from solidrift.shrink import Mesh, transform, digest


def contacts(pair):
    a, b = pair
    v, _ = _scaled(a.vertices + b.vertices)
    left, right = v[:len(a.vertices)], v[len(a.vertices):]
    counts = Counter()
    counts['shared_positions'] = len(set(left) & set(right))
    for f, g in product(a.faces, b.faces):
        t = [left[k] for k in f]
        u = [right[k] for k in g]
        if any(max(x) < min(y) or max(y) < min(x) for x, y in zip(zip(*t), zip(*u))):
            continue
        cuts, kind = tri_intersection(t, u)
        if not cuts:
            continue
        if kind == 'coplanar' and any(any(normal(x)) for x in combinations(cuts, 3)):
            counts['overlaps'] += 1
        counts[kind] += 1
    return counts


def states(root):
    state, signature = blender_case()
    trace = json.loads((root/'trace.json').read_bytes())
    if trace['source'] != digest(state) or trace['signature'] != signature:
        raise ValueError('source mismatch')
    yield state
    for step in trace['steps']:
        state = transform(state, step['edits'])
        if state is None or digest(state) != step['sha256'] or not all(s.valid() for s in state):
            raise ValueError('invalid step')
        yield state


def main(root=None):
    root = Path(root) if root else Path(__file__).resolve().parents[1]/'examples/omission'
    import bpy
    from solidrift.native import union
    from solidrift.reducer import failure_signature

    _, signature = blender_case()
    point = signature['probe']
    aggregate = Counter()
    print('comparison build', bpy.app.version_string, bpy.app.build_hash)
    for i, pair in enumerate(states(root)):
        contact = contacts(pair)
        if contact['shared_positions'] or contact['overlaps'] or not contact['transverse']:
            raise ValueError('changed contact class')
        a, b = map(volume, pair)
        if [membership(m, point) for m in pair] != [0, 1]:
            raise ValueError('input control failed')
        obs = {}
        for solver in ('FLOAT', 'EXACT', 'MANIFOLD'):
            result = Mesh.read(union([m.data() for m in pair], solver))
            if not result.faces:
                raise ValueError(f'{solver} returned empty')
            value = volume(result)
            inside = membership(result, point)
            valid = result.valid()
            obs[solver] = [value, inside, valid]
            if solver == 'FLOAT':
                inputs = [{'volume': a}, {'volume': b}]
                if inside != 0 or not failure_signature(inputs, {'volume': value})['matches']:
                    raise ValueError('different FLOAT result')
            aggregate[f'{solver}_valid'] += int(valid)
            aggregate[f'{solver}_contains'] += int(inside == 1)
            aggregate[f'{solver}_in_bounds'] += int(.99999*b <= value <= 1.00001*(a+b))
        print('comparison observation', i, contact['transverse'], json.dumps(obs))
        aggregate['states'] += 1
    print('comparison counts', json.dumps(aggregate, sort_keys=True))


if __name__ == '__main__':
    main(*sys.argv[1:])
