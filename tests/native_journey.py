"""Exercise the native Boolean adapter with Blender's optional Python module.

Run in a disposable Python 3.13 environment with bpy 5.2.1 and this wheel.
This is a cross-platform regression probe, separate from the matching-build
replay command. No historical files are edited.
"""
import json
from pathlib import Path

import bpy

from solidrift.artifact import from_report, geometry_hash, operands, transform
from solidrift.engine import Budget, metrics, quality
from solidrift.native import union
from solidrift.reducer import failure_signature
from solidrift.verify import span_of


def main():
    root = Path(__file__).resolve().parents[1] / 'docs/presentation/case'
    artifact = from_report(root / 'report.json')
    identity = {'version': bpy.app.version_string, 'build_hash': bpy.app.build_hash.decode()}
    print(json.dumps({'native_module': identity, 'recorded_executable': artifact['backend']}), flush=True)
    sources = operands([root / 'originals' / name for name in ('A.obj', 'B.obj')])
    witness = json.loads((root / 'report.json').read_bytes())['reduction']['operands']
    budget = Budget(16, 60)
    objects = len(bpy.data.objects)
    meshes = len(bpy.data.meshes)

    def confirm_failure(pair):
        result = budget.evaluate(pair, 'FLOAT', union, 'baseline')
        signature = failure_signature([metrics(m) for m in pair], result)
        assert signature['matches'], signature
        return signature['output_volume']

    original_volume = confirm_failure(sources)
    witness_volume = confirm_failure(witness)
    repaired = transform(artifact, sources)
    accepted, comparison = quality(repaired, union, budget, span_of(sources))
    assert accepted, comparison
    restored = transform(artifact, repaired, undo=True)
    assert [geometry_hash(x) for x in restored] == artifact['before_geometry_sha256']
    restored_volume = confirm_failure(restored)
    assert budget.queries == 5
    assert (len(bpy.data.objects), len(bpy.data.meshes)) == (objects, meshes)
    print(json.dumps({'queries': budget.queries, 'original_float': original_volume,
                      'witness_float': witness_volume, 'undo_float': restored_volume,
                      'repaired': comparison['surface_correspondence']}))


if __name__ == '__main__':
    main()
