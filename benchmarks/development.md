# Two original cases as development controls

These inputs were used in development. Keep the results separate from all held-out comparisons. For the original two-operand Blender and Manifold failures, freeze a common limit of 2,500 proposals and 900 seconds per strategy. Use seven methods. Check the original native predicate and every accepted input on the same build or pair of builds. Clear the geometry caches before each search. Repeat the final confirmation outside the search. A timeout discards the run. Invalid and nonshrinking candidates spend a trial.

The default and spread orders use the released proposal implementation. Compare to delta debugging on shortest-edge matchings, single and batched endpoint quadrics, counter-based delta debugging on the same shortest-edge matching, and the upstream meshoptimizer index simplifier. Rank across the two operands in common units. Interleave meshoptimizer targets 4, 6, ... on A and B, restarting on acceptance. The cumulative score is the average percentage of initial faces remaining at each trial with the last size carried through the cap. Store the starting digest, accepted trial ordinals and sizes and final geometry digests, without raw input coordinates. This comparison makes no claim of minimality for comparator endpoints.

Run `python -m benchmarks.development omission MESHOPT` in the Blender environment and `python3 -m benchmarks.development issue1744 MESHOPT A.obj B.obj OLD_ROUNDTRIP FIXED_ROUNDTRIP` with the two original issue attachments. See the [native guide](../docs/REDUCTION.md) for the versions and the [index simplifier build](externals.md).

## Results at 2,500 proposals

[Blender records](results/development/omission.json) · [Intersection records](results/development/issue1744.json) · [Frozen methods](https://github.com/nazeeh111/Solidrift/blob/fa9de2ec267f17a68158de2741aba1d72d581696/benchmarks/development.md)

| Method | Intersection score | Final faces | Union score | Final faces |
|---|---:|---:|---:|---:|
| Default | 25.94% | 32 | 14.68% | 16 |
| Delta debugging | 35.47% | 72 | 16.10% | 12 |
| Single QEM | 34.47% | 26 | 9.80% | 10 |
| Batched QEM | 14.42% | 26 | 14.72% | 18 |
| Counter-based deletion | 17.99% | 24 | 9.77% | 10 |
| meshoptimizer | 99.01% | 376 | 70.40% | 92 |
| Spread | 37.08% | 68 | 22.22% | 16 |

Add `--verify` to compare all seven search records with the stored ones. The counter-based method adapts [Algorithm 2 of Zhang et al.](https://arxiv.org/abs/2408.04735v4) to a matching of deletable endpoints. These comparisons informed the pilot used for the eight-face union and the multi-start search used for the 22-face intersection. Those follow-ups used 922 and 18,164 trials respectively. They are outside this matched comparison.
