"""Evaluate the frozen external model protocol in externals.md."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import time

from solidrift import gate
from solidrift.io import InputError, parse_obj
from solidrift.shrink import Mesh, audit, digest, replay, search, size, with_spread
from .cases import measure, retained
from .counter import counter_order
from .run import alternatives, healthy, LIMIT

REVISION = '2800e3b453e4c16b4c28530d8cdaa6451d423369'
METHODS = ('guided', 'ddmin', 'qem', 'batch-qem', 'mixed', 'random-hull', 'spread', 'meshoptimizer')
CAP = 300


def optimized(binary, state):
    mesh, = state
    lines = [' '.join(map(str, row)) for row in mesh.vertices + mesh.faces]
    for target in range(4, len(mesh.faces), 2):
        request = f'{len(mesh.vertices)} {len(mesh.faces)} {target}\n' + '\n'.join(lines) + '\n'
        raw = subprocess.check_output([str(binary.resolve())], input=request, text=True, timeout=10)
        indices = list(map(int, raw.split()))
        if len(indices) % 3 or any(i < 0 or i >= len(mesh.vertices) for i in indices):
            raise ValueError('meshoptimizer returned invalid indices')
        used = sorted(set(indices))
        mapping = {old: new for new, old in enumerate(used)}
        yield (Mesh(tuple(mesh.vertices[i] for i in used),
                    tuple(tuple(mapping[i] for i in indices[k:k+3])
                          for k in range(0, len(indices), 3))),)


def candidates(binary, state, method):
    if method == 'meshoptimizer':
        yield from optimized(binary, state)
    else:
        for trial, _ in alternatives(state, method, None):
            yield trial


def confirm(args, op, mesh):
    old = measure(args.affected, op, mesh)
    new = measure(args.control, op, mesh)
    if not retained(op, mesh, old) or not healthy(op, mesh, new):
        raise ValueError(f'lost differential on {op}: {old}, {new}')
    return dict(affected=old, control=new)


def compare(args, op, mesh, method, tick=None, *, cap=CAP):
    gate.clear_cache()
    start = time.monotonic()
    state = (mesh,)
    cdd = counter_order(lambda: state) if method == 'cdd' else None
    evaluations = Counter()
    curve, path = [], []
    while len(curve) < LIMIT:
        # Avoid advancing a generator (and launching another simplifier)
        # once its proposal budget has been spent.
        sequence = cdd if cdd is not None else candidates(args.meshopt, state, method)
        while len(curve) < LIMIT:
            try:
                trial = next(sequence)
            except StopIteration:
                sequence = None
                break
            status = 'invalid'
            if trial and size(trial) < size(state) and trial[0].valid():
                old = measure(args.affected, op, trial[0])
                status = 'changed'
                if retained(op, trial[0], old):
                    new = measure(args.control, op, trial[0])
                    status = 'reference'
                    if healthy(op, trial[0], new):
                        status = 'kept'
                        state = trial
                        path.append([len(curve)+1, digest(state)])
            evaluations[status] += 1
            curve.append(size(state))
            if tick is not None:
                tick()
            if time.monotonic() - start >= cap:
                raise TimeoutError('elapsed cap hit')
            if status == 'kept':
                break
        if sequence is None:
            break
    elapsed = time.monotonic() - start
    if elapsed >= cap:
        raise TimeoutError('elapsed cap hit')
    evidence = confirm(args, op, state[0])
    row = dict(method=method, seconds=round(elapsed, 4), trials=len(curve),
               native=len(curve)-evaluations['invalid'],
               references=evaluations['kept']+evaluations['reference'],
               counts=dict(evaluations), curve=curve, final=digest(state),
               faces=size(state), path=path, **evidence)
    if method == 'spread':
        def test(pair):
            m, = pair
            return (retained(op, m, measure(args.affected, op, m)) and
                    healthy(op, m, measure(args.control, op, m)))
        signature = {'family': op}
        witness, report = search((mesh,), signature, test, LIMIT, with_spread)
        if path != [[s['trial'], s['sha256']] for s in report['steps']] or digest(witness) != row['final']:
            raise ValueError('benchmark disagrees with reducer')
        report['audit'] = audit(witness, test)
        row['audit'] = replay((mesh,), report, signature, test)
    return row


def preflight(args, mesh, family):
    old = measure(args.affected, family, mesh)
    new = measure(args.control, family, mesh)
    op = 'hull-deficit' if family == 'hull' and old and old[-1] > 0 else family
    reason = None
    if not old or not new:
        reason = 'native rejection'
    elif not healthy(op, mesh, new):
        reason = 'reference failed'
    elif not retained(op, mesh, old):
        reason = 'signature absent'
    return dict(op=op, affected=old, control=new, excluded=reason)


def experiment(args, folder):
    names = subprocess.check_output(['git', '-C', str(args.repo), 'ls-tree', '-r',
                                     '--name-only', REVISION, 'test/models'], text=True)
    paths = [args.repo / name for name in names.splitlines() if name.endswith('.obj')]
    if not paths or subprocess.check_output(['git', '-C', str(args.repo), 'rev-parse', 'HEAD'],
                                            text=True).strip() != REVISION:
        raise ValueError('use the pinned Manifold checkout')
    subprocess.run(['git', '-C', str(args.repo), 'diff', '--exit-code', 'HEAD', '--', 'test/models'],
                   check=True)
    manifest = []
    eligible = []
    folder.mkdir()
    for path in paths:
        raw = path.read_bytes()
        item = dict(file=path.name, sha256=sha256(raw).hexdigest())
        manifest.append(item)
        if path.name.startswith('Offset'):
            item['excluded'] = 'related series'
            continue
        try:
            mesh = Mesh.read(parse_obj(raw, binary64=True)[0])
        except InputError as exc:
            item['excluded'] = str(exc)
            continue
        item.update(source=digest((mesh,)), faces=len(mesh.faces))
        if not mesh.valid():
            item['excluded'] = 'invalid input'
            continue
        item['cases'] = []
        for family in ('hull', 'warp'):
            try:
                result = preflight(args, mesh, family)
            except subprocess.SubprocessError as error:
                result = dict(op=family, excluded=type(error).__name__)
            item['cases'].append(result)
            if not result['excluded']:
                eligible.append((path, mesh, result))
            print(path.name, result['op'], result['excluded'] or 'eligible', flush=True)
    (folder/'manifest.json').write_text(json.dumps(dict(revision=REVISION, models=manifest),
                                                   indent=2, allow_nan=False)+'\n')
    trials = folder/'runs'
    trials.mkdir()
    for k, (path, mesh, source) in enumerate(eligible):
        op = source['op']
        data = dict(initial=len(mesh.faces), file=path.name, source=digest((mesh,)),
                    max_trials=LIMIT, max_seconds=CAP, runs=[], **source)
        for method in METHODS[k%len(METHODS):]+METHODS[:k%len(METHODS)]:
            try:
                row = compare(args, op, mesh, method)
            except (subprocess.SubprocessError, TimeoutError) as exc:
                row = dict(method=method, incomplete=type(exc).__name__)
            data['runs'].append(row)
            print(path.name, op, method, row.get('faces'), row.get('seconds'), flush=True)
        (trials/f'{path.stem}-{op}.json').write_text(json.dumps(data, indent=2,
                                                              allow_nan=False)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('repo', 'affected', 'control', 'meshopt', 'output'):
        parser.add_argument(name, type=Path)
    opts = parser.parse_args()
    experiment(opts, opts.output)
