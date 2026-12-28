# Manifold 1781 · Conflicting normals after reflection

The [report](https://github.com/elalish/manifold/issues/1781) reflects a sphere with smooth vertex normals in x. We compare the direct parent of [the correction](https://github.com/elalish/manifold/pull/1784) with the correction itself. The supplied [C++ test](regression.cpp) has just four vertices and four triangles. No Python or fixture files are needed once compiled.

| Case | Before mirror | After mirror on parent | After fix |
|---|---:|---:|---:|
| Original 32-segment sphere | 258 | 1,536 | 258 |
| Reduced tetrahedron | 4 | 12 | 4 |

Counts are property vertices in the public mesh export. The position set, volume and triangle count are controlled separately. At every position in the reduced mirror, several incompatible normals appear on the parent. The correction reflects each position and its normal together.

## Reproduce

From a fresh repository checkout, use a C++20 compiler, git and Python 3.10 or later. The two affected API revisions are pinned. The inputs are the upstream unit sphere constructor and its [serialized coordinates](input.obj) extracted from the parent at double precision.

```sh
mkdir reflection
git init reflection/library
git -C reflection/library fetch --depth 1 https://github.com/elalish/manifold.git \
  d62e3b0979a3888b0d077b01728ed809aa879204 422ab6fcee0d535da1a6928f7a5ef81b009f43cb
git -C reflection/library worktree add --detach ../before d62e3b0979a3888b0d077b01728ed809aa879204
git -C reflection/library worktree add --detach ../after 422ab6fcee0d535da1a6928f7a5ef81b009f43cb
for tree in before after; do
  tools/native/build.sh "reflection/$tree" "reflection/$tree-build" mirror
  "reflection/$tree-build/mirror" --original
  c++ -std=c++20 -DMANIFOLD_PAR=-1 -I"reflection/$tree/include" -I"reflection/$tree-build" \
    examples/mirror/regression.cpp "reflection/$tree-build/libmanifold.a" -o "reflection/$tree-test"
done
```

Run the tests separately. The affected executable should print `4 -> 12 vertices, 4 conflicting positions` and exit 1. The corrected executable should print `4 -> 4 vertices, 0 conflicting positions` and exit 0. Exit 2 means an unexpected result.

```sh
reflection/before-test
reflection/after-test
```

To verify the search and [stored reduction](trace.json), run the following commands. The first successful proposal attains the four-face lower bound. The remaining attempts test whether the order has any smaller moves. The audit separately rejects 12 single moves and 12 pairs.

```sh
old=reflection/before-build/mirror
new=reflection/after-build/mirror
python3 -m solidrift reduce mirror examples/mirror/input.obj --engine "$old" --control "$new" \
  --allow-hulls --pairs --budget 48 --out reflection/reduced
python3 -m solidrift reduce mirror examples/mirror/input.obj --engine "$old" --control "$new" \
  --allow-hulls --pairs --replay examples/mirror/trace.json
```

[Comparison protocol and limitations](../../benchmarks/reflection.md) · [Native Linux checks](https://github.com/nazeeh111/Solidrift/actions/runs/52316421493/job/161799741019)

This is a compact alternative to an existing historical regression. It does not imply that the upstream suite needs another case.
