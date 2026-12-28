# Native comparisons

Start at the repository root. Python 3.14.7, Apple clang 21 on arm64 macOS, serial core, double positions, optimization level 2 and floating-point contraction off were used for the measurements. The helpers accept trusted upstream checkouts. For the historical adapter use [the regression instructions](../docs/REDUCTION.md).

```sh
git clone https://github.com/elalish/manifold.git ../reference
git -C ../reference worktree add --detach ../affected 382a81fbf7681f920764ca98ec8f5403fc1935f9
git -C ../reference worktree add --detach ../control 2800e3b453e4c16b4c28530d8cdaa6451d423369
tools/native/build.sh ../affected ../affected-build operations
tools/native/build.sh ../control ../control-build operations
old=../affected-build/operations
new=../control-build/operations
python3 -m benchmarks.run "$old" "$new" ../initial
python3 -m benchmarks.run "$old" "$new" ../skew --fresh
python3 -m benchmarks.run "$old" "$new" ../ripple --ripple
python3 -m benchmarks.run "$old" "$new" ../barrel --barrel
python3 -m benchmarks.summary ../initial ../skew ../ripple ../barrel
python3 -m benchmarks.summary benchmarks/results/*
```

Use new directories. The summary only reads results. Compare input hashes, affected and control measurements, retention curves and final hashes. Results on another compiler, math library or processor can differ. A trial time over the cap aborts the comparison. Terminal native confirmations are outside the cap. Reject incomplete panels. Each row records successful and invalid counts, native calls during search, elapsed seconds, the best face count after each trial and final native measurements. The search charges invalid proposals too. The score carries the final face count forward through trial 48. Runtime is illustrative because the exact validity cache is shared, order rotates, the OS schedules other work and there are no timing repetitions.

## Observations

The affected build predates the upstream fixes for [Hull precision](https://github.com/elalish/manifold/pull/2156) and [stale normals and tangents](https://github.com/elalish/manifold/pull/2189). The comparison build is v4.0.0. These are generated test instances of two operations. They are separate from the Blender and ingest examples. No maintainer classification of these particular cases is implied. See [the panel history](PLAN.md).

The first two numbers in an observation are the native input volume and face count. Both must agree with the guarded input. For Hull the remaining three numbers are status, output faces and volume. The input is a thin solid. A nonempty, successful hull with negative volume triggers one predicate. On the last two panels a strictly positive result below half of input volume triggers a *separate* predicate. Neither can replace the other during reduction. For Warp the remaining values are tangent array lengths before and after stretching x by two, stretched volume and volume after four-fold refinement. Both arrays must have the same nonzero length, the volume must double and the refined volume must exceed the stretched volume by more than 0.1%. In the control build the hull volume must cover at least the input volume within tolerance. Warp must clear the array and preserve the stretched volume through refinement.

## Comparators

* **ddmin** uses subset and complement partitions on a shortest-edge matching, repartitioning on success and falling back to individual directed edges. It adapts [delta debugging](https://www.st.cs.uni-saarland.de/papers/tse2002/) to closed shells.
* **qem** orders both endpoint choices by the sum of squared distances to incident planes, recomputed after every success. **batch-qem** tries a matching and splits before the single moves. Both use the same oracle. These are endpoint variants of [quadric simplification](https://www.cs.cmu.edu/~garland/quadrics/quadrics.html).
* **generator** shrinks ring and sector loop counts using partition deletion, regenerates valid surfaces and falls back to qem. This uses generator information unavailable to a mesh-only reducer. It is inspired by [GReduce](https://arxiv.org/abs/2402.04623), without running that implementation.
* **guided** uses the default contraction proposals. **spread** (`--allow-hulls`) adds small convex subsets spaced in normalized coordinates. **random-hull** samples four and five points (seed 1744) before batch-qem. **mixed** (`--mixed-hulls`) is the opt-in released search with two spread proposals, seeded five- and six-point subsets, then guided contractions. Every strategy starts from the same input under the same limit. The generator control alone can generate new vertex positions.

The matched-budget results measure reduction, with no minimality claim for the benchmark endpoints.

## Reading the recorded comparisons

The barrel panel is the last set of eight previously unused meshes. After an incomplete run timed out, the full panel was restarted with 300 seconds per method per input. Earlier panels use 120 seconds. All use the 48-trial limit. Read [the paper](../paper/paper.pdf) for the full table and panel sequence.

| Strategy | Barrel mean remaining | Sum of final faces |
|---|---:|---:|
| Spread | 10.40% | 40 |
| Batched QEM | 11.93% | 42 |
| Generator | 13.20% | 46 |
| Mixed | 14.16% | 40 |
| Default | 14.57% | 44 |
| Random subset | 19.44% | 54 |
| Delta debugging | 21.81% | 80 |
| Single QEM | 51.93% | 266 |

On the earlier rippled panel the generator control scored 9.22% and spread scored 18.23%. All three skewed hulls missed the original negative-volume signature. The follow-up positive deficit signature remained separate. Comparisons apply to these instances on the recorded platform.
