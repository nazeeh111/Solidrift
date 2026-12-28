# Follow-up protocol on existing meshes

This is a new evaluation following the 0.2.0 generated panels. Keep every outcome, including unsupported files and missed signatures. Do not change the reducer or select models using these results.

* Use all OBJ files under test/models at Manifold revision `2800e3b453e4c16b4c28530d8cdaa6451d423369`. Exclude the entire Offset series as related to development, and files outside the published 256-vertex, 256-face, single-shell domain. Check the original coordinates and indexing as binary64 with no scaling, perturbation or remeshing.
* Test both unmodified operations, convex hull and x-stretch with refinement. Use the existing negative or positive-deficit hull signature selected by the source and the original warp signature on `382a81fbf7681f920764ca98ec8f5403fc1935f9`. Require a healthy reference at the corpus revision on the source and every accepted candidate. Separate absence, rejection, timeout and native error. An eligibility result is not a claim that a published model was intended as a test of these operations.
* Primary comparison uses the released spread strategy, against matched deletion on shortest-edge sets, single and batch endpoint quadrics, the default search, random hulls, mixed hulls and upstream meshoptimizer v0.25 at `6daea4695c48338363b08022d2fb15deaef6ac09`. Request the smallest mesh first, target 4 triangles, then 6, 8, etc. Retain vertex coordinates at original precision. The original creation traces are unavailable, so the loop-count generator control is inapplicable.
* Limit each search to 48 proposals, 48 affected calls, at most 48 control calls and 300 elapsed seconds, including simplifier work. Disable inter-method guard cache reuse. Score each complete matched input by mean fraction of source faces retained over proposals 1 through 48, carry size forward after exhaustion, and weight each matched input equally. Also compare endpoints and time. Report losses, failures and nonmatches. For spread, independently replay and enumerate the final single-directed-edge neighborhood outside the budget before recording any local minimality claim.

## Reproduction

Build the two operation runners as in [the native benchmark guide](README.md). Use the unmodified v4.0.0 directory as `../control`.

```sh
git clone --depth 1 --branch v0.25 https://github.com/zeux/meshoptimizer.git ../meshoptimizer
test "$(git -C ../meshoptimizer rev-parse HEAD)" = 6daea4695c48338363b08022d2fb15deaef6ac09
c++ -std=c++17 -O2 -ffp-contract=off -I../meshoptimizer/src benchmarks/meshopt.cpp \
  ../meshoptimizer/src/simplifier.cpp -o ../meshopt
python3 -m benchmarks.models ../control ../affected-build/operations ../control-build/operations ../meshopt ../models
python3 -m benchmarks.summary ../models/runs
python3 -m benchmarks.validate
```

The C++ adapter passes an unlimited error bound to the upstream [meshopt_simplify](https://github.com/zeux/meshoptimizer/blob/6daea4695c48338363b08022d2fb15deaef6ac09/src/simplifier.cpp) implementation. Its float positions govern the choice of indices only. We reuse the original binary64 values at all selected indices. Each success restarts the sweep. Nonreducing and invalid outputs consume a trial. The other controls use the same rules, cap and guard.

## Observations

The [manifest](results/models/manifest.json) accounts for 30 files. Four belong to the related Offset series. Thirteen exceed size or coordinate bounds, and ten fail the solid checks. The remaining three reproduce the stale-tangent warp defect. None reproduce a target hull error. The source model names describe the upstream fixtures, without implying that their authors reported this warp issue.

| Method | Mean fraction remaining | Final faces summed over the three inputs |
|---|---:|---:|
| Spread | 19.216% | 12 |
| Mixed | 19.216% | 12 |
| Random subset | 19.216% | 12 |
| Batched QEM | 40.075% | 72 |
| Single QEM | 46.111% | 94 |
| Default | 46.297% | 126 |
| Delta debugging | 48.446% | 134 |
| meshoptimizer | 49.805% | 96 |

The difference comes largely from the 164-face Havocglass8 left operand. The other sources have 12 and 20 faces. Spread reaches four triangles on all three, with all 12 directed contractions invalid on each tetrahedron. The complete accepted-state hashes and confirmations appear in [the trial records](results/models/runs). Mixed and random subsets tie spread. This is a small comparison on a single operation where convex replacement works well. The study does not establish that an axial seed outperforms random sampling generally. Repeated runs may differ in time, and numerical branches can differ on other native builds.
