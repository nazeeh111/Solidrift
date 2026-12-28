"""Finite, oracle-guided search on indexed triangle meshes.

An edit is atomic. Disjoint directed edges map their first endpoints to
their second endpoints simultaneously. There is no intermediate mesh.
"""
from collections import Counter
from dataclasses import dataclass
from itertools import combinations
import hashlib
import json
import time

from .subsets import hull, mixed, spread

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
    if (not isinstance(edits, (list, tuple)) or not edits
            or any(not isinstance(e, (list, tuple)) or len(e) != 3
                   or any(type(i) is not int for i in e) for e in edits)):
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


def with_spread(state, signature):
    for side, mesh in enumerate(state):
        for indices in spread(mesh):
            yield {'side': side, 'hull': indices}
    yield from proposals(state, signature)


def with_subsets(state, signature):
    for side, mesh in enumerate(state):
        for indices in mixed(mesh):
            yield {'side': side, 'hull': indices}
    yield from proposals(state, signature)


def transform(state, edits):
    if isinstance(edits, dict):
        if 'joint' in edits:
            groups = edits['joint']
            if (set(edits) != {'joint'} or len(state) != 2 or not isinstance(groups, list)
                    or len(groups) != 2 or not all(isinstance(g, list) and len(g) == 4 for g in groups)):
                return None
            pair = tuple(hull(mesh, ids) for mesh, ids in zip(state, groups))
            return pair if all(pair) else None
        side = edits.get('side')
        if (set(edits) != {'side', 'hull'} or type(side) is not int
                or not 0 <= side < len(state)):
            return None
        mesh = hull(state[side], edits['hull'])
        if mesh is None:
            return None
        return state[:side] + (mesh,) + state[side+1:]
    return contract(state, edits)


def evaluate(state, edits, oracle):
    trial = transform(state, edits)
    if trial is None or not all(m.valid() for m in trial):
        return 'invalid', None
    return ('retained' if oracle(trial) else 'changed'), trial


SINGLE = 'single-directed-endpoint-v1'
PAIRS = 'one-or-two-disjoint-directed-endpoints-v1'


def edge_pairs(state):
    """Unordered pairs of directed edges with no shared operand-vertex."""
    for first, second in combinations(edges(state), 2):
        side, i, j = first
        other, u, v = second
        if side != other or (i != u and i != v and j != u and j != v):
            yield [first, second]


def audit(state, oracle, *, pairs=False):
    """Exhaust the requested neighborhood or return a smaller witness."""
    if not all(m.valid() for m in state) or not oracle(state):
        raise ValueError('invalid or non-reproducing witness')
    counts = Counter()
    for edge in edges(state):
        status, _ = evaluate(state, [edge], oracle)
        counts[status] += 1
        if status == 'retained':
            return dict(minimal=False, counterexample=list(edge), checked=dict(counts))
    result = dict(minimal=True, checked=dict(counts))
    if pairs:
        doubles = Counter()
        for moves in edge_pairs(state):
            status, _ = evaluate(state, moves, oracle)
            doubles[status] += 1
            if status == 'retained':
                result.update(minimal=False, counterexample=[list(e) for e in moves])
                break
        result['pairs'] = dict(doubles)
    return result


def candidates(state, signature, generate, pairs):
    yield from generate(state, signature)
    if pairs:
        yield from edge_pairs(state)


def search(start, signature, oracle, budget=512, generate=proposals, seconds=None, *, pairs=False):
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
        for edits in candidates(state, signature, generate, pairs):
            if trials >= budget or (seconds is not None and time.monotonic() - clock >= seconds):
                stop = 'budget'
                break
            trials += 1
            status, trial = evaluate(state, edits, oracle)
            counts[status] += 1
            if status == 'retained':
                state = trial
                record = edits if isinstance(edits, dict) else [list(e) for e in edits]
                steps.append(dict(trial=trials, edits=record,
                                  faces=size(state), sha256=digest(state)))
                break
        else:
            break
        if stop == 'budget':
            break
    return state, dict(schema_version=1, allow_hulls=generate in (with_subsets, with_spread),
                       criterion=PAIRS if pairs else SINGLE,
                       source=digest(start), signature=signature, budget=budget,
                       trials=trials, counts=dict(counts), steps=steps, stop=stop,
                       witness=[m.data() for m in state])


def same_json(a, b):
    # Python equality accepts True as 1 and False as 0 in a nested object.
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(
        b, sort_keys=True, allow_nan=False)


