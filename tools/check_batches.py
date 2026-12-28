"""Exhaust simultaneous disjoint endpoint contractions of a small mesh pair.

Use two independent enumerations per operand. Compare the candidate geometry
and admission result for each before any native call. Invalid operands can
be counted without pairing them with each possible opposite operand.
"""
from collections import Counter
from itertools import combinations, product
import json
from pathlib import Path
import sys

from solidrift.shrink import contract, digest, edges, size
from tools.check_witness import certificate


def matchings(mesh):
    """Partition by the fate of the least available vertex."""
    neighbors = {i: set() for i in range(len(mesh.vertices))}
    for _, i, j in edges((mesh,)):
        neighbors[i].add(j)

    def visit(remaining):
        if not remaining:
            yield ()
            return
        i = min(remaining)
        rest = remaining-{i}
        yield from visit(rest)
        for j in sorted(neighbors[i] & rest):
            for tail in visit(rest-{j}):
                yield ((i, j),) + tail
                yield ((j, i),) + tail

    yield from visit(set(neighbors))


def oriented_subsets(mesh):
    """Combinations of undirected edges followed by all orientations."""
    unordered = sorted({e for face in mesh.faces for e in combinations(sorted(face), 2)})
    for k in range(1 + len(mesh.vertices)//2):
        for group in combinations(unordered, k):
            if len(set(x for e in group for x in e)) != 2*k:
                continue
            yield from product(*((e, e[::-1]) for e in group))


def project(mesh, group):
    removed = dict(group)
    kept = [i for i in range(len(mesh.vertices)) if i not in removed]
    index = {old: i for i, old in enumerate(kept)}
    mapped = [tuple(index[removed.get(i, i)] for i in face) for face in mesh.faces]
    return (tuple(mesh.vertices[i] for i in kept), tuple(f for f in mapped if len(set(f)) == 3))


def classify(mesh):
    if len(mesh.vertices) > 9:
        raise ValueError('audit is bounded to at most nine vertices per operand')
    pending = set(oriented_subsets(mesh))
    counts = Counter()
    valid = []
    for group in matchings(mesh):
        pending.remove(group)
        counts[len(group)] += 1
        independent = project(mesh, group)
        allowed = certificate(independent) is not None
        candidate = contract((mesh,), [(0,i,j) for i,j in group]) if group else (mesh,)
        if allowed != bool(candidate and candidate[0].valid()):
            raise ValueError(('inconsistent geometry admission', group))
        if allowed:
            m, = candidate
            if (m.vertices, m.faces) != independent:
                raise ValueError(('inconsistent reindexing', group))
            valid.append((group, m))
    if pending:
        raise ValueError('incomplete enumeration')
    return counts, valid


def census(state, predicate):
    if len(state) != 2 or not all(m.valid() for m in state) or not predicate(state):
        raise ValueError('not a valid reproducer')
    (left, a), (right, b) = map(classify, state)
    total = Counter()
    for i, j in product(left, right):
        if i+j:
            total[i+j] += left[i]*right[j]
    accepted = Counter(len(x)+len(y) for (x, _), (y, _) in product(a, b) if x or y)
    print('eligible move counts', json.dumps({'all':total, 'valid':accepted}), flush=True)
    if sum(accepted.values()) > 100000:
        raise ValueError('too many native tests for this exhaustive check')
    checked = Counter()
    # Largest edits first, in fixed order.
    for width in sorted(total, reverse=True):
        for (x, m), (y, n) in product(a,b):
            if len(x)+len(y) != width:
                continue
            checked[width] += 1
            if predicate((m,n)):
                step = [[0,i,j] for i,j in x] + [[1,i,j] for i,j in y]
                return dict(minimal=False, counterexample=step, final=digest((m,n)),
                            size=size((m,n)), queried=dict(checked))
    if checked != accepted:
        raise ValueError('missing queries')
    return dict(minimal=True, all=dict(total), invalid=dict(total-checked), changed=dict(checked))


def main(directory, before, fixed):
    files = [Path(directory)/name for name in ('A.obj','B.obj')]
    raw = [p.read_bytes() for p in files]
    # Use the original anchor pair and gain for the predicate, even when
    # the reduced intersection has a different largest changed triangle.
    from solidrift.roundtrip import read_pair, obj, observe, defect, stable
    recipe = json.loads((Path(__file__).resolve().parents[1]/'examples/issue1744/compact.json').read_bytes())
    state, hints = read_pair(raw)
    if digest(state) != recipe['witness_sha256']:
        raise ValueError('wrong witness')

    def predicate(pair):
        data = [obj(m,h) for m,h in zip(pair,hints)]
        old, boundary = observe(before, data)
        if defect(pair, old, boundary, recipe['signature']) is None:
            return False
        control, _ = observe(fixed, data, False)
        return stable(pair, old, control)

    result = census(state, predicate)
    print('full batch audit', json.dumps(result, sort_keys=True), flush=True)
    path = Path(__file__).resolve().parents[1]/'examples/issue1744/batches.json'
    if json.loads(json.dumps(result)) != json.loads(path.read_bytes()):
        raise ValueError('different endpoint audit')


if __name__ == '__main__':
    main(*sys.argv[1:])
