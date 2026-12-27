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
