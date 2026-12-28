# Native comparisons

[All generated panels](results) · [Existing model files and meshoptimizer](externals.md) · [Reflection](reflection.md) · [Original pairs](development.md) · [Paper](../paper/paper.pdf)

Run `python3 -m benchmarks.validate` to check the published records offline. It checks 195 comparisons on generated and external meshes, 72 on a held-out reflection defect and 14 separate development controls. It checks timing coverage, budgets, native measurements, reduction curves, operation branches and enrollment. It does not run the kernels.

For a native rerun of the first 195, prepare clean pinned checkouts as described below and in [the external protocol](externals.md), then run `benchmarks/reproduce.sh ../affected ../control ../meshoptimizer ../fresh-benchmarks`. It builds the adapters, reruns all four generated panels and the model screen and requires equality except for elapsed seconds. For the extra 72 use [the reflection procedure](reflection.md). Use [the pair commands](development.md) for the two starting failures. Those controls use Linux builds and original data. Results are never pooled across panels.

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
python3 -m benchmarks.validate
```

Use new directories. The summary only reads results. Compare input hashes, affected and control measurements, retention curves and final hashes. Results on another compiler, math library or processor can differ. A trial time over the cap aborts the comparison. Terminal native confirmations are outside the cap. Reject incomplete panels. Each row records successful and invalid counts, native calls during search, elapsed seconds, the best face count after each trial and final native measurements. The search charges invalid proposals too. The score carries the final face count forward through trial 48. Elapsed seconds in the original generated panels are illustrative. The validity cache was shared between searches there. See the separate CPU study below for isolated, repeated measurements.

## Observations

The affected build predates the upstream fixes for [Hull precision](https://github.com/elalish/manifold/pull/2156) and [stale normals and tangents](https://github.com/elalish/manifold/pull/2189). The comparison build is v4.0.0. These are generated test instances of two operations. They are separate from the Blender and ingest examples. No maintainer classification of these particular cases is implied. See [the panel history](PLAN.md).

The first two numbers in an observation are the native input volume and face count. Both must agree with the guarded input. For Hull the remaining three numbers are status, output faces and volume. The input is a thin solid. A nonempty, successful hull with negative volume triggers one predicate. On the last two panels a strictly positive result below half of input volume triggers a *separate* predicate. Neither can replace the other during reduction. For Warp the remaining values are tangent array lengths before and after stretching x by two, stretched volume and volume after four-fold refinement. Both arrays must have the same nonzero length, the volume must double and the refined volume must exceed the stretched volume by more than 0.1%. In the control build the hull volume must cover at least the input volume within tolerance. Warp must clear the array and preserve the stretched volume through refinement.

## Comparators

* **ddmin** uses subset and complement partitions on a shortest-edge matching, repartitioning on success and falling back to individual directed edges. It adapts [delta debugging](https://www.st.cs.uni-saarland.de/papers/tse2002/) to closed shells.
* **qem** orders both endpoint choices by the sum of squared distances to incident planes, recomputed after every success. **batch-qem** tries a matching and splits before the single moves. Both use the same oracle. These are endpoint variants of [quadric simplification](https://www.cs.cmu.edu/~garland/quadrics/quadrics.html).
* **generator** shrinks ring and sector loop counts using partition deletion, regenerates valid surfaces and falls back to qem. This uses generator information unavailable to a mesh-only reducer. It is inspired by [GReduce](https://arxiv.org/abs/2402.04623), without running that implementation.
* **guided** uses the default contraction proposals. **spread** (`--allow-hulls`) adds small convex subsets spaced in normalized coordinates. **random-hull** samples four and five points (seed 1744) before batch-qem. **mixed** (`--mixed-hulls`) is the opt-in released search with two spread proposals, seeded five- and six-point subsets, then guided contractions. Every strategy starts from the same input under the same limit. The generator control alone can generate new vertex positions.

The matched-budget scores measure reduction. Specific exported endpoints have [separate minimality checks](../docs/REDUCTION.md).

## Reading the recorded comparisons

The barrel panel is the last set of eight previously unused meshes. After an incomplete run timed out, the full panel was restarted with 300 seconds per method per input. Earlier panels use 120 seconds. All use the 48-trial limit. Read [the paper](../paper/paper.pdf) for the full table and panel sequence.

| Strategy | Barrel mean remaining | Sum of final faces |
|---|---:|---:|
| Spread | 10.40% | 40 |
| Batched QEM | 11.93% | 42 |
| Generator | 13.20% | 46 |
| Mixed | 14.15% | 40 |
| Default | 14.57% | 44 |
| Random subset | 19.44% | 54 |
| Delta debugging | 21.81% | 80 |
| Single QEM | 51.93% | 266 |

On the earlier rippled panel the generator control scored 9.22% and spread scored 18.23%. All three skewed hulls missed the original negative-volume signature. The follow-up positive deficit signature remained separate. Comparisons apply to these instances on the recorded platform.

## CPU budgets

[Prespecified thresholds](https://github.com/nazeeh111/Solidrift/blob/0f1491838e41124d6985e75ba43b261eef97bd7d/benchmarks/PLAN.md) · [Raw timing traces](results/cpu) · [Earlier check before contact reuse](results/cpu-prior)

CPU accounting includes candidate generation, the exact validity checks, process time and terminated native child processes. Each trial counts only after completion. The search retains its 48-trial limit. Source admission, confirmations and audits are outside the budget. The script clears both geometry caches before each run and rotates strategy order in three passes. It checks each trial curve, decision counts, affected call count and terminal digest before using the timing sample. The numbers below are the percentage of initial faces retained **at** the cutoff, taking the median per input across three passes and then the mean across inputs. This differs from the average over all trial indices above.

| Panel and method | 0.5 CPU seconds | 2 CPU seconds | 10 CPU seconds |
|---|---:|---:|---:|
| Barrel, spread or mixed | 6.35% | 6.35% | 6.35% |
| Barrel, batched QEM | 6.97% | 6.97% | 6.97% |
| Barrel, delta debugging | 11.00% | 10.52% | 10.52% |
| Existing models, spread, mixed or random | 18.59% | 18.59% | 18.59% |
| Existing models, meshoptimizer | 51.11% | 35.66% | 35.66% |

Read all strategies offline or collect a new set of 264 searches on Unix with the pinned engines. These measurements cover already studied inputs. Timing varies with the host and current load.

```sh
python3 -m benchmarks.costs benchmarks/results/cpu
python3 -m benchmarks.costs ../new-timings --repo ../control --affected ../affected-build/operations \
  --control ../control-build/operations --meshopt ../meshopt
```

An independent rerun of the earlier rippled panel hit its 120-second guard under load. That partial comparison was discarded. The checker was optimized to reuse exact contacts and sweep closed boxes. Complete geometry reports agreed on 128 checks, and a complete repeat matched all 195 result rows except elapsed seconds. The guard and trial caps were unchanged.
