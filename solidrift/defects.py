"""Semantic oracles. A native error or an ambiguous measurement is not a match."""
import math
from pathlib import Path
import subprocess

from .gate import check_exact
from .guard import _scaled, sub, dot, cross
from .io import read_input
from .shrink import Mesh


def volume(mesh):
    return check_exact(mesh.vertices, mesh.faces)['signed_volume']


def ingest(executable, mesh, tolerance):
    lines = [f'{len(mesh.vertices)} {len(mesh.faces)} {tolerance}']
    lines.extend(' '.join(map(str, row)) for row in mesh.vertices + mesh.faces)
    result = subprocess.run([str(Path(executable).resolve())], input='\n'.join(lines) + '\n',
                            text=True, capture_output=True, timeout=10, check=True)
    rows = result.stdout.splitlines()
    if rows[0].startswith('error '):
        return None
    value, n, f = rows[0].split()
    vertices = tuple(tuple(map(float, line.split())) for line in rows[1:1+int(n)])
    indices = list(map(int, rows[-1].split()))
    if len(vertices) != int(n) or len(indices) != 3 * int(f) or not math.isfinite(float(value)):
        raise ValueError('invalid native response')
    return float(value), Mesh(vertices, tuple(zip(*[iter(indices)] * 3)))


def triangles(mesh):
    return {frozenset(mesh.vertices[i] for i in f) for f in mesh.faces}


def flip_signature(mesh, result, tolerance):
    """Find a changed input diagonal and bind all four coordinates and direction."""
    if result is None or not mesh.valid() or not result[1].valid():
        raise ValueError('need valid input and output')
    value, out = result
    delta = value - volume(mesh)
    if abs(delta) <= 1e-9 * abs(volume(mesh)):
        raise ValueError('no material change')
    lost = triangles(mesh) - triangles(out)
    added = triangles(out) - triangles(mesh)
    choices = []
    for left in lost:
        for right in lost:
            if len(left & right) != 2:
                continue
            a, c = sorted(left & right)
            b, d = sorted(left ^ right)
            if frozenset([a, b, d]) in added and frozenset([c, b, d]) in added:
                change = abs(dot(sub(b, a), cross(sub(c, a), sub(d, a)))) / 6
                if change > 0:
                    choices.append((change, (a, c, b, d)))
    if not choices:
        raise ValueError('no nonplanar diagonal substitution')
    change, patch = max(choices)
    if not math.isclose(abs(delta), change, rel_tol=1e-6):
        raise ValueError('changed patch does not account for volume delta')
    return dict(family='ingest-diagonal-v1', tolerance=tolerance,
                patch=list(map(list, patch)), delta=math.copysign(change, delta))


def manifold_oracle(executable, signature):
    def oracle(state):
        mesh, = state
        result = ingest(executable, mesh, signature['tolerance'])
        if result is None:
            return False
        value, out = result
        if not out.valid() or not math.isclose(value, volume(out), rel_tol=1e-10):
            return False
        if not math.isclose(value - volume(mesh), signature['delta'], rel_tol=1e-6):
            return False
        a, c, b, d = map(tuple, signature['patch'])
        before, after = triangles(mesh), triangles(out)
        return (all(frozenset([a, c, i]) in before - after for i in (b, d))
                and all(frozenset([b, d, i]) in after - before for i in (a, c)))
    return oracle


def membership(mesh, point):
    """Three exact ray parities. Refuse boundary hits and inconsistent rays."""
    vertices, _ = _scaled(mesh.vertices + (tuple(point),))
    origin = vertices.pop()
    results = set()
    for direction in ((31, 13, 7), (-11, 29, 5), (3, -17, 37)):
        hits = 0
        for face in mesh.faces:
            a, b, c = (vertices[i] for i in face)
            e, f, h = sub(b, a), sub(c, a), sub(origin, a)
            p, q = cross(direction, f), cross(h, e)
            det = dot(e, p)
            t = dot(f, q)
            if not det:
                if not t and any(cross(e, f)):
                    return None
                continue
            sign = 1 if det > 0 else -1
            u, v, t = sign * dot(h, p), sign * dot(direction, q), sign * t
            if t < 0 or u < 0 or v < 0 or u + v > abs(det):
                continue
            if min(t, u, v, abs(det) - u - v) == 0:
                return None
            hits += 1
        results.add(hits % 2)
    return results.pop() if len(results) == 1 else None


def blender_oracle(signature):
    from .native import union
    from .reducer import failure_signature

    def oracle(state):
        a, b = state
        point = signature['probe']
        if membership(a, point) != 0 or membership(b, point) != 1:
            return False
        output = union([a.data(), b.data()], 'FLOAT')
        if not output['faces']:
            return False
        mesh = Mesh.read(output)
        inputs = [dict(volume=volume(m)) for m in state]
        measured = dict(volume=volume(mesh))
        return (failure_signature(inputs, measured)['matches']
                and membership(mesh, point) == 0)
    return oracle


def blender_case():
    root = Path(__file__).parent / 'fixtures'
    state = tuple(Mesh.read(read_input(root / f'Offset{i}.obj')[1]) for i in (3, 4))
    return state, dict(family='float-union-omission-v1', probe=[0, 40, 10])


def canopy(depth=2):
    """An independently parameterized sliver with recursively split side panels."""
    v = [(0., 0., 0.), (.47, .0025, -.004), (1., 0., 0.), (.52, -.71, 0.), (.46, -.3, 1.2)]
    sides = [(1, 0, 4), (2, 1, 4), (3, 2, 4), (0, 3, 4)]
    for _ in range(depth):
        children = []
        for a, b, c in sides:
            k = len(v)
            v.append(tuple(sum(x)/3 for x in zip(v[a], v[b], v[c])))
            children.extend([(a, b, k), (b, c, k), (c, a, k)])
        sides = children
    return Mesh(tuple(v), ((0, 1, 2), (0, 2, 3), *sides))
