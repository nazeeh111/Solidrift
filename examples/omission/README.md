# Blender FLOAT union excludes a point inside B

Two tetrahedra reproduce a union that omits the point (0, 40, 10). On Blender 5.2.1 LTS (`9e2066aef7ef`) and 5.3.1 (`6dba84d904e6`), the FLOAT result has five polygons. None of their vertices reach past x = −23.75. A union must contain the point because it is strictly inside B. The other two solvers reach x = 17.791618.

[Short native test](minimum/extent.py) · [Full probe test](minimum/regression.py) · [Measurements](minimum/extent.json) · [Verified path](minimum/trace.json) · [5.2.1 run](https://github.com/nazeeh111/Solidrift/actions/runs/52312178115/job/161785253347) · [5.3.1 run](https://github.com/nazeeh111/Solidrift/actions/runs/52312178115/job/161785252772)

## Reproduce without installing Solidrift

Use a new background process from the repository root. Run each command separately on an affected build. The expected exit is 1 with the indicated assertion. A different exception is a different outcome.

```sh
case_dir=examples/omission/minimum
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python "$case_dir/extent.py"
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python "$case_dir/regression.py"
```

* The short test reads the bounds of the evaluated polygon vertices directly. Expect `FLOAT union stops at x = -23.75, excluding B at x = 0`. This check needs no triangulation or ray casting.
* The probe test evaluates the same membership and signed integral controls used for reduction. Expect `FLOAT dropped the second operand at the probe`. The integral of the output is 82.516995, close to A's 82.516985 and below B's 106.586605. The output fails the solid guard, so its integral is a diagnostic.

The point's barycentric weights in B are approximately (0.02725, 0.04481, 0.32152, 0.60642). All four exact determinant ratios are positive and sum to one. The [independent test](../../tests/test_release_cases.py) also checks that A excludes it.

## Open the scene

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 2 --python examples/omission/scene.py -- save omission.blend "$case_dir"
blender -b --factory-startup --disable-autoexec --python-exit-code 2 --python examples/omission/scene.py -- verify omission.blend "$case_dir"
```

Open the saved file. The only objects are A with a live Boolean modifier and B as a wireframe. The 3D cursor marks the point. Toggle the modifier and inspect the region in B. The scene has no embedded scripts. Reopening checks geometry, transforms, cursor, modifier and evaluated surface in a fresh process. The same commands work with Python 3.13 and `bpy==5.2.1` by replacing the Blender options before the script path with `python -I`. The [temporary GitHub Actions artifact](https://github.com/nazeeh111/Solidrift/actions/runs/52299677363/artifacts/18052955337) contains `minimum/omission.blend`. GitHub may require sign-in. The generator remains available after expiration.

## Repeat the reduction

```sh
python -m solidrift reduce blender --joint-hulls --pairs --out smaller
python -m solidrift reduce blender --joint-hulls --pairs --replay smaller/trace.json
python -I tools/check_blender.py smaller
```

The input positions come from [Manifold's Offset3 and Offset4 fixtures](https://github.com/elalish/manifold/tree/761661c15bacb6c8459d682c715de84591d51774/test/models). Keep the supplied Apache license with derived data. A 384-proposal pilot reaches ten faces. The joint search screens 460 four-point subsets and 78 pairs. It tests 47 pairs after the integral filter. The accepted edit replaces both **original** operands together. The pilot guides vertex selection on this separate path. It is also replayed. The total is 922 charged trials.

A nondegenerate triangle in a closed shell has three distinct neighbors. A second triangle sharing two edges would duplicate the first. Each shell has at least four faces. The eight-face pair meets that lower bound. The independent checker rejects all 24 single moves and 168 disjoint pairs as invalid.

## Other paths and solver controls

| Search from the same 132 faces | Result | Native solver observations |
|---|---:|---|
| Default directed contractions | 16 | [29 states](controls.json) |
| Counter-based pilot | 10 | [33 states](compact/controls.json) |
| Two simultaneous tetrahedral subsets | 8 | [Source and endpoint](minimum/controls.json) |

In the 5.2.1 records, FLOAT misses the point throughout. EXACT and MANIFOLD include it throughout. Only MANIFOLD passes the output check throughout. With the package and bpy installed together, use `python -I tools/compare_blender.py examples/omission/minimum` or substitute `examples/omission/compact` for the pilot. Independent replay on 5.3.1 confirmed all three omission paths. The search ran on 5.2.1.

No stored input state in these comparisons has coincident vertices across operands or positive-area coplanar overlap. The [manual](https://docs.blender.org/manual/en/5.2/modeling/modifiers/generate/booleans.html) documents Float overlap limitations. Numerical proximity remains possible. We make no claim of a unique internal cause or of correctness of all comparator surfaces.

## Upstream review

This AI-assisted test is available for human review under Blender's [reporting guide](https://developer.blender.org/docs/handbook/bug_reports/making_good_bug_reports/) and [AI contributions policy](https://developer.blender.org/docs/handbook/contributing/ai_contributions/). It has not been filed or accepted upstream.
