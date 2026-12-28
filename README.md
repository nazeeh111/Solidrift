# Solidrift

Reduce a geometry failure to a small, native regression test. Every accepted input must stay valid and reproduce the same measured behavior.

[Manifold 1744](examples/issue1744/README.md) · [Blender union](examples/omission/README.md) · [Manifold 1781](examples/mirror/README.md) · [All commands](docs/REDUCTION.md) · [Benchmarks](benchmarks/README.md) · [Paper](paper/paper.pdf) · [LaTeX](paper/source.zip)

## Three tests you can run independently

| Operation | Input triangles | What survives reduction | Native test |
|---|---:|---|---|
| Manifold intersection, save and reload | **380 → 22** | The same two localized surface changes and a volume increase of 0.000555293115 | [Rebuild](examples/issue1744/rebuild.py) · [C++](examples/issue1744/regression.cpp) |
| Blender FLOAT union | **132 → 8** | The output stops at x = −23.75, excluding a point at x = 0 strictly inside B | [Short test](examples/omission/minimum/extent.py) · [Probe test](examples/omission/minimum/regression.py) |
| Manifold reflection | **512 → 4** | Four positions acquire twelve vertices with conflicting normals | [C++](examples/mirror/regression.cpp) |

The two tetrahedra in the Blender example attain the smallest possible triangle count for two closed triangular shells. Each triangle must have three distinct neighbors, so each shell requires at least four faces. The reflection example reaches the same lower bound for one shell.

The 22-face intersection is **locally minimal under every simultaneous matching of directed edges to their endpoints**. Two enumerators agreed on [781,070 nonempty matchings](examples/issue1744/batches.json). The input checks rejected 707,451. All 73,619 valid candidates lost the signature. Different paths and other edit types may go smaller. An earlier 32-face result passed every one- and two-edge check.

The original Manifold intermediate fails the input checks. We start with the reporter's two valid operands. The repository distributes an index-only recipe. The [two original attachments](https://github.com/elalish/manifold/issues/1744) are needed for reconstruction. A local export embeds the resulting inputs and the two changed triangle checks in a single C++ file.

## Run the smallest Blender test

Use Blender 5.2.1 LTS or 5.3.1. The first command should raise the specific assertion about the missing part of B on these builds. The next two commands generate and then independently reopen a script-free scene with two objects and a live Boolean modifier.

```sh
case_dir=examples/omission/minimum
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python "$case_dir/extent.py"
blender -b --factory-startup --disable-autoexec --python-exit-code 2 --python examples/omission/scene.py -- save omission.blend "$case_dir"
blender -b --factory-startup --disable-autoexec --python-exit-code 2 --python examples/omission/scene.py -- verify omission.blend "$case_dir"
```

For the search, install `bpy==5.2.1` in a Python 3.13 environment. From the repository root, run the following commands with a new output path.

```sh
python -m solidrift reduce blender --joint-hulls --pairs --out reduced
python -m solidrift reduce blender --joint-hulls --pairs --replay reduced/trace.json
python -I tools/check_blender.py reduced
```

The joint search uses a verified ten-face pilot to choose four original vertices per side. It replaces both original operands at once. Keep convex replacement disabled for a case that needs its original topology. See [the edit and signature contracts](docs/REDUCTION.md) for custom OBJ inputs, independent checks and the other three exports, a diagonal change, a thin hull and a warp with stale tangents.

## What the comparisons show

