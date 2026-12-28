# Prospective transfer to a different operation

Use [Manifold issue 1781](https://github.com/elalish/manifold/issues/1781) as a holdout for the existing geometric strategies. The problem involves reflected corner properties. This operation was absent from the generated, file-based and CPU studies. Freeze the spread, mixed, default, random and endpoint controls at their existing orders before running any comparison. The issue is public. The holdout concerns transfer of the search to another defect, with an operation-specific predicate.

## Inputs and measurements

Compare serial builds at the direct parent `d62e3b0979a3888b0d077b01728ed809aa879204` and [fix 1784](https://github.com/elalish/manifold/commit/422ab6fcee0d535da1a6928f7a5ef81b009f43cb). Start from the exact 32-segment unit sphere constructor in the report. Include seven other inputs without selecting by outcome. Use a 12-segment unit sphere, a 16-segment sphere stretched by (2, 1, 0.5), two unit-radius cylinders of height 2 with 7 and 17 sectors, a 23-sector unit cone, a unit cube and a triangulated torus with radii 2 and 0.5 and a grid of 11 by 7. Record all, including any nonmatches. Extract positions and triangle indices at double precision from the parent for native primitives. For the sphere in the report, confirm the operation on the upstream constructor as well as on the exported coordinates.

Use the normal calculation at property index 0 and angle 180 followed by a reflection in x. Require the input to pass the complete exact single-shell check. Both builds must preserve the face count, signed volume within relative error 1e-8 and the set of geometric positions under reflection. Each input position must carry one normal before reflection. The parent must return more vertices than positions with conflicting normals at a common position. The fix must have one property vertex per position with the corresponding reflected normal within 1e-5 per component. Require the same two-build behavior at every success. A different failure, native error or invalid mesh cannot count as a reduction.

## Scoring

Use at most 48 proposals per method and eligible mesh. Count invalid, nonshrinking and failed proposals. Limit affected and control calls each to 48 during search. Allow a common wall guard of 900 seconds for this larger domain. This guard discards incomplete comparisons. Start without cached input checks for each method. Repeat source and endpoint confirmation outside that budget. Use the same primary score as before, the percentage of initial triangles remaining averaged over the 48 trials, carrying the final count forward after exhaustion, then averaged equally over eligible meshes. Report the sum of final face counts. Use all matches and report ties and losses. Check the final local criterion separately.

Compare the eight strategies from the existing file panel, including upstream meshoptimizer at the same version. Add a [counter-based delta debugging](https://arxiv.org/abs/2408.04735) control following Algorithm 2 with initial probability 0.1, using a shortest-edge matching as removable elements. Each successful deletion contracts its edges. Reindex the remaining elements of that matching after success, continue through the current round and decrease block size with the round number. Begin another matching after a productive pass. Fall back to single directed edges if a whole matching fails. This adapts the research algorithm to legal moves on closed surfaces.

A vertex subset can discard shape, including a hole. Report this explicitly. This study measures failure isolation and makes no claim about visual fidelity or superiority on arbitrary properties.

## Observed outcomes

[Protocol revision](https://github.com/nazeeh111/Solidrift/blob/c914810875b19532c396c098f5adf9ee33d9a0e8/benchmarks/reflection.md) · [Mac records](results/reflection) · [Linux measurements](https://github.com/nazeeh111/Solidrift/actions/runs/52286404123/job/161698865116) · [Linux summary](results/mirror-linux.json)

All eight cases matched. On both platforms spread and mixed scored 9.928%, meshoptimizer 10.399% and the random subset control 12.634%. Each reached four faces on all eight shapes. Against meshoptimizer, spread won on the cube and torus and tied six times on the Mac. The tetrahedron replacing the torus no longer has a hole. On the same Mac runs the batched quadric, delta debugging and counter-based controls scored 16.516%, 20.370% and 24.713%. The corresponding Linux results were 16.881%, 20.430% and 24.141%. Different floating-point and primitive exports can affect the order and the final geometry. The difference is small and concerns these inputs alone.

Use the [reflection builds](../examples/mirror/README.md) and the [meshoptimizer adapter](externals.md), then run from the repository root. The exact comparison targets the recorded Mac environment. The first three commands work independently of that comparison.

```sh
old=reflection/before-build/mirror
new=reflection/after-build/mirror
python3 -m benchmarks.reflection "$old" "$new" ../meshopt ../new-reflection
python3 -m benchmarks.summary ../new-reflection
python3 -m benchmarks.compare --reflection ../new-reflection
```
