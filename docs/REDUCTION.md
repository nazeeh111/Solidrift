# Native failure reduction

The new command operates on indexed, outward, connected triangle shells. It checks the exact stored numbers before each native call. The existing intervention and offline viewer have separate report formats.

## Manifold

Use a C++20 compiler and Python 3.10 or newer in the repository root.

```sh
git clone --depth 1 --branch v3.4.1 https://github.com/elalish/manifold.git ../m341
tools/native/build.sh ../m341 ../build341
python3 -m solidrift.regression manifold --engine ../build341/ingest --out reduced
python3 -m solidrift.regression manifold --engine ../build341/ingest --replay reduced/trace.json
c++ -std=c++20 -DMANIFOLD_PAR=-1 -I../m341/include reduced/regression.cpp ../build341/libmanifold.a -o ../regression
../regression
```

The standalone test should exit 1 on this affected build, 0 if the input volume is preserved and 2 on native error. The stronger replay also compares the removed and inserted diagonal triangles by coordinates, requires valid native output, checks the output signed integral against native volume and preserves the sign and size of the volume error within one part per million. The four-point determinant must explain the original change. Use a trusted executable. No executable path is taken from a trace.

[Manifold #1744](https://github.com/elalish/manifold/issues/1744) is closed. The example is a generated canopy inspired by zmerlynn's sliver analysis. It uses different dimensions, tolerance and recursively split side panels. It is separate from ofmetal's original attachment and from the five-point example already on the issue. For another single shell supply a triangular OBJ after `manifold` and an explicit `--tolerance` (default 0.01). Positions retain binary64 precision. The adapter uses the historical MeshGL64 tolerance API.

## Blender

Run these in Python 3.13 with `bpy==5.2.1` or use the exported script in Blender itself.

```sh
python -m solidrift.regression blender --out native-case
python -m solidrift.regression blender --replay native-case/trace.json
blender --background --factory-startup --python-exit-code 1 --python native-case/regression.py
```

The bundled inputs are Apache-2.0 Offset3 and Offset4. Keep their included license with derived data. For custom inputs give two OBJ files and `--probe X Y Z`. The fixed point must lie in B, outside A and outside the FLOAT union under three exact ray parity tests. Ambiguity rejects the candidate. In addition, B must have at least 1.1 times A's volume and the positive output integral must match A within 0.00001 times B's volume and fall below 90 percent of B. A malformed output can have an integral without defining a solid. These observations cannot identify an internal root cause. The exported test uses a separate nearest-normal check at the probe.

## Search and audit

A proposal maps one or more vertex-disjoint directed edges to their destinations simultaneously. Delete collapsed faces and compact by surviving index. Each edge must eliminate two faces. Each resulting shell must pass the exact guard including edge pairing, vertex links, positive orientation and absence of illegal triangle intersections. Only an entire successful proposal becomes a state. No interpolated states are asserted. The search prioritizes degree-three vertices and geometric proximity, avoids deleting required patch vertices and splits rejected batches.

Every accepted step records edits and the new geometry digest. Replay reruns the source and every accepted state, then tests the final neighborhood from scratch. The audit tries **each directed input edge individually** at the final state, including ones the heuristic avoided. A negative result includes a counterexample. A positive result excludes only this single move under the specified signature. It excludes neither better paths nor simultaneous reductions. The candidate budget (default 1500) applies to search only. Audit is separate, even after exhaustion. Use a fresh output directory and keep the original inputs for replay. A trace is evidence of the accepted path, not authentication of the operator or rejected-trial log.

## Optional convex replacements

Pass `--allow-hulls` on both the search and replay commands to enable spread selection. It chooses four or five well-separated vertices using distances normalized by axis range. Alternatively use `--mixed-hulls` for two spread proposals followed by fixed-seed subsets. Each move takes four to six vertices of one input shell and constructs the outward supporting triangles from exact integer determinants. It skips any four coplanar points and rejects unused, interior or duplicated vertices. The entire proposed replacement must shrink the mesh, pass validity and reproduce the same signature. This move can erase concavities and handles. The default command preserves the narrower edge-only search. The final audit still covers only single directed edges.

## Published results

For the generated canopy, 38 triangles become six. The independent [small-mesh checker](../tools/check_diagonal.py) uses signed tetrahedra with rational coordinates. It proves the two pieces of the bipyramid have disjoint interiors, checks actual native faces on both builds and directly enumerates all contractions without using the reducer. Eight yield invalid inputs. Seven valid neighbors preserve volume and three go empty. None retain the target substitution. Run it with both ingest executables as arguments. Build the comparison executable with `tools/native/build.sh` at [the merge of #1789](https://github.com/elalish/manifold/commit/969b1417afdee87dbc6147cf676bc04799418ec2). Manifold 3.5.5 still exhibited the error in this test. The fix commit and the versioned maintenance release are separate histories.

On Blender 5.2.1 LTS build 9e2066aef7ef, the 132-triangle pair becomes 16 in 28 accepted batches. The [CI trace](https://github.com/nazeeh111/Solidrift/actions/runs/52179416039/job/161353027036) supplied the edit indices. The stored geometry was regenerated from the two source files and matched the logged digest. Of 48 moves, 22 produce invalid inputs and 26 lose the signature. Run `python -m solidrift.regression blender --replay examples/omission/trace.json` to recheck. The older 12-face result used midpoint contractions and a volume criterion. Its witness and intervention are retained for comparison.

## Inspect the original attachment separately

The [original issue](https://github.com/elalish/manifold/issues/1744) includes an intermediate OBJ named `c.txt`. For a local copy, run `python3 -m tools.issue1744 c.txt OLD_INGEST FIXED_INGEST` with the two executables above. The report includes the source hash, shell sizes and exact-guard results. This one diagnostic accepts multiple outward shells only after checking all inter-shell contacts and rejecting containment or ambiguous ray tests. Invalid geometry never reaches the native adapters. The tool requests the automatic load tolerance by setting the explicit tolerance to zero.

The optional CI inspection prints aggregate measurements only. The file is not distributed here. If unavailable, the warning in the job log means the generated control alone ran. The attachment check does not confer a reduction or minimality result on that input.
