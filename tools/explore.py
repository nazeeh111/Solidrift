"""Check a multi-start path and log only its index transformations and measurements."""
import json
import sys

from solidrift.artifact import capture
from solidrift.defects import blender_case, blender_oracle
from solidrift.io import MAX_INPUT_BYTES
from solidrift.orders import multistart
from solidrift.roundtrip import export, prepare
from solidrift.shrink import audit, digest, replay, size


def main(case, *args):
    if case == 'issue1744':
        a, b, old, new = args
        raw = [capture(f, MAX_INPUT_BYTES) for f in (a,b)]
        start, sig, oracle = prepare(raw, old, new)
    elif case == 'omission':
        start, sig = blender_case()
        oracle = blender_oracle(sig)
    else:
        raise ValueError('unknown case')
    end, trace = multistart(start, sig, oracle, 30000, pairs=True,
                            observe=lambda r: print('attempt', case, r, flush=True))
    trace['audit'] = audit(end, oracle, pairs=True)
    print('selected', case, size(end), trace['audit'], flush=True)
    if case == 'issue1744':
        trace['measurements'] = export(end, raw, sig, old, new)[2]
    trace.pop('witness')
    trace['witness_sha256'] = digest(end)
    replay(start, trace, sig, oracle, pairs=True)
    for step in trace.pop('steps'):
        print('retained edit', case, json.dumps(step, separators=(',', ':')))
    print('selected path', case, json.dumps(trace, separators=(',', ':')))


if __name__ == '__main__':
    main(*sys.argv[1:])
