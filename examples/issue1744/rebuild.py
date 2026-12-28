"""Reconstruct the test operands using only Python's standard library."""
from hashlib import sha256
import json
from pathlib import Path
import sys


def build(raw, side, recipe):
    if sha256(raw).hexdigest() != recipe['signature']['inputs'][side]:
        raise ValueError('unexpected original bytes')
    lines = raw.decode('utf-8').splitlines()
    hints = [line for line in lines if line.startswith(('# tolerance = ', '# epsilon = '))]
    coords = [tuple(map(float, line.split()[1:])) for line in lines if line.startswith('v ')]
    faces = [tuple(int(x)-1 for x in line.split()[1:]) for line in lines if line.startswith('f ')]
    # Map every source index to a surviving position. Project the original
    # triangles just once, independently of the stepwise reducer.
    active = list(range(len(coords)))
    owners = list(range(len(coords)))
    for step in recipe['steps']:
        move = {active[i]: active[j] for k, i, j in step['edits'] if k == side}
        owners = [move.get(i, i) for i in owners]
        active = [i for i in active if i not in move]
    target = {p: i for i, p in enumerate(active)}
    vertices = [coords[i] for i in active]
    compacted = [tuple(target[owners[i]] for i in f) for f in faces]
    kept = [f for f in compacted if len(set(f)) == 3]
    geometry = {'vertices': vertices, 'faces': kept}
    out = hints + ['v ' + ' '.join(map(repr, v)) for v in vertices]
    out += ['f ' + ' '.join(str(i + 1) for i in f) for f in kept]
    return geometry, ('\n'.join(out)+'\n').encode('ascii')


def main(a, b, folder, compact=False):
    plan = json.loads(Path(__file__).with_name('compact.json' if compact else 'recipe.json').read_bytes())
    pair = [build(Path(f).read_bytes(), i, plan) for i, f in enumerate((a, b))]
    data = json.dumps([x[0] for x in pair], separators=(',', ':'), allow_nan=False)
    identity = sha256(data.encode('ascii')).hexdigest()
    if identity != plan['witness_sha256']:
        raise ValueError('reconstruction mismatch')
    output = Path(folder)
    output.mkdir()
    for name, (_, obj) in zip(('A.obj', 'B.obj'), pair):
        (output/name).write_bytes(obj)
    print(identity)


if __name__ == '__main__':
    args = sys.argv[1:]
    compact = args[:1] == ['--compact']
    if compact:
        args = args[1:]
    if len(args) != 3:
        raise SystemExit('usage: python3 rebuild.py [--compact] a.txt b.txt NEW_DIRECTORY')
    main(*args, compact=compact)
