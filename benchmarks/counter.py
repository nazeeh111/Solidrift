"""Counter-based delta debugging on disjoint endpoint contractions.

Adapted from Algorithm 2 of Zhang et al., arXiv:2408.04735. The ordered
matching is the list of deletable elements. Realizing one deletion contracts
its edge. Simultaneous disjoint maps commute, so original indices suffice
throughout a pass. The caller updates current() iff it accepted the trial.
"""
from solidrift.shrink import contract, edges, length, matching


def block_size(round_number, count):
    # Exact arithmetic resolves the tie between 9 and 10 in round 0.
    from fractions import Fraction
    p = Fraction(1, 10) * Fraction(1582, 1000)**round_number
    if p >= Fraction(1, 2):
        return 1
    return max(range(1, count + 1), key=lambda k: k * (1-p)**k)


def counter_order(current):
    while True:
        origin = current()
        order = sorted(edges(origin), key=lambda e: (length(origin, e), e))
        remaining = list(matching(order))
        accepted = []
        round_number = 0
        while remaining:
            size = block_size(round_number, len(remaining))
            rejected = []
            for i in range(0, len(remaining), size):
                group = remaining[i:i+size]
                trial = contract(origin, accepted+group)
                yield trial
                if trial is not None and current() is trial:
                    accepted.extend(group)
                else:
                    rejected.extend(group)
            remaining = rejected
            round_number += 1
            if size == 1:
                break
        if accepted:
            continue
        for e in order:
            trial = contract(origin, [e])
            yield trial
            if trial is not None and current() is trial:
                break
        else:
            return
