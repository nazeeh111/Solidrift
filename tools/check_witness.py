"""Independent final-neighborhood check. No package or reducer imports.

The inherited public OBJ case is checked with two compiled native adapters.
The Blender case uses bpy directly. Triangle contact uses separating axes
on integer-scaled coordinates, independent of the reducer's plane clipping.
"""
from collections import Counter
from functools import lru_cache
from fractions import Fraction
import hashlib
from itertools import combinations, product
import json
import math
from pathlib import Path
import subprocess
import sys


def sub(a, b):
    return tuple(x-y for x, y in zip(a, b))


def cross(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def normal(tri):
    a, b, c = tri
    return cross(sub(b, a), sub(c, a))


def integers(points):
    scale = max(x.as_integer_ratio()[1] for p in points for x in p)
    return [tuple(int(Fraction(x)*scale) for x in p) for p in points], scale


def intersects(tri, p, q):
    # Complete segment/triangle separating axes in 3D, plus in-plane axes
    # to distinguish disjoint segments in the coplanar case.
    n = normal(tri)
    segment = sub(q, p)
    axes = [n, cross(n, segment)]
    for a, b in combinations(tri, 2):
        edge = sub(b, a)
        axes.extend((cross(edge, segment), cross(n, edge)))
    for axis in axes:
        lo, hi = sorted((dot(axis, p), dot(axis, q)))
        values = [dot(axis, r) for r in tri]
        if lo > max(values) or hi < min(values):
            return False
    return True


def overlap(left, right, points):
    common = set(left).intersection(right)
    a, b = [tuple(points[i] for i in face) for face in (left, right)]
    if len(common) == 2:
        # Noncoplanar neighbors can meet only on the shared edge.
        if any(cross(normal(a), normal(b))):
            return False
        return dot(normal(a), normal(b)) < 0
    # With one common vertex, any additional intersection must reach at
    # least one opposite edge. With none, test all six edges.
    return any(intersects(tri, points[i], points[j])
               for tri, f in ((a, right), (b, left))
               for i, j in combinations(f, 2) if i not in common and j not in common)


def connected(neighbors):
    todo = [next(iter(neighbors))]
    visited = set()
    while todo:
        u = todo.pop()
        if u not in visited:
            visited.add(u)
            todo.extend(neighbors[u])
    return len(visited) == len(neighbors)


@lru_cache(maxsize=256)
def certificate(mesh):
    vertices, faces = mesh
    if (len(vertices) < 4 or not faces or len(set(vertices)) != len(vertices) or
            any(len(p) != 3 or not all(type(x) in (int,float) and math.isfinite(x)
                                      for x in p) for p in vertices) or
            any(len(f) != 3 or not all(type(i) is int and 0 <= i < len(vertices)
                                      for i in f) for f in faces)):
        return None
    points, scale = integers(vertices)
    edges = Counter()
    links = {i: {} for i in range(len(points))}
    signed = 0
    boxes = []
    for f in faces:
        if len(set(f)) != 3:
            return None
        a, b, c = tri = [points[i] for i in f]
        if not any(normal(tri)):
            return None
        signed += dot(a, cross(b, c))
        for k in range(3):
            u, v, w = f[k], f[k-2], f[k-1]
            edges[u, v] += 1
            links[u].setdefault(v, set()).add(w)
            links[u].setdefault(w, set()).add(v)
        boxes.append([(min(column), max(column)) for column in zip(*tri)])
    if signed <= 0 or any(n != 1 or edges[b, a] != 1 for (a, b), n in edges.items()):
        return None
    if not connected(links) or any(not link or not connected(link) or
                                   any(len(ns) != 2 for ns in link.values())
                                   for link in links.values()):
        return None
    for i, j in combinations(range(len(faces)), 2):
        if any(b < c or d < a for (a, b), (c, d) in zip(boxes[i], boxes[j])):
            continue
        if overlap(faces[i], faces[j], points):
            return None
    return float(Fraction(signed, 6*scale**3))


def neighbors(pair):
    for side, (v, f) in enumerate(pair):
        pairs = {tuple(sorted(edge)) for tri in f for edge in combinations(tri, 2)}
        for x, y in sorted(pairs):
            for i, j in ((x, y), (y, x)):
                mapping = [k - int(k > i) for k in range(len(v))]
                mapping[i] = mapping[j]
                faces = tuple(tuple(mapping[k] for k in tri) for tri in f
                              if i not in tri or j not in tri)
                new = (v[:i]+v[i+1:], faces)
                yield (side, i, j), pair[:side]+(new,)+pair[side+1:]


def double_neighbors(pair):
    # Choose two distinct *undirected* edges first, then enumerate all four
    # orientations. Apply moves by projecting original faces in one pass.
    edges = sorted({((s, a), (s, b))
                    for s, (_, faces) in enumerate(pair)
                    for face in faces for a, b in combinations(sorted(face), 2)})
    for x, y in combinations(edges, 2):
        if set(x) & set(y):
            continue
        for first, second in product((x, x[::-1]), (y, y[::-1])):
            mapping = dict((first, second))
            candidate = []
            for s, (v, f) in enumerate(pair):
                kept = [i for i in range(len(v)) if (s, i) not in mapping]
                if len(kept) == len(v):
                    candidate.append((v, f))
                    continue
                index = {old: i for i, old in enumerate(kept)}
                remap = [index[mapping.get((s, i), (s, i))[1]] for i in range(len(v))]
                faces = [tuple(remap[k] for k in face) for face in f]
                candidate.append((tuple(v[i] for i in kept),
                                  tuple(face for face in faces if len(set(face)) == 3)))
            yield (first, second), tuple(candidate)


def verify(pair, predicate, expected, case, paired=None):
    if not all(map(certificate, pair)) or not predicate(pair):
        raise ValueError('failed independent initial check')
    path = Path(__file__).resolve().parents[1]/'examples/pair-audits.json'
    if paired is None:
        paired = json.loads(path.read_bytes())[case]
    for generator, target in ((neighbors, expected), (double_neighbors, paired)):
        counts = Counter()
        for edge, candidate in generator(pair):
            if not all(map(certificate, candidate)):
                counts['invalid'] += 1
            elif predicate(candidate):
                raise ValueError(f'smaller witness from {edge}')
            else:
                counts['changed'] += 1
        print('independent audit', case, generator.__name__, dict(counts), flush=True)
        if counts != target:
            raise ValueError((counts, target))


def encoded(mesh, hints):
    v, f = mesh
    rows = [*hints] + ['v '+' '.join(map(str, p)) for p in v]
    rows.extend('f '+' '.join(str(i+1) for i in tri) for tri in f)
    data = ('\n'.join(rows)+'\n').encode()
    return str(len(data)).encode()+b'\n'+data


def query(command, data, meshes):
    raw = subprocess.check_output([command, '--boundary'], input=data, timeout=30)
    rows = raw.decode().splitlines()
    metrics = [list(map(float, row.split())) for row in rows[:4]]
    if any(code or n < 4 or f < 4 or not math.isfinite(v) or v <= 0
           for code, n, f, v in metrics):
        return None
    for m, (_, n, f, v) in zip(meshes, metrics):
        if len(m[0]) != n or len(m[1]) != f or not math.isclose(v, certificate(m), rel_tol=1e-8):
            return None
    if len(rows)-4 != metrics[2][2]+metrics[3][2]:
        raise ValueError('triangle count mismatch')
    return metrics[2], metrics[3], rows[4:]


def fingerprint(row):
    nums = [round(float(x), 9) for x in row.split()]
    triangle = [nums[:3], nums[3:6], nums[6:]]
    k = min(range(3), key=lambda i: triangle[i:]+triangle[:i])
    return hashlib.sha256(json.dumps(triangle[k:]+triangle[:k], separators=(',', ':')).encode()).hexdigest()


def independent_oracle(hints, sig, affected, fixed):
    def reproduces(meshes):
        buf = b''.join(encoded(m, h) for m, h in zip(meshes, hints))
        outcome = query(affected, buf, meshes)
        if not outcome:
            return False
        c, d, rows = outcome
        if (c[2] <= d[2] or d[3]-c[3] <= 1e-9*c[3] or
                not math.isclose(d[3]-c[3], sig['gain'], rel_tol=1e-5)):
            return False
        lost = Counter(map(fingerprint, rows[:int(c[2])]))
        gained = Counter(map(fingerprint, rows[int(c[2]):]))
        if sig['lost'] not in lost-gained or sig['added'] not in gained-lost:
            return False
        control = query(fixed, buf, meshes)
        if not control:
            return False
        u, v, _ = control
        return (u[2] == v[2] == c[2] and math.isclose(u[3], c[3], rel_tol=1e-8)
                and math.isclose(u[3], v[3], rel_tol=1e-10))

    return reproduces


def check_roundtrip(directory, affected, fixed, *, compact=False):
    root = Path(__file__).resolve().parents[1]
    filename = 'compact.json' if compact else 'recipe.json'
    witness = json.loads((root/'examples/issue1744'/filename).read_text())
    sig = witness['signature']
    pair, hints = [], []
    for name in ('A.obj', 'B.obj'):
        rows = (Path(directory)/name).read_text().splitlines()
        hints.append([line for line in rows if line.startswith('#')])
        v = tuple(tuple(map(float, line.split()[1:])) for line in rows if line.startswith('v '))
        f = tuple(tuple(int(i)-1 for i in line.split()[1:]) for line in rows if line.startswith('f '))
        pair.append((v, f))

    encoded_pair = json.dumps([dict(vertices=v, faces=f) for v, f in pair],
                              separators=(',', ':'), allow_nan=False)
    if hashlib.sha256(encoded_pair.encode()).hexdigest() != witness['witness_sha256']:
        raise ValueError('wrong final geometry')

    reproduces = independent_oracle(hints, sig, affected, fixed)
    verify(tuple(pair), reproduces, witness['audit']['checked'], 'issue1744',
           witness['audit'].get('pairs'))


if __name__ == '__main__':
    compact = sys.argv[1:2] == ['--compact']
    check_roundtrip(*sys.argv[2 if compact else 1:], compact=compact)
