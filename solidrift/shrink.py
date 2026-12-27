"""Finite, oracle-guided search on indexed triangle meshes.

An edit is atomic. Disjoint directed edges map their first endpoints to
their second endpoints simultaneously. There is no intermediate mesh.
"""
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import time

from .gate import check_exact


@dataclass(frozen=True)
class Mesh:
    vertices: tuple
    faces: tuple

    @classmethod
    def read(cls, data):
        return cls(tuple(map(tuple, data['vertices'])), tuple(map(tuple, data['faces'])))

    def data(self):
        return dict(vertices=list(map(list, self.vertices)), faces=list(map(list, self.faces)))

    def valid(self):
        return check_exact(self.vertices, self.faces)['valid']


def digest(state):
    raw = json.dumps([m.data() for m in state], separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def edges(state):
    for side, mesh in enumerate(state):
        pairs = {(i, j) for face in mesh.faces for i in face for j in face if i != j}
        for i, j in sorted(pairs):
            yield side, i, j


def contract(state, edits):
    """Return None for a non-matching, non-edge or non-closed candidate."""
    if not edits or any(type(i) is not int for e in edits for i in e):
        return None
    legal = set(edges(state))
    touched = set()
    maps = [{} for _ in state]
    for side, i, j in edits:
        if (side, i, j) not in legal or (side, i) in touched or (side, j) in touched:
            return None
        touched.update(((side, i), (side, j)))
        maps[side][i] = j
    result = []
    for m, mapping in zip(state, maps):
        if not mapping:
            result.append(m)
            continue
        keep = [i for i in range(len(m.vertices)) if i not in mapping]
        if len(keep) < 4:
            return None
        index = {i: k for k, i in enumerate(keep)}
        index.update({a: index[b] for a, b in mapping.items()})
        faces = [tuple(index[i] for i in face) for face in m.faces]
        faces = tuple(f for f in faces if len(set(f)) == 3)
        if len(m.faces) - len(faces) != 2 * len(mapping):
            return None
        if len(set(tuple(sorted(f)) for f in faces)) != len(faces):
            return None
        result.append(Mesh(tuple(m.vertices[i] for i in keep), faces))
    return tuple(result)


def size(state):
    return sum(len(m.faces) for m in state)


def length(state, edge):
    s, i, j = edge
    v = state[s].vertices
    return sum((a - b) ** 2 for a, b in zip(v[i], v[j]))


def matching(order):
    used = set()
    for s, i, j in order:
        if (s, i) not in used and (s, j) not in used:
            yield s, i, j
            used.update(((s, i), (s, j)))


def chunks(batch):
    """Try both halves before descending into smaller pieces."""
    level = [batch] if batch else []
    while level:
        yield from level
        level = [p for b in level if len(b) > 1 for p in (b[:len(b)//2], b[len(b)//2:])]


def proposals(state, signature):
    # If a point must occur on the changed patch, deleting it cannot succeed.
    # A membership probe is only a priority hint, never a locked vertex.
    protected = set(map(tuple, signature.get('patch', [])))
    point = signature.get('probe')

    def score(e):
        s, i, j = e
        a, b = (state[s].vertices[k] for k in (i, j))
        dist = sum((x - y)**2 for x, y in zip(a, point)) if point else 0
        return (b not in protected, length(state, e) / (1 + dist), e)

    # Contract independent low-valence stars before large mixed matchings.
    degree = Counter((s, i) for s, i, j in edges(state))
    order = sorted((e for e in edges(state)
                    if state[e[0]].vertices[e[1]] not in protected), key=score)
    stars = list(matching(e for e in order if degree[e[:2]] == 3))
    if len(stars) > 1:
        yield stars
    batch = list(matching(order))
    yield from chunks(batch)
    selected = set(batch)
    for edge in order:
        if edge not in selected:
            yield [edge]


def evaluate(state, edits, oracle):
    trial = contract(state, edits)
    if trial is None or not all(m.valid() for m in trial):
        return 'invalid', None
    return ('retained' if oracle(trial) else 'changed'), trial


def audit(state, oracle):
    """No heuristic, cached native result, budget truncation or batch moves."""
    if not all(m.valid() for m in state) or not oracle(state):
        raise ValueError('invalid or non-reproducing witness')
    counts = Counter()
    for edge in edges(state):
        status, _ = evaluate(state, [edge], oracle)
        counts[status] += 1
        if status == 'retained':
            return dict(minimal=False, counterexample=list(edge), checked=dict(counts))
    return dict(minimal=True, checked=dict(counts))


def search(start, signature, oracle, budget=512, generate=proposals, seconds=None):
    if type(budget) is not int or budget < 1:
        raise ValueError('expected positive candidate budget')
    if not start or not all(m.valid() for m in start):
        raise ValueError('input must consist of valid single shells')
    if not oracle(start):
        raise ValueError('input does not reproduce requested signature')
    clock = time.monotonic()
    state = start
    steps, counts = [], Counter()
    trials = 0
    stop = 'exhausted'
    while True:
        for edits in generate(state, signature):
            if trials >= budget or (seconds is not None and time.monotonic() - clock >= seconds):
                stop = 'budget'
                break
            trials += 1
            status, trial = evaluate(state, edits, oracle)
            counts[status] += 1
            if status == 'retained':
                state = trial
                steps.append(dict(trial=trials, edits=[list(e) for e in edits],
                                  faces=size(state), sha256=digest(state)))
                break
        else:
            break
        if stop == 'budget':
            break
    return state, dict(schema_version=1, criterion='single-directed-endpoint-v1',
                       source=digest(start), signature=signature, budget=budget,
                       trials=trials, counts=dict(counts), steps=steps, stop=stop,
                       witness=[m.data() for m in state])


def replay(start, report, signature, oracle):
    """Recheck geometry and execute native code at every retained state."""
    if (report.get('criterion') != 'single-directed-endpoint-v1' or
            report['signature'] != signature or report['source'] != digest(start) or
            not all(m.valid() for m in start) or not oracle(start)):
        raise ValueError('source or signature mismatch')
    state = start
    for step in report['steps']:
        status, state = evaluate(state, step['edits'], oracle)
        if status != 'retained' or digest(state) != step['sha256'] or size(state) != step['faces']:
            raise ValueError('invalid step or failure drift')
    if report['witness'] != [m.data() for m in state]:
        raise ValueError('witness mismatch')
    result = audit(state, oracle)
    if result != report['audit']:
        raise ValueError('audit mismatch')
    return result
