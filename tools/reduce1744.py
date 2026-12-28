"""Reduce a published failure without copying the source geometry into the log."""
import json
import sys
from pathlib import Path

from solidrift.artifact import capture
from solidrift.io import MAX_INPUT_BYTES
from solidrift.roundtrip import prepare, read_pair, observe, obj
from solidrift.shrink import search, audit, replay, digest, size

ORIGINALS = ('74fa999f6614f7649604414557a8c5dd425f08eb96fa7d4f2fef091b8b675c93',
             'ce8fcc8eb600b2ece25094e0fdc68d3de7287ce6e6f39c8450899529ab2c9489')


def main(a, b, affected, fixed):
    import hashlib
    raw = [capture(f, MAX_INPUT_BYTES) for f in (a, b)]
    if tuple(hashlib.sha256(f).hexdigest() for f in raw) != ORIGINALS:
        raise ValueError('originals changed')
    source, signature, oracle = prepare(raw, affected, fixed)
    print('roundtrip baseline', digest(source), json.dumps(signature), flush=True)
    final, report = search(source, signature, oracle, 1200)
    print('roundtrip search', size(source), size(final), report['trials'], report['counts'], flush=True)
    for step in report['steps']:
        print('roundtrip step', step['trial'], json.dumps(step['edits'], separators=(',', ':')))
    report['audit'] = audit(final, oracle)
    print('roundtrip audit', digest(final), json.dumps(report['audit']), flush=True)
    replay(source, report, signature, oracle)
    payloads = [obj(m, h) for m, h in zip(final, read_pair(raw)[1])]
    for name, engine in [('affected', affected), ('control', fixed)]:
        print('roundtrip result', name, json.dumps(observe(engine, payloads, False)[0]))


if __name__ == '__main__':
    main(*sys.argv[1:])
