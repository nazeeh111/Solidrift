"""Prospective comparison on the property-index regression in Manifold 1781."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess

from solidrift.io import parse_obj
from solidrift.operations import healthy, measure, retained
from solidrift.roundtrip import obj
from solidrift.shrink import Mesh, digest
from .models import METHODS, compare, LIMIT

PARENT = 'd62e3b0979a3888b0d077b01728ed809aa879204'
REPAIRED = '422ab6fcee0d535da1a6928f7a5ef81b009f43cb'
NAMES = ('sphere32', 'sphere12', 'stretched16', 'cylinder7', 'cylinder17', 'cone23', 'cube', 'torus')
ORDERS = METHODS + ('cdd',)
CAP = 900


def torus():
    rings, sides = 11, 7
    points, faces = [], []
    for i in range(rings):
        u = math.tau*i/rings
        for j in range(sides):
            v = math.tau*j/sides
            r = 2 + 0.5*math.cos(v)
            points.append((r*math.cos(u), r*math.sin(u), 0.5*math.sin(v)))
            a, b = i*sides, (i+1) % rings*sides
            k = (j+1) % sides
            faces.extend(((a+j, b+j, b+k), (a+j, b+k, a+k)))
    return Mesh(tuple(points), tuple(faces))


def source(engine, name):
    if name == 'torus':
        return obj(torus(), b'')
    if name not in NAMES:
        raise ValueError('unknown native primitive')
    return subprocess.check_output([engine.resolve(), '--primitive', name], timeout=30)


def read(data):
    return Mesh.read(parse_obj(data, binary64=True, max_vertices=258, max_faces=512)[0])


def constructors(args):
    data = {}
    for label, engine in [('affected', args.affected), ('control', args.control)]:
        raw = subprocess.check_output([engine.resolve(), '--original'], timeout=30)
        data[label] = None if raw.strip() == b'invalid' else list(map(float, raw.split()))
    return data


def capture(args, name):
    raw = source(args.affected, name)
    mesh = read(raw)
    record = dict(op='mirror', shape=name, source=digest((mesh,)), input_bytes=sha256(raw).hexdigest(),
                  initial=len(mesh.faces), vertices=len(mesh.vertices), parent=PARENT, fix=REPAIRED,
                  max_trials=LIMIT, max_seconds=CAP, runs=[])
    if name == 'sphere32':
        record['constructor'] = constructors(args)
    if not mesh.valid():
        record['excluded'] = 'invalid input'
        return mesh, record
    before = measure(args.affected, 'mirror', mesh)
    after = measure(args.control, 'mirror', mesh)
    record.update(affected=before, control=after)
    if not retained('mirror', mesh, before):
        record['excluded'] = 'signature absent'
    elif not healthy('mirror', mesh, after):
        record['excluded'] = 'control failed'
    if name == 'sphere32':
        direct = record['constructor']
        if not (retained('mirror', mesh, direct['affected']) and
                healthy('mirror', mesh, direct['control'])):
            record['excluded'] = 'constructor did not reproduce'
    return mesh, record


def experiment(args):
    args.output.mkdir()
    for offset, name in enumerate(NAMES):
        mesh, record = capture(args, name)
        print(name, record['initial'], record.get('excluded', 'eligible'),
              record.get('affected'), record.get('control'), flush=True)
        if 'excluded' not in record:
            for method in ORDERS[offset:]+ORDERS[:offset]:
                result = compare(args, 'mirror', mesh, method, cap=CAP)
                print(name, method, result['faces'], result['trials'], result['seconds'], flush=True)
                record['runs'].append(result)
        (args.output/f'{name}.json').write_text(json.dumps(record, indent=2, allow_nan=False)+'\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('affected', 'control', 'meshopt', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    experiment(args)


if __name__ == '__main__':
    main()