The score is the percentage of starting triangles remaining, averaged over 48 proposals, then over inputs. Lower scores mean earlier shrinkage. Invalid proposals count. These rows use the opt-in spread search (`--allow-hulls`). A shared proposal limit does not imply equal CPU time. The [processor study](benchmarks/README.md#cpu-budgets) measures that separately.

| Inputs | Spread | Comparator | Per-input outcome |
|---|---:|---:|---|
| 8 held-back barrel shapes, hull and warp | 10.40% | Batched quadrics 11.93% | 4 wins, 4 losses |
| 3 qualifying existing models, warp | 19.22% | meshoptimizer 49.81% | 1 win, 2 ties |
| 8 new reflection cases | 9.93% | meshoptimizer 10.40% | 2 wins, 6 ties |

The reflection advantage comes from reaching four faces sooner on the cube and torus. Random selection tied spread on the existing models. A generator-aware control won on a separate rippled panel. Counter-based delta debugging found smaller inputs than the original default on both [development cases](benchmarks/development.md). Those results informed the new searches. The [measurements](benchmarks/results) include losses, nonmatches, budgets and exclusions.

## Upstream status

Manifold 1744 and 1781 have upstream fixes. The [maintainer's response](https://github.com/elalish/manifold/issues/1744#issuecomment-8136352413) concerned an earlier generated control. They saw no current need for a historical test. The original-operand result was obtained separately. The [Blender case](examples/omission/README.md) is available for human review. No Blender report was submitted. Automated reproduction does not establish maintainer validation, acceptance or adoption.

## Earlier intervention workflow

The original 12-face demo uses midpoint contractions, a volume signature and a reversible intervention. It traces witness vertices back to the full model. The eight-face regression above uses a fixed point and has its own trace format.

[Trace the saved case](#trace-a-patch-to-its-source) · [Try the native case](#try-the-case) · [Open the fresh investigation and reader guide](docs/presentation/README.md) · [Download the native example](https://raw.githubusercontent.com/nazeeh111/Solidrift/759241488e51110d11a94b05a8aca7681bee833a/docs/presentation/solidrift-native-reader.zip)

<picture>
  <source media="(max-width: 600px)" srcset="docs/presentation/witness-mobile.png">
  <img src="docs/presentation/witness.png" alt="Four equal-scale orthographic projections show the 132-triangle original inputs and FLOAT omission, then the 12-triangle reduced witness and the same omission. Yellow wire shows the MANIFOLD comparator, not a proof of the ideal union.">
</picture>

## A failure a maintainer can carry

The recorded **Blender 5.2.1 LTS** run, build **`9e2066aef7ef`**, made 395 native Boolean queries. It accepted 60 contractions, taking **132 triangles to 12**, with both operands remaining valid closed solids under Solidrift's conservative stored-number guard. This is one bounded greedy result, not a globally smallest witness.

The accepted intervention moves three witness vertices whose ancestry covers thirteen original vertices in operand A. Operand B and every face index stay unchanged. The repaired `FLOAT` and `MANIFOLD` outputs have matching oriented triangles, with paired surface separation bounded by **4.272e−6 model units**. Undo restores the original input coordinates exactly and reproduces the omission. This changes the input geometry; it does not fix Blender's implementation or prove the ideal union.

The [native `.blend`](docs/presentation/native/inspection.blend), [editable native script](docs/presentation/native-scene.py), [full report](docs/presentation/case/report.json), [OBJ exports](docs/presentation/case/meshes/witness-A.obj) and [offline viewer](docs/presentation/case/report.html) travel with the example. A second Blender process reopened the scene and OBJ pair, checked all eight displayed mesh data blocks, and repeated the four decisive `FLOAT` queries: original failure, witness failure, accepted repair and restored failure. Read the [guide](docs/presentation/README.md) for exact version, units, display offsets and verification boundaries.

The two input meshes are Manifold's Apache-2.0 regression data, not our original models. Solidrift supplies the reducer, ancestry lift, bounded intervention search, conservative geometry checks and portable inspection workflow. Blender supplies the Boolean implementations; MANIFOLD is a comparator, not ground truth.

The original [19-second geometry tour](https://nazeeh111.github.io/Solidrift/tour.html), [poster](docs/media/solidrift-tour.jpg) and [editable tour source](tools/tour/README.md) remain available. That recorded Original → Reduction → Witness → Repair → Undo investigation samples stored input states and shows only stored native output surfaces. The browser viewer never runs Blender.

## Trace a patch to its source

Clone the repository, then run these commands in its root with Python 3.10 or later. The saved case needs no Blender installation or Python dependencies.

```sh
python -m solidrift verify docs/presentation/case/report.json
python -m solidrift view docs/presentation/case/report.json --out investigation.html
```

Look for `"valid": true` and `"replayed_steps": 60`. Open **investigation.html** and choose an index under **Ancestry → Intervention**. The highlighted witness vertex consumed that original vertex. Choose **Locate** to see all of its sources on the full model, then **Return** to inspect the same step. Arrow keys orbit, plus and minus zoom, and R resets both views.

The viewer shows stored observations. The CLI also checks the original OBJ bytes and replays geometry, ancestry, repair and undo. **Download report** keeps the exact JSON bytes, so the SHA-256 in the reader matches the CLI’s `report_sha256`. Keep the corresponding `originals/` directory beside the downloaded JSON for verification. The archived HTML and ZIP preserve the earlier reader. Generate a new page with `view` for these tracing controls.

## Try the case

Python 3.10 or later. Blender with the `FLOAT` and `MANIFOLD` Boolean solvers. No Python dependencies, cloud service, account or model API.

The bundled demo is verified on Blender `5.3.0 Alpha` (`bad8871dc58d`). A fresh Blender `5.1.2` (`ec6e62d40fa9`) run refuses it because the MANIFOLD comparison output fails the solid checks. Having both solver names does not establish compatibility. See the [backend results](docs/EVIDENCE.md#backend-compatibility). The recorded browser case needs no Blender.

```sh
git clone https://github.com/nazeeh111/Solidrift.git
cd Solidrift
python -m solidrift demo --blender /path/to/blender --out case
```

This runs the native engine from the original operands. The public viewer shows recorded outputs; it does not execute Blender in your browser.

## Investigate your own operands

```sh
python -m solidrift analyze A.obj B.obj --blender /path/to/blender --out my-case
```

Use a new output directory. Your original files are preserved. Accepted input is two triangular OBJ meshes, each one connected, closed and outward-oriented, with at most 256 triangles per operand. Coordinates are imported as Blender's binary32 values; the report records that conversion.

The earlier `analyze` command looks for a `FLOAT` union that returns approximately operand A's signed volume while omitting the larger operand B. It does not detect every kind of Boolean error. Healthy inputs or unsupported failures produce an explicit result rather than a fabricated witness.

## What travels with the bug

- Original bytes and input identities.
- Original, reduced, repaired and restored mesh operands, plus native outputs.
- The accepted contraction trace, source clusters and before/after coordinate patch.
- Validity checks, comparison results, budgets and backend identity.
- An offline HTML viewer and machine-readable JSON report.

The viewer has linked orbit controls, intermediate input-state replay and clickable witness vertices for ancestry. Intermediate native output surfaces are not stored; the viewer says so instead of interpolating invented results.

## A real case, with conventional controls

On the included Manifold regression operands, Blender `5.3.0 Alpha`, build `bad8871dc58d`:

| Observation | Result |
|---|---|
| Original operands | 70 vertices / 132 triangles; both pass the single-shell guard |
| Failure-preserving reduction | 10 vertices / 12 triangles through 60 accepted contractions |
| Ordinary Decimate controls | 11 valid pairs, including equally small and smaller pairs; none retained this failure in the fixed sweep |
| Lifted intervention | Three witness vertices map to 13 original vertices; operand B and all faces stay unchanged |
| Full repaired exports | Matching oriented triangles; paired surface separation bounded by `4.28e-6` model units |
| Undo | Exact original input coordinates restored; native failed surface geometry reproduced |

Switching to MANIFOLD also works on the unchanged full case. Use it if you only need that workaround. Solidrift adds the small witness, the ancestry and the tested reversible intervention. These controls cover one case and one backend build, not all simplifiers or a universal repair algorithm.

## Limits you can inspect

The intervention path uses a bounded greedy search. Its result need not be globally smallest. The solid guard uses rational arithmetic on stored coordinates and conservative topology rules; it is not formally verified. Repair acceptance requires valid output surfaces, volume agreement and an oriented triangle correspondence within a declared tolerance. Equivalent surfaces with different triangulations may be refused. Agreement with MANIFOLD does not prove either output is the ideal mathematical union.

A repair changes input geometry. It does not repair Blender's implementation. The patch records the actual rounded before/after coordinates, and undo uses those stored values. Budgets are checked between native queries; a single query can exceed the search-time budget. The launcher also has a whole-process timeout.

See [the evidence](docs/EVIDENCE.md), [architecture](docs/ARCHITECTURE.md) and [contribution guide](CONTRIBUTING.md).

## Save and replay a checked intervention

For a completed `repaired` report, bind its verified stored evidence to a portable intervention and apply it to the same normalized binary32 geometry. Run `python -m pip install .` in an isolated environment to get the `solidrift` command. For the bundled case, use `docs/presentation/case` in place of `output` below.

```sh
solidrift artifact output/report.json --out intervention.json
solidrift apply output/report.json intervention.json output/originals/A.obj output/originals/B.obj --out applied
solidrift undo output/report.json intervention.json applied/A.obj applied/B.obj --out undone
solidrift replay output/report.json intervention.json output/originals/A.obj output/originals/B.obj --blender /path/to/Blender --out fresh-replay
```

All output paths must be new. `apply` and `undo` check the source-bound report, exact indexed geometry and per-vertex preconditions; they do not launch Blender. `replay` separately checks the recorded Blender version/build and reruns the original failure, full repaired FLOAT/MANIFOLD comparison and actual undo failure. Each completed directory has `result.json`; failed or interrupted runs can leave partial files without that marker. Reuse a fresh path. The hashes bind recorded bytes and code, not authorship; source and report directories must remain stable during use. Agreement with an independent solver is not a proof of the true union, and this remains a bounded failure family and intervention search.

Interventions contain hashes of the engine code. After updating, keep the historical intervention and regenerate a separately named one with `solidrift artifact output/report.json --out rechecked.json`. Compare the report, source and geometry digests, side and changes before use. An older intervention remains usable with the code revision that created it.

Report and intervention paths may be symlinks to regular files. Keep the preserved originals beside the report path you pass to the command. Admission opens the target without blocking on special files, checks the opened descriptor is regular, and enforces the byte limit while reading. Keep input parent directories stable during use; this is not a hostile filesystem sandbox.

## License and provenance

Solidrift's implementation is MIT licensed. The included `Offset3.obj` and `Offset4.obj` fixtures are independently authored data from the [Manifold project](https://github.com/elalish/manifold), retained under Apache-2.0 with their source revision and license. See [fixture license and provenance](solidrift/fixtures/LICENSE). They are regression data, not our original models.
