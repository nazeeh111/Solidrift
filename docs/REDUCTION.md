# Native geometry failure reduction

Use Python 3.10+ from this repository or install the wheel. The commands `solidrift reduce`, `python3 -m solidrift reduce` and `python3 -m solidrift.regression` share an implementation. The original intervention viewer and optimizer have their own report formats and commands.

| Operation | Native case | Input faces | Final faces | Local checks from the result |
|---|---|---:|---:|---|
| Intersection → OBJ → reload | [Manifold 1744](../examples/issue1744/README.md) | 380 | 22 | 781,070 nonempty matchings |
| FLOAT union | [Blender test and scene](../examples/omission/README.md) | 132 | 8 | 24 single moves and 168 pairs |
| Mirror with normals | [Manifold 1781](../examples/mirror/README.md) | 512 | 4 | 12 single moves and 12 pairs |
| Single load | [Generated diagonal](../examples/diagonal/regression.cpp) | 38 | 6 | 18 single moves and 48 pairs |
| Convex hull | [Thin shell](../examples/hull/regression.cpp) | 84 | 6 | 18 single moves and 48 pairs |
| Warp and refine | [Stale tangents](../examples/warp/regression.cpp) | 40 | 4 | 12 single moves and 12 pairs |

In the single-shell domain a triangle requires three distinct neighbors. Four triangles per operand are a strict lower bound. The Blender, mirror and warp exports attain it. The remaining results are local to the indicated changes. Input hashes identify bytes and do not attest to who performed a run.

## Choose the operation and the observation

### Intersection and OBJ round trip

Use the [build, input and replay instructions](../examples/issue1744/README.md). The `roundtrip` family takes two OBJ operands and two trusted native adapters. Both inputs must be closed, outward shells. The engine reads the OBJ tolerances and epsilon comments, computes the intersection, writes it to an in-memory OBJ stream and loads it back. We check native ingestion counts and agreement with the stored-coordinate integral to relative tolerance 1e−8.

The affected build must gain material volume on a nonempty successful reload while losing triangles. At baseline we bind the largest-area lost and gained oriented triangles by a hash each. We round coordinates to nine decimal places and ignore only cyclic order. The multiplicity of the first key must decrease and that of the second must increase. The signed volume increase must agree with the original to relative tolerance 1e−5. On the control build the intersection must have the same face count and agree in volume with the affected build within 1e−8 relative error. The control must preserve face count and volume across reload within 1e−10. Every accepted state must satisfy both builds.

