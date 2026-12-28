"""Alternative contraction orders. All produce ordinary replayable edits."""
from collections import Counter, defaultdict
from fractions import Fraction
import math
import re
from random import Random

from .guard import cross, dot, sub
from .shrink import PAIRS, SINGLE, chunks, digest, edges, length, matching, proposals, search, size


def block_size(round_number, count):
    """Zhang et al., arXiv:2408.04735, Algorithm 2. Prefer the smaller tied block."""
    p = Fraction(1, 10) * Fraction(1582, 1000)**round_number
    if p >= Fraction(1, 2):
        return 1
    return max(range(1, count+1), key=lambda k: k*(1-p)**k)


def quadrics(state):
    """Rank both endpoint choices by error at the surviving coordinates."""
    planes = defaultdict(list)
    for side, m in enumerate(state):
        for face in m.faces:
            a, b, c = (m.vertices[i] for i in face)
            n = cross(sub(b, a), sub(c, a))
            denom = dot(n, n)
            if denom == 0 or not math.isfinite(denom):
                # The exact validity gate can admit geometry below the
                # resolution of a floating-point priority heuristic.
                continue
            for i in face:
                planes[side, i].append((n, a, denom))

    def key(edge):
        s, i, j = edge
        v = state[s].vertices[j]
        error = math.fsum(dot(n, sub(v, a))**2/d for n, a, d in planes[s, i])
        return error, length(state, edge), edge
    return sorted(edges(state), key=key)


def shortest(state):
    return sorted(edges(state), key=lambda e: (length(state, e), e))


def counter_groups(current, order=shortest):
    """Adapt CDD to a dynamic list of disjoint edges.

    The caller updates current() only on success. Each round keeps disjoint
    pairs in the original indexing. Translate endpoints only when emitting
    a group. A new matching begins after a productive pass.
    """
    while True:
        origin = current()
        ordered = order(origin)
        remaining = list(matching(ordered))
        deleted = [set() for _ in origin]
        step = 0
        while remaining:
            width = block_size(step, len(remaining))
            failed = []
            for i in range(0, len(remaining), width):
                group = remaining[i:i+width]
                before = current()

                def compact(s, j):
                    return j - sum(k < j for k in deleted[s])

                yield [(s, compact(s, x), compact(s, y)) for s, x, y in group]
                if before is current():
                    failed.extend(group)
                else:
                    for s, x, _ in group:
                        deleted[s].add(x)
            if width == 1:
                break
            step += 1
            remaining = failed
        if current() is not origin:
            continue
        for edge in ordered:
            yield [edge]
            if current() is not origin:
                break
        else:
            return


class CounterOrder:
    """Preserve the round across accepted groups while search restarts."""

    def __init__(self, order=shortest):
        self.state = None
        self.schedule = counter_groups(lambda: self.state, order)

    def __call__(self, state, signature):
        self.state = state
        # Keep the scheduler alive if the consumer closes this invocation.
        for group in self.schedule:
            yield group


def batched(order):
    def generate(state, signature):
        items = order(state)
        batch = list(matching(items))
        yield from chunks(batch)
        tried = set(batch)
        for edge in items:
            if edge not in tried:
                yield [edge]
    return generate


def strategies():
    yield 'counter', CounterOrder()
    yield 'quadrics', batched(quadrics)
    yield 'counter-quadrics', CounterOrder(quadrics)
    yield 'guided', proposals
    for i in range(12):
        rng = Random(1744+i)

        def ordered(state, rng=rng, mode=i%3):
            if mode == 0:
                items = list(edges(state))
                rng.shuffle(items)
                return items
            if mode == 1:
                return sorted(edges(state), key=lambda e: (length(state, e)*rng.uniform(.5, 1.5), e))
            # Preserve broad quadric priorities but vary nearby choices.
            ranked = quadrics(state)
            keys = [(j+rng.uniform(0, 16), e) for j, e in enumerate(ranked)]
            return [e for _, e in sorted(keys)]
        yield f'variation-{i}', (CounterOrder(ordered) if i % 2 == 0 else batched(ordered))


