"""Search for a two-tetrahedron probe failure from a verified pilot reduction.

Both tetrahedra use original coordinates. They replace the original operands
simultaneously. No state combines one new operand with one old operand.
"""
from collections import Counter
from itertools import combinations, product

from .defects import membership, volume
from .orders import CounterOrder
from .shrink import PAIRS, SINGLE, audit, digest, search, size
from .subsets import hull


def nearby(source, seed, distance):
    """Choose four indices, exactly distance of them outside the pilot."""
    kept = [source.vertices.index(point) for point in seed.vertices]
    others = sorted(set(range(len(source.vertices))) - set(kept))
    for common in combinations(kept, 4-distance):
        for new in combinations(others, distance):
            yield list(common+new)


def attempt(start, seed, point, oracle, budget):
    candidates = [{}, {}]
    counts = Counter()
    used = 0
    for distance in range(5):
        for a, b in product(range(3), repeat=2):
            if a+b != distance:
                continue
            for side, d in enumerate((a,b)):
                if d in candidates[side]:
                    continue
                options = candidates[side][d] = []
                for ids in nearby(start[side], seed[side], d):
                    if used >= budget:
                        return None, counts
                    used += 1
                    m = hull(start[side], ids)
                    if m is None or not m.valid():
                        counts['invalid_subset'] += 1
                    elif membership(m, point) != side:
                        counts['wrong_side'] += 1
                    else:
                        options.append((ids, m, volume(m)))
                        counts['admitted_subset'] += 1
            for left, right in product(candidates[0][a], candidates[1][b]):
                if used >= budget:
                    return None, counts
                used += 1
                if right[2] < 1.1*left[2]:
                    counts['volume_filter'] += 1
                    continue
                pair = left[1], right[1]
                if oracle(pair):
                    counts['retained'] += 1
                    return (pair, {'joint': [left[0], right[0]]}), counts
                counts['changed'] += 1
    return None, counts


def minimize(start, signature, oracle, budget, *, pairs=False):
    if len(start) != 2 or signature.get('family') != 'float-union-omission-v1':
        raise ValueError('joint tetrahedral search requires the fixed-point union predicate')
    seed, pilot = search(start, signature, oracle, budget, CounterOrder())
    result, counts = None, Counter()
    if size(seed) > 8 and all(len(m.vertices) > 4 for m in start):
        result, counts = attempt(start, seed, signature['probe'], oracle, budget-pilot['trials'])
    used = pilot['trials'] + sum(counts.values())
    if result:
        final, edits = result
        steps = [dict(trial=used, edits=edits, faces=8, sha256=digest(final))]
        stop = 'lower-bound'
    else:
        final, steps = seed, pilot['steps']
        stop = 'lower-bound' if size(seed) == 8 else ('budget' if used == budget else 'finished')
    pilot['audit'] = audit(seed, oracle)
    return final, dict(schema_version=1, allow_hulls=False, allow_joint=True,
                       criterion=PAIRS if pairs else SINGLE, budget=budget, trials=used,
                       source=digest(start), signature=signature, steps=steps,
                       stop=stop, pilot=pilot, joint_counts=dict(counts),
                       witness=[m.data() for m in final])