The supplied intermediate `c.txt` is a different object from the two inputs. The [inspection](https://github.com/nazeeh111/Solidrift/actions/runs/52250515717/job/161580472308) found four shells, 81 forbidden triangle contacts and a nonpositive component. It is inadmissible as a standalone solid. To check a local copy, run `python3 -m tools.issue1744 c.txt OLD_INGEST FIXED_INGEST`. This diagnostic alone can admit disconnected shells after pairwise separation and noncontainment checks.

### Blender FLOAT union

Use Python 3.13 and `bpy==5.2.1`. With this wheel installed, run from the repository root.

```sh
python -m solidrift reduce blender --joint-hulls --pairs --out smaller
python -m solidrift reduce blender --joint-hulls --pairs --replay smaller/trace.json
python -I tools/check_blender.py smaller
```

For custom inputs give two triangular OBJ files and `--probe X Y Z`. The fixed point must be in B, outside A and outside the result under three exact ray parities. An ambiguous observation rejects the candidate. B must have at least 1.1 times A's integral. The positive result must match A within 0.00001 times B and fall below 90 percent of B. A malformed output may have a signed integral without defining a valid volume. The standalone Blender test uses a separate plane-intersection calculation. The earlier 12-face intervention demo uses midpoints and a volume-based rule. It makes a different claim.

The minimum example also admits a direct test. The four exact barycentric weights of the probe in B are strictly positive. Every polygon vertex in the FLOAT result has x at most −23.75, while the point has x = 0. The [native bounds script](../examples/omission/minimum/extent.py) avoids both ray casting and triangulation.

### Reflection with conflicting normals

Use the [two-build instructions](../examples/mirror/README.md). On a single input, calculate normals in channel zero at 180 degrees, then reflect x. Require unchanged volume within 1e−8 relative error, unchanged face count, the reflected set of float positions and one normal per input position before reflection. On the affected build at least two incompatible normals must occur at one position, with extra property vertices. On the fixed build require one vertex per position with the x component of its normal reflected. Compare components within 1e−5. The 512-face source comes from the sphere constructor in Manifold 1781.

### Single load with a changed diagonal

The bundled canopy changes the dimensions and tolerance of zmerlynn's sliver example from [the issue discussion](https://github.com/elalish/manifold/issues/1744#issuecomment-4608411631) and splits its side panels twice. It is an independently generated control. Build the serial 3.4.1 and comparison executables using the [same instructions](../examples/issue1744/README.md). This test needs no downloads of the issue attachments.

```sh
python3 -m solidrift reduce manifold --engine reproduction/old/ingest --pairs --out canopy
python3 -m solidrift reduce manifold --engine reproduction/old/ingest --pairs --replay canopy/trace.json
python3 tools/check_diagonal.py reproduction/old/ingest reproduction/fixed/ingest
```

For another single mesh supply a triangular OBJ after `manifold` and optionally `--tolerance` (default 0.01). The two lost faces and two inserted faces must use the same four coordinates. The signed change must match within one part per million, its magnitude explained by the tetrahedral determinant. We require valid native output and agreement of the native volume and output integral within 1e−10 relative error. The independent checker found eight invalid neighbors, seven without volume drift and three that collapsed to empty output. None retained the signed diagonal change.

### Convex hull and post-warp smoothing

Build the two `operations` runners following the [benchmark guide](../benchmarks/README.md). Run each test against both revisions. The examples come from the generated barrel panel. Here we also perform separate exhaustive single-edge and pair audits on these two specific endpoints.

```sh
for op in hull warp; do
  python3 -m solidrift reduce "$op" "examples/$op/input.obj" --allow-hulls \
    --engine ../affected-build/operations --control ../control-build/operations \
    --pairs --replay "examples/$op/trace.json"
done
```

To start a new search replace `--replay ...` with `--out NEW_DIRECTORY`. The hull must keep returning the same kind of nonempty erroneous result with successful status. The two signatures are negative volume and positive volume below half the input volume. The warp must leave stale tangents after stretching x by two and gain volume on refinement. See the [measurement contract](../benchmarks/README.md) for all tolerances. The reference must behave correctly at every retained step. Each C++ export checks its source, returns 1 for the recorded error, 0 on the reference behavior and 2 for another outcome. The [Linux run](https://github.com/nazeeh111/Solidrift/actions/runs/52266601107/job/161633047034) repeated those exits and both local audits.

## Input and edit contract

Each operand must use all vertices exactly as read. We check unique faces, finite nondegenerate triangles, opposite edge pairs, single-cycle vertex links, connectivity, exact positive integral and absence of forbidden contacts. Coordinates are binary32 for Blender and binary64 for Manifold. Each OBJ is limited to 1 MiB, 256 vertices and 256 faces by default. Roundtrip mode allows 512 faces. The mirror adapter admits up to 258 vertices and 512 faces for the original sphere. Decimal coordinates must lie within ±1,000,000. Use trusted input locations and executables. A trace does not specify the executable to run.

A default proposal simultaneously maps vertex-disjoint directed edges to their destinations. Drop collapsed faces and compact indices. Each edge must eliminate two triangles. Only an entire successful proposal becomes a new state. We make no claims about intermediate states within a batch. Short edges and sources of degree three take priority. We keep required patch vertices and prefer moves farther from the probe. Rejected batches are split.

An optional `--allow-hulls` search takes four or five farthest-first points after axis normalization. Alternatively `--mixed-hulls` tries two spread proposals and then seeded subsets of five or six points. These modes permit convex replacements of a whole operand. They can remove handles and concavities. Exact supporting-plane tests reject coplanar ambiguity and unused vertices. Both modes fall back to the same directed contractions. The two flags authorize the same family of four- to six-point convex boundaries, ordered differently. The final audit covers the selected contraction criterion. It does not exhaust alternative convex subsets.

`--multistart` explores up to sixteen descents from the same input. The first four use counter-based, batched quadric, counter-based quadric and default orders. Twelve more use deterministic shuffles, length perturbations and shifts in quadric rank. Each start is limited to 3,000 trials and shares a total cap. The smallest endpoint wins, with ties resolved by the first occurrence. With `--pairs`, remaining budget can further shrink that result. Replay uses the winning edits and checks that trial positions agree with the recorded attempts. It does not rerun unselected searches. Run the original command to verify the whole trajectory.

`--joint-hulls` is specific to the Blender probe. It uses a counter-based pilot followed by a separate search from the original pair. For each operand select four original vertices, at most two outside the pilot. Test simultaneous tetrahedra in increasing order of the total number outside. Every subset construction and every paired proposal spends a trial. The trace stores the pilot and the accepted joint edit separately. If no pair qualifies, it returns the pilot. Enable the joint flag for replay of this trace.

Use `--pairs` to audit single moves and unordered pairs of directed edges with disjoint endpoints. Vertex IDs include the operand, so an edit on each side is allowed. For default, single-subset and multiple-start searches this flag also adds pair proposals. For the joint search it extends the final audit. On a stored single-edge trace it first checks the original audit, then performs the larger one. A stored pair trace requires `--pairs` on replay. For small inputs the [full matching census](../tools/check_batches.py) can additionally check every matching size. The command-line census targets the published 22-face case and limits each side to nine vertices and the product to 100,000 valid nonidentity native queries.

## What is verified

The default search cap is 30,000 proposals for roundtrip, multiple starts or the joint tetrahedra, and 1,500 otherwise. Supply `--budget N` to change it. A failed proposal spends one trial even when invalid. Audit and replay happen outside this budget. The audit stops on the first counterexample and prints `minimal: false`. Only exhaustion of the declared neighborhood justifies a positive local result. A completed command may validly report a counterexample. Inspect `audit.minimal` before making a claim. Native process errors or timeouts abort the run. The in-process Blender adapter requires a separate process timeout if supplied by a calling service.

Use a new output directory. A completed run has a `trace.json` and a native regression. Replay rebuilds every accepted state, checks the signature and audits the final state. A compact recipe commits to the final geometry digest instead of storing coordinates. Full traces also include intermediate geometry digests. Rejected proposals are counted, without independent proof of every failed attempt. A replay with `--out` re-exports the native test after verification. Keep original files and their licenses. Do not publish generated meshes or source containing geometry unless you may share it.

## Add a failure predicate in Python

The search accepts a tuple of `Mesh` objects, a JSON-compatible signature and a predicate on the tuple. The predicate owns the operation and the observation. It runs on the starting state and on every admissible proposal. Raise on an unavailable backend. Return false when a successful run produces different behavior. Keep trusted executable paths outside the report. This example reuses the real historical diagonal test.

```python
from solidrift.defects import canopy, flip_signature, ingest, manifold_oracle
from solidrift.shrink import audit, replay, search

engine = "reproduction/old/ingest"
mesh = canopy()
signature = flip_signature(mesh, ingest(engine, mesh, 0.01), 0.01)
test = manifold_oracle(engine, signature)
final, trace = search((mesh,), signature, test, budget=1500, pairs=True)
trace["audit"] = audit(final, test, pairs=True)
print(replay((mesh,), trace, signature, test, pairs=True))
```

An adapter for another operation needs its own native export and independent checker. Never load a predicate from a saved report. Avoid changes to source files while a run is in progress.
