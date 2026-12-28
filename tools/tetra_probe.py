"""Try joint tetrahedral subsets near the endpoint of a known path.

The probes are research candidates. A candidate is an atomic simultaneous
replacement of both original meshes, without accepting intermediate states.
"""
from itertools import combinations, product
import json
from pathlib import Path

from solidrift.defects import blender_case, blender_oracle, volume, membership
from solidrift.shrink import Mesh, digest
from solidrift.subsets import hull
from tools.compare_blender import contacts


def groups(source, witness, budget):
    """Enumerate retained subsets, then replacements at increasing Hamming distance."""
    preferred = [source.vertices.index(p) for p in witness.vertices]
    others = sorted(set(range(len(source.vertices)))-set(preferred))
    for n in range(budget+1):
        for kept in combinations(preferred, 4-n):
            for added in combinations(others, n):
                subset = list(kept+added)
                candidate = hull(source, subset)
                if candidate and candidate.valid():
                    yield n, subset, candidate


def main():
    path = Path('examples/omission/compact/trace.json')
    witness = tuple(map(Mesh.read, json.loads(path.read_bytes())['witness']))
    original, signature = blender_case()
    oracle = blender_oracle(signature)
    assert oracle(original) and oracle(witness)
    a, b = original
    tries = calls = 0
    by_cost = [{}, {}]
    for side, mesh in enumerate(original):
        for cost, ids, shape in groups(mesh, witness[side], 2):
            if membership(shape, signature['probe']) == side:
                by_cost[side].setdefault(cost, []).append((ids, shape, volume(shape)))
        print('groups', side, [(k,len(v)) for k,v in by_cost[side].items()], flush=True)
    for n in range(5):
        for x, y in product(range(3), repeat=2):
            if x+y != n:
                continue
            for i, left, l in by_cost[0].get(x, ()):
                for j, right, r in by_cost[1].get(y, ()):
                    tries += 1
                    if r < 1.1*l:
                        continue
                    calls += 1
                    if calls > 20000:
                        print('native cap', tries, calls-1)
                        return
                    if oracle((left,right)):
                        print('joint candidate', tries, calls, i, j, digest((left,right)), contacts((left,right)))
                        return
    print('no match', tries, calls)


if __name__ == '__main__':
    main()
