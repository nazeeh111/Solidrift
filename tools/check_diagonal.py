"""Standalone check of the six-face witness. No reducer or geometry imports."""
from collections import Counter
from fractions import Fraction as Q
from itertools import permutations
from pathlib import Path
import json
import math
import subprocess
import sys


def det(a, b, c, d):
    u, v, w = [[Q(x)-Q(y) for x, y in zip(p, d)] for p in [a, b, c]]
    return sum(u[i]*(v[(i+1)%3]*w[(i+2)%3] - v[(i+2)%3]*w[(i+1)%3])
               for i in range(3))


def signed(v, f):
    return sum(det(v[a], v[b], v[c], (0, 0, 0)) for a, b, c in f)/6


def check(value, message):
    if not value:
        raise ValueError(message)


def valid(v, f):
    # For five points prove embedding by decomposing the bipyramid into
    # tetrahedra whose interiors are in opposite half spaces of their common face.
    if len(set(v)) != len(v) or len(f) != 2 * len(v) - 4:
        return False
    if len({frozenset(face) for face in f}) != len(f) or signed(v, f) <= 0:
        return False
    pairs = Counter((face[i-1], face[i]) for face in f for i in range(3))
    if any(n != 1 or pairs[b, a] != 1 for (a, b), n in pairs.items()):
        return False
    if len(v) == 4:
        return len(pairs) == 12 and det(*v) != 0
    if len(v) != 5 or len(pairs) != 18:
        return False
    a, b = next((i, j) for i, j in permutations(range(5), 2) if (i, j) not in pairs)
    base = [p for i, p in enumerate(v) if i not in (a, b)]
    return det(*base, v[a]) * det(*base, v[b]) < 0


def query(engine, v, f):
    data = [f'{len(v)} {len(f)} 0.01'] + [' '.join(map(str, row)) for row in v+f]
    lines = subprocess.check_output([engine], input='\n'.join(data)+'\n',
                                    text=True, timeout=10).splitlines()
    value, n, count = lines[0].split()
    pts = [tuple(map(float, line.split())) for line in lines[1:int(n)+1]]
    idx = list(map(int, lines[-1].split()))
    faces = [idx[i:i+3] for i in range(0, len(idx), 3)]
    check(len(faces) == int(count), 'native response')
    return float(value), pts, faces


def main(affected, fixed):
    report = Path(__file__).resolve().parents[1]/'examples/diagonal/trace.json'
    data, = json.loads(report.read_bytes())['witness']
    v = list(map(tuple, data['vertices']))
    f = data['faces']
    check(valid(v, f), 'invalid source')
    check(len(v) == 5 and len(f) == 6, 'wrong witness')
    expected = float(signed(v, f))
    check(math.isclose(expected, .1423, rel_tol=1e-13), 'reference integral')
    for exe, drift in [(affected, .71*.004/6), (fixed, 0.)]:
        actual, pv, pf = query(exe, v, f)
        check(valid(pv, pf), 'invalid output')
        check(abs(actual-expected-drift) < 1e-12, 'unexpected volume')
        check(abs(actual-float(signed(pv, pf))) < 1e-12, 'output integral')
        triangles = {frozenset(v.index(pv[i]) for i in face) for face in pf}
        base = {face for face in triangles if 4 not in face}
        diagonal = set.intersection(*map(set, base))
        check(len(base) == 2 and diagonal == ({1, 3} if drift else {0, 2}), 'diagonal')
    counts = Counter()
    for i, j in permutations(range(len(v)), 2):
        if not any(i in face and j in face for face in f):
            continue
        keep = [k for k in range(len(v)) if k != i]
        points = [v[k] for k in keep]
        faces = [[keep.index(j if k == i else k) for k in face]
                 for face in f if i not in face or j not in face]
        if valid(points, faces):
            value, pv, pf = query(affected, points, faces)
            # A collapsed-to-empty result is a different behavior. Verify the
            # signed change and both local face substitutions independently.
            before = {frozenset(points[t] for t in face) for face in faces}
            after = {frozenset(pv[t] for t in face) for face in pf}
            lost = {frozenset((v[0], v[2], v[t])) for t in (1, 3)}
            added = {frozenset((v[1], v[3], v[t])) for t in (0, 2)}
            matches = (lost <= before-after and added <= after-before and
                       abs(value-float(signed(points, faces))-.71*.004/6) < 5e-10)
            check(not matches, 'smaller reproducer')
            if not pf:
                counts['empty'] += 1
            counts['changed'] += 1
        else:
            counts['invalid'] += 1
    check(counts == {'invalid': 8, 'changed': 10, 'empty': 3}, counts)
    print('Two builds, positive oriented embedded witness, 18 directed edges:', dict(counts))


if __name__ == '__main__':
    main(*sys.argv[1:])