def multistart(start, signature, oracle, budget, *, pairs=False, observe=None):
    """Try independent descents, keep the smallest path, debit all proposals."""
    if type(budget) is not int or budget < 1:
        raise ValueError('expected positive candidate budget')
    best = None
    attempts, totals = [], Counter()
    used = 0
    for label, generate in strategies():
        end, report = search(start, signature, oracle, min(3000, budget-used), generate)
        used += report['trials']
        totals.update(report['counts'])
        attempt = dict(order=label, trials=report['trials'], faces=size(end), final=digest(end))
        attempts.append(attempt)
        if observe is not None:
            observe(attempt)
        if best is None or size(end) < size(best[0]):
            best = end, report, label
        if used == budget or size(best[0]) == 4*len(start):
            break
    state, winner, label = best
    if pairs and used < budget and size(state) > 4*len(start):
        state, tail = search(state, signature, oracle, budget-used, pairs=True)
        for step in tail['steps']:
            step['trial'] += used
        winner['steps'].extend(tail['steps'])
        winner['witness'] = tail['witness']
        used += tail['trials']
        totals.update(tail['counts'])
        attempts.append(dict(order='finish-pairs', trials=tail['trials'],
                             faces=size(state), final=digest(state)))
    # Trial ordinals refer to the full run. Counts of retained steps in a
    # replay trace describe just the winning descent, so keep experimental
    # totals in a separate field.
    prior = next(k for k, a in enumerate(attempts) if a['order'] == label)
    offset = sum(a['trials'] for a in attempts[:prior])
    for step in winner['steps']:
        if step['trial'] <= winner['trials']:
            step['trial'] += offset
    del winner['counts']
    winner.update(criterion=PAIRS if pairs else SINGLE, budget=budget, trials=used,
                  stop='budget' if used == budget else 'finished',
                  exploration=dict(selected=label, attempts=attempts, totals=dict(totals)))
    return state, winner


def verify_accounting(report, start, final):
    """Check internal consistency, not the outcomes of unselected searches."""
    route = report['exploration']
    if not isinstance(route, dict) or 'counts' in report or report.get('allow_hulls'):
        raise ValueError('invalid exploration record')
    totals, attempts = route['totals'], route['attempts']
    if (not isinstance(attempts, list) or not attempts or
            not isinstance(totals, dict) or set(totals)-{'invalid', 'changed', 'retained'} or
            not all(type(x) is int and x >= 0 for x in totals.values()) or
            sum(totals.values()) != report['trials'] or
            totals.get('retained', 0) < len(report['steps'])):
        raise ValueError('inconsistent exploration totals')
    tail = attempts[-1].get('order') == 'finish-pairs' if isinstance(attempts[-1],dict) else False
    descents = attempts[:-1] if tail else attempts
    names = [label for label, _ in strategies()]
    if not 1 <= len(descents) <= len(names):
        raise ValueError('unexpected number of starts')
    for i, attempt in enumerate(attempts):
        if (not isinstance(attempt, dict) or
                (i < len(descents) and attempt['order'] != names[i]) or
                type(attempt['trials']) is not int or attempt['trials'] < 0 or
                (i < len(descents) and attempt['trials'] > 3000) or
                type(attempt['faces']) is not int or attempt['faces'] % 2 or
                not 4*len(start) <= attempt['faces'] <= size(start) or
                not isinstance(attempt['final'], str) or
                not re.fullmatch('[a-f0-9]{64}', attempt['final'])):
            raise ValueError('invalid descent')
    chosen = min(descents, key=lambda a: a['faces'])
    if (route['selected'] != chosen['order'] or
            sum(a['trials'] for a in attempts) != report['trials']):
        raise ValueError('wrong descent or trial count')
    first = sum(a['trials'] for a in descents[:descents.index(chosen)])
    end = first + chosen['trials']
    last = sum(a['trials'] for a in descents)
    faces, identity = size(start), digest(start)
    for step in report['steps']:
        if first < step['trial'] <= end:
            faces, identity = step['faces'], step['sha256']
        elif not (tail and step['trial'] > last):
            raise ValueError('accepted step outside selected descent')
    if (faces,identity) != (chosen['faces'],chosen['final']):
        raise ValueError('selected endpoint mismatch')
    if tail and (attempts[-1]['faces'] != size(final) or attempts[-1]['final'] != digest(final)):
        raise ValueError('pair search endpoint mismatch')
