"""Optional convex replacement using only existing vertices.

For local contact or topology-sensitive failures leave this operator disabled.
"""
from itertools import combinations, islice
from random import Random

from .guard import _scaled, cross, dot, sub


def hull(mesh, indices):
    """Exact supporting planes of a small subset. Skip coplanar ambiguity."""
    if (not isinstance(indices, list) or len(indices) not in (4, 5, 6)
            or any(type(k) is not int or not 0 <= k < len(mesh.vertices) for k in indices)
            or len(set(indices)) != len(indices) or len(indices) >= len(mesh.vertices)):
        return None
    points = tuple(mesh.vertices[k] for k in indices)
    v, _ = _scaled(points)
    faces = []
    for i, j, k in combinations(range(len(v)), 3):
        n = cross(sub(v[j], v[i]), sub(v[k], v[i]))
        sides = [dot(sub(p, v[i]), n) for t, p in enumerate(v) if t not in (i, j, k)]
        if 0 in sides:
            return None
        if max(sides) < 0:
            faces.append((i, j, k))
        elif min(sides) > 0:
            faces.append((i, k, j))
    if len(faces) >= len(mesh.faces):
        return None
    return type(mesh)(points, tuple(faces))


def spread(mesh):
    """Farthest-first traversal in coordinates normalized by axis range."""
    lo = [min(axis) for axis in zip(*mesh.vertices)]
    span = [max(axis) - a for axis, a in zip(zip(*mesh.vertices), lo)]
    if not all(span):
        return
    pts = [tuple((x-a)/s for x, a, s in zip(p, lo, span)) for p in mesh.vertices]
    seen = set()
    for axis in range(3):
        for sign in (-1, 1):
            selected = [max(range(len(pts)), key=lambda k: sign * pts[k][axis])]
            while len(selected) < min(5, len(pts)-1):
                def distance(i):
                    return min(sum((x-y)**2 for x, y in zip(pts[i], pts[j])) for j in selected)
                selected.append(max(range(len(pts)), key=distance))
                key = tuple(sorted(selected))
                if len(key) >= 4 and key not in seen:
                    seen.add(key)
                    yield list(selected)


def mixed(mesh):
    """Try spread first, then vary point selection and small hull size."""
    yield from islice(spread(mesh), 2)
    rng = Random(1744)
    for n in (5, 6) * 6:
        if n < len(mesh.vertices):
            yield rng.sample(range(len(mesh.vertices)), n)