def verified_state(start, report, signature, oracle, *, pairs=False, joint=False):
    """Recheck geometry and execute native code at every retained state."""
    if (not isinstance(report, dict) or type(report.get('schema_version')) is not int or report['schema_version'] != 1
            or type(report.get('budget')) is not int or report['budget'] < 1
            or type(report.get('trials')) is not int
            or not 0 <= report['trials'] <= report['budget']
            or type(report.get('allow_hulls', False)) is not bool
            or not isinstance(report.get('steps'), list)):
        raise ValueError('invalid replay metadata')
    if (report.get('criterion') != (PAIRS if pairs else SINGLE) or
            not same_json(report['signature'], signature) or report['source'] != digest(start) or
            not all(m.valid() for m in start) or not oracle(start)):
        raise ValueError('source or signature mismatch')
    if report.get('allow_joint', False) is not joint:
        raise ValueError('joint edit permission mismatch')
    if joint:
        if signature.get('family') != 'float-union-omission-v1' or report.get('allow_hulls'):
            raise ValueError('unexpected joint search')
        pilot = report['pilot']
        if (not isinstance(pilot, dict) or pilot.get('allow_hulls') or
                pilot.get('allow_joint') or pilot['budget'] != report['budget'] or
                'exploration' in pilot or 'exploration' in report or 'counts' in report):
            raise ValueError('invalid pilot budget or permissions')
        verified_state(start, pilot, signature, oracle)
        stats = report['joint_counts']
        allowed = {'invalid_subset', 'wrong_side', 'admitted_subset', 'volume_filter', 'changed', 'retained'}
        if (not isinstance(stats, dict) or set(stats)-allowed or
                not all(type(n) is int and n >= 0 for n in stats.values()) or
                pilot['trials']+sum(stats.values()) != report['trials']):
            raise ValueError('inconsistent joint trial counts')
        if stats.get('retained', 0):
            step, = report['steps']
            if (stats['retained'] != 1 or step['trial'] != report['trials']
                    or not isinstance(step['edits'], dict) or 'joint' not in step['edits']):
                raise ValueError('invalid joint proposal')
        elif not same_json(report['steps'], pilot['steps']):
            raise ValueError('unexpected pilot fallback')
    compact = 'witness_sha256' in report
    if compact == ('witness' in report):
        raise ValueError('need exactly one final geometry or digest')
    if 'counts' in report:
        counts = report['counts']
        if (not isinstance(counts, dict) or set(counts)-{'invalid', 'changed', 'retained'}
                or not all(type(x) is int and x >= 0 for x in counts.values())
                or sum(counts.values()) != report['trials']
                or counts.get('retained', 0) != len(report['steps'])):
            raise ValueError('inconsistent trial counts')
    state = start
    previous = 0
    for step in report['steps']:
        if (not isinstance(step, dict) or type(step.get('trial')) is not int
                or not previous < step['trial'] <= report['trials']):
            raise ValueError('invalid trial ordinal')
        previous = step['trial']
        if isinstance(step['edits'], dict):
            permitted = joint if 'joint' in step['edits'] else report.get('allow_hulls', False)
            if not permitted:
                raise ValueError('hull replacement not enabled')
        status, state = evaluate(state, step['edits'], oracle)
        if (status != 'retained' or type(step['faces']) is not int or size(state) != step['faces']
                or (not compact or 'sha256' in step) and digest(state) != step['sha256']):
            raise ValueError('invalid step or failure drift')
    if compact:
        if digest(state) != report['witness_sha256']:
            raise ValueError('witness digest mismatch')
    elif not same_json(report['witness'], [m.data() for m in state]):
        raise ValueError('witness mismatch')
    if 'exploration' in report:
        from .orders import verify_accounting
        verify_accounting(report, start, state)
    elif 'counts' not in report and not joint:
        # The first schema-1 Blender record predates search metadata.
        # It still has to replay every accepted state and its full audit.
        if 'allow_hulls' in report or 'stop' in report or compact:
            raise ValueError('missing trial counts')
    result = audit(state, oracle, pairs=pairs)
    if not same_json(result, report['audit']):
        raise ValueError('audit mismatch')
    return state, result


def replay(start, report, signature, oracle, *, pairs=False, joint=False):
    return verified_state(start, report, signature, oracle, pairs=pairs, joint=joint)[1]
