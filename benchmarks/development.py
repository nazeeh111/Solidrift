"""Compare strategy transfer back to both development pairs. No holdout claim."""
import argparse
from collections import Counter
from itertools import zip_longest
import json
from pathlib import Path
from time import monotonic

from solidrift.artifact import capture
from solidrift.defects import blender_case, blender_oracle
from solidrift.gate import clear_cache
from solidrift.io import MAX_INPUT_BYTES
from solidrift.roundtrip import prepare
from solidrift.shrink import (chunks, contract, digest, edges, length, matching, proposals,
                              size, transform, with_spread)
from .counter import counter_order
from .models import optimized
from .run import costs, ddmin

METHODS = ('guided', 'ddmin', 'qem', 'batch-qem', 'cdd', 'meshoptimizer', 'spread')
LIMIT = 2500


def candidates(state, signature, method, binary):
    if method in ('guided', 'spread'):
        generate = proposals if method == 'guided' else with_spread
        for edits in generate(state, signature):
            yield transform(state, edits)
        return
    if method == 'meshoptimizer':
        streams = [optimized(binary, (mesh,)) for mesh in state]
        for group in zip_longest(*streams):
            for side, trial in enumerate(group):
                if trial is not None:
                    yield state[:side] + trial + state[side+1:]
        return
    if method == 'ddmin':
        order = sorted(edges(state), key=lambda e: (length(state, e), e))
    elif method in ('qem', 'batch-qem'):
        keys = [costs(mesh) for mesh in state]
        order = sorted(edges(state), key=lambda e: (*keys[e[0]]((0, e[1], e[2]))[:2], e))
    else:
        raise ValueError('unknown method')
    if method in ('ddmin', 'batch-qem'):
        batch = list(matching(order))
        for group in (ddmin if method == 'ddmin' else chunks)(batch):
            yield contract(state, group)
    for edge in order:
        yield contract(state, [edge])


def evaluate(source, signature, oracle, method, binary, limit=LIMIT):
    if not all(m.valid() for m in source) or not oracle(source):
        raise ValueError('source failed control')
    clear_cache()
    start = monotonic()
    state = source
    cdd = counter_order(lambda: state) if method == 'cdd' else None
    path = []
    counts = Counter()
    trials = 0
    while trials < limit:
        seq = cdd if cdd is not None else candidates(state, signature, method, binary)
        prior = state
        while trials < limit:
            try:
                trial = next(seq)
            except StopIteration:
                break
            trials += 1
            if not trial or size(trial) >= size(state) or not all(m.valid() for m in trial):
                counts['invalid'] += 1
            elif not oracle(trial):
                counts['changed'] += 1
            else:
                state = trial
                counts['kept'] += 1
                path.append([trials, size(state)])
            if monotonic()-start >= 900:
                raise TimeoutError('discard incomplete comparison')
            if prior is not state:
                break
        if state is prior:
            break
    if not all(m.valid() for m in state) or not oracle(state):
        raise ValueError('failed native confirmation')
    return dict(method=method, trials=trials, counts=dict(counts), path=path,
                final=digest(state), faces=size(state))


def score(initial, path, limit=LIMIT):
    faces, total, previous = initial, 0, 1
    for trial, now in path:
        if not (previous <= trial <= limit and 8 <= now < faces and now % 2 == 0):
            raise ValueError('malformed reduction curve')
        total += (trial-previous)*faces
        previous, faces = trial, now
    return 100 * (total + (limit+1-previous)*faces) / (initial*limit)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', choices=('omission','issue1744'))
    parser.add_argument('meshopt', type=Path)
    parser.add_argument('inputs', type=Path, nargs='*')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.case == 'omission':
        if args.inputs:
            parser.error('use the bundled operands for this comparison')
        state, signature = blender_case()
        oracle = blender_oracle(signature)
    else:
        if len(args.inputs) != 4:
            parser.error('expected A B AFFECTED CONTROL')
        a, b, old, new = args.inputs
        raw = [capture(file, MAX_INPUT_BYTES) for file in (a,b)]
        state, signature, oracle = prepare(raw, old, new)
    expected = 'recipe.json' if args.case == 'issue1744' else 'trace.json'
    root = Path(__file__).resolve().parents[1]
    archive = json.loads((root/'examples'/args.case/expected).read_bytes())
    if digest(state) != archive['source'] or signature != archive['signature']:
        raise ValueError('source or predicate mismatch')
    result = dict(case=args.case, source=digest(state), initial=size(state), limit=LIMIT, runs=[])
    print('pair source', args.case, result['source'], result['initial'])
    for method in METHODS:
        row = evaluate(state, signature, oracle, method, args.meshopt)
        print('pair result', args.case, json.dumps(row, separators=(',', ':')), flush=True)
        print('pair score', args.case, method, round(score(size(state), row['path']), 4), row['faces'])
        result['runs'].append(row)
    if args.verify:
        prior = root/'benchmarks/results/development'/(args.case+'.json')
        if json.loads(prior.read_bytes()) != result:
            raise ValueError('development controls changed')
        print('all seven development curves agree', args.case)


if __name__ == '__main__':
    main()
