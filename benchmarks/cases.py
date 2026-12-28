"""Generate held-out meshes independently of reducer order."""
import math
from pathlib import Path
import subprocess

from solidrift.defects import volume
from solidrift.shrink import Mesh


def surface(rings, sectors, height, skew=False):
    # Latitudes on an ellipsoid. The poles have no coincident seam vertices.
    pts = [(0., 0., -height)]
    faces = []
    for j in range(rings):
        lat = math.pi * ((j + 1) / (rings + 1) - .5)
        r, z = math.cos(lat), height * math.sin(lat)
        base = len(pts)
        for k in range(sectors):
            theta = 2 * math.pi * k / sectors
            radius = r
            if skew == 'barrel':
                theta += .32*j
                radius = 1 - .15*math.sin(lat)**2 + .06*math.cos(2*theta)
            if skew == 'ripple':
                theta += j * .127
                radius *= 1 + .16 * math.cos(3*theta + .3*j)
            pts.append((radius * math.cos(theta), radius * math.sin(theta), z))
            a, b = base + k, base + (k + 1) % sectors
            if not j:
                faces.append((0, b, a))
            else:
                faces.extend([(a - sectors, b - sectors, b), (a - sectors, b, a)])
    for k in range(sectors):
        faces.append((base + k, base + (k + 1) % sectors, len(pts)))
    pts.append((0., 0., height))
    if skew is True:
        pts = [(1.3*x + .13*y, .8*y - .1*x, z+.021*height*x) for x,y,z in pts]
    return Mesh(tuple(pts), tuple(faces))


def measure(binary, operation, mesh):
    lines = [f'{len(mesh.vertices)} {len(mesh.faces)}']
    lines.extend(' '.join(map(str, row)) for row in mesh.vertices + mesh.faces)
    raw = subprocess.run([str(Path(binary).resolve()), operation.split('-')[0]], text=True,
                         input='\n'.join(lines) + '\n', capture_output=True,
                         check=True, timeout=10).stdout.split()
    if 'invalid' in raw or 'error' in raw:
        return None
    return list(map(float, raw))


def retained(operation, mesh, observation):
    if observation is None or not all(map(math.isfinite, observation)):
        return False
    v, n, *details = observation
    if n != len(mesh.faces) or not math.isclose(v, volume(mesh), rel_tol=1e-8):
        return False
    if operation.startswith('hull'):
        status, count, result = details
        wrong = result < 0 if operation == 'hull' else 0 < result < .5 * v
        return status == 0 and count > 0 and wrong
    original, stale, stretched, refined = details
    return (original == stale > 0 and math.isclose(stretched, 2*v, rel_tol=1e-8)
            and refined > 1.001 * stretched)


def fixtures(fresh=False):
    for op, h in [('hull', 1e-8), ('warp', 1.)]:
        sizes = ((2, 9), (4, 11), (5, 17)) if fresh else ((2, 8), (3, 12), (5, 16))
        if fresh == 'ripple':
            sizes = ((3, 7), (3, 13), (6, 13), (7, 15))
        if fresh == 'barrel':
            sizes = ((2, 10), (3, 14), (4, 15), (5, 18))
        for rings, sectors in sizes:
            yield op, rings, sectors, surface(rings, sectors, h, fresh)
