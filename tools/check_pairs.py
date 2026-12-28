"""Check the stronger disjoint-pair criterion starting at an archived witness."""
import json
from pathlib import Path
import sys

from solidrift.artifact import capture
from solidrift.defects import blender_case, blender_oracle
from solidrift.io import MAX_INPUT_BYTES
from solidrift.roundtrip import prepare
from solidrift.shrink import Mesh, audit, digest, replay, search, size, verified_state


def main(case, *args):
    root = Path(__file__).resolve().parents[1]/'examples'/case
    if case == 'issue1744':
        a, b, before, fixed = args
        raw = [capture(f, MAX_INPUT_BYTES) for f in (a,b)]
        start, signature, oracle = prepare(raw, before, fixed)
        trace = json.loads((root/'recipe.json').read_bytes())
    elif case == 'omission':
        start, signature = blender_case()
        oracle = blender_oracle(signature)
        trace = json.loads((root/'trace.json').read_bytes())
    else:
        raise ValueError('unknown case')
    state, _ = verified_state(start, trace, signature, oracle)
    extra = audit(state, oracle, pairs=True)
    print('pair check', case, size(state), json.dumps(extra), flush=True)
    if not extra['minimal']:
        final, report = search(state, signature, oracle, budget=30000, pairs=True)
        report['audit'] = audit(final, oracle, pairs=True)
        replay(state, report, signature, oracle, pairs=True)
        for step in report['steps']:
            print('pair extension', case, json.dumps(step), flush=True)
        print('pair endpoint', case, size(final), digest(final), json.dumps(report['audit']))


if __name__ == '__main__':
    main(*sys.argv[1:])
