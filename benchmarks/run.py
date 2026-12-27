"""Run from the repository root with python -m benchmarks.run OLD CONTROL."""
import argparse
from collections import Counter, defaultdict
import json
import math
import random
from pathlib import Path
import time

from solidrift.guard import cross, dot, sub
from solidrift.shrink import (contract, digest, edges, length, matching, proposals,
                              size, chunks, with_subsets, transform)
from solidrift.subsets import spread
from .cases import fixtures, measure, retained, surface

LIMIT = 48


def ddmin(items):
    """Try retaining each partition, then its complement, doubling granularity.

    Items here encode vertices to keep (or contractions to omit). Return the
    removed subset. The caller restarts on each newly accepted geometry.
    """
    n = 2
    while len(items) >= 2:
        parts = [items[i*len(items)//n:(i+1)*len(items)//n] for i in range(n)]
        for i in range(n):
            yield sum(parts[:i] + parts[i+1:], [])
        if n > 2:
            yield from parts
        if n == len(items):
            break
        n = min(2*n, len(items))


def costs(mesh):
    # Endpoint plane quadrics, recomputed at each accepted mesh.
    planes = defaultdict(list)
    for face in mesh.faces:
        a, b, c = (mesh.vertices[i] for i in face)
        normal = cross(sub(b, a), sub(c, a))
        denom = dot(normal, normal)
        for i in face:
            planes[i].append((normal, a, denom))

    def score(edge):
        _, i, j = edge
        p = mesh.vertices[j]
        return (math.fsum(dot(n, sub(p, a))**2 / d for n, a, d in planes[i]),
                length((mesh,), edge), edge)
    return score


def alternatives(state, method, dims):
    if method == 'spread':
        for selection in spread(state[0]):
            yield transform(state, dict(side=0, hull=selection)), dims
        method = 'guided'
    if method == 'mixed':
        for edits in with_subsets(state, {}):
            yield transform(state, edits), dims
        return
    if method == 'random-hull':
        rand = random.Random(1744)
        for k in (4, 5) * 6:
            if k < len(state[0].vertices):
                selection = rand.sample(range(len(state[0].vertices)), k)
                yield transform(state, dict(side=0, hull=selection)), dims
        method = 'batch-qem'
    if method == 'guided':
        for edits in proposals(state, {}):
            yield contract(state, edits), dims
        return
    if method == 'generator':
        # Shrink the two loop counts via deletions of their unit increments.
        r, s, h, skew = dims
        seen = set()
        for removed in ddmin(['r'] * (r-1) + ['s'] * (s-3)):
            new = r - removed.count('r'), s - removed.count('s'), h, skew
            if new not in seen:
                seen.add(new)
                yield (surface(*new),), new
        # Complete the search with the same oracle-aware QEM single moves.
        method = 'qem'
        dims = None
    if method in ('qem', 'batch-qem'):
        ordered = sorted(edges(state), key=costs(state[0]))
    else:
        ordered = sorted(edges(state), key=lambda e: (length(state, e), e))
    if method in ('ddmin', 'batch-qem'):
        batch = list(matching(ordered))
        groups = ddmin(batch) if method == 'ddmin' else chunks(batch)
        for group in groups:
            yield contract(state, group), dims
    for edge in ordered:
        yield contract(state, [edge]), dims


def run(binary, control, op, r, s, mesh, method, fresh):
    state = (mesh,)
    dims = r, s, mesh.vertices[-1][2], fresh
    cap = 300 if fresh == "barrel" else 120
    records = []
    started = time.monotonic()
    while len(records) < LIMIT:
        selected = 'qem' if method == 'generator' and dims is None else method
        for trial, shape in alternatives(state, selected, dims):
            if len(records) == LIMIT or time.monotonic() - started >= cap:
                break
            status = 'invalid'
            if trial and size(trial) < size(state) and trial[0].valid():
                obs = measure(binary, op, trial[0])
                status = 'changed'
                if retained(op, trial[0], obs):
                    status = 'kept'
                    state, dims = trial, shape
            records.append([status, size(state)])
            if status == 'kept':
                break
        else:
            break
        if time.monotonic() - started >= cap:
            raise RuntimeError('time cap hit, discard incomplete comparison')
    elapsed = time.monotonic() - started
    if elapsed >= cap:
        raise RuntimeError('time cap hit')
    final = state[0]
    old, new = (measure(path, op, final) for path in [binary, control])
    if not final.valid() or not retained(op, final, old) or not healthy(op, final, new):
        raise ValueError((method, op, 'failed confirmation', old, new))
    return dict(method=method, seconds=round(elapsed, 4), trials=len(records),
                native=sum(x != 'invalid' for x, _ in records),
                counts=dict(Counter(x for x, _ in records)), final=digest(state),
                affected=old, control=new, curve=[n for _, n in records],
                faces=size(state))


def healthy(op, mesh, obs):
    if not obs or not all(map(math.isfinite, obs)):
        return False
    v, n, *details = obs
    from solidrift.defects import volume
    if not math.isclose(v, volume(mesh), rel_tol=1e-8) or n != len(mesh.faces):
        return False
    if op.startswith('hull'):
        status, count, result = details
        return status == 0 and count > 0 and result >= .99999999 * v
    original, stale, stretched, refined = details
    return (original > 0 and stale == 0 and math.isclose(stretched, 2*v, rel_tol=1e-8)
            and math.isclose(refined, stretched, rel_tol=1e-8))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary')
    parser.add_argument('control')
    parser.add_argument('output', type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--fresh', action='store_true')
    group.add_argument('--ripple', action='store_const', const='ripple', dest='fresh')
    group.add_argument('--barrel', action='store_const', const='barrel', dest='fresh')
    args = parser.parse_args()
    args.output.mkdir()
    methods = ['guided', 'ddmin', 'qem', 'batch-qem', 'generator']
    if args.fresh:
        methods += ['spread', 'random-hull']
    if args.fresh == 'barrel':
        methods += ['mixed']
    for i, (op, r, s, mesh) in enumerate(fixtures(args.fresh)):
        if not mesh.valid():
            raise ValueError('invalid fixture')
        old, new = (measure(path, op, mesh) for path in [args.binary, args.control])
        if args.fresh in ('ripple', 'barrel') and op == 'hull' and old and old[-1] > 0:
            op = 'hull-deficit'
        if not healthy(op, mesh, new):
            raise ValueError(('control failed', op, old, new))
        if not retained(op, mesh, old):
            print('nonmatch', op, r, s, old, flush=True)
            path = args.output / f'{op}-{r}-{s}.json'
            path.write_text(json.dumps(dict(op=op, rings=r, sectors=s, initial=len(mesh.faces),
                                            source=digest((mesh,)), affected=old, control=new,
                                            runs=[], excluded='signature absent'), indent=2) + '\n')
            continue
        data = dict(op=op, rings=r, sectors=s, initial=len(mesh.faces),
                    source=digest((mesh,)), affected=old, control=new,
                    max_trials=LIMIT, max_seconds=300 if args.fresh == "barrel" else 120, runs=[])
        for method in methods[i%len(methods):] + methods[:i%len(methods)]:
            item = run(args.binary, args.control, op, r, s, mesh, method, args.fresh)
            print(op, r, s, method, item['faces'], item['trials'], item['seconds'], flush=True)
            data['runs'].append(item)
        path = args.output / f'{op}-{r}-{s}.json'
        path.write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')


if __name__ == '__main__':
    main()
