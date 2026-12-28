"""Independent Blender audit from checked-in native geometry only."""
import json
from pathlib import Path
import runpy
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_witness import certificate, verify


def main(root=None):
    import bpy
    root = Path(root) if root else Path(__file__).resolve().parents[1]/'examples/omission'
    trace = json.loads((root/'trace.json').read_bytes())
    test = runpy.run_path(str(root/'regression.py'))
    state = tuple((tuple(map(tuple, x['vertices'])), tuple(map(tuple, x['faces'])))
                  for x in trace['witness'])
    point = trace['signature']['probe']
    if test['operands'] != state or test['point'] != point:
        raise ValueError('native test geometry differs from the saved witness')
    counts = len(bpy.data.objects), len(bpy.data.meshes)

    def omitted(pair):
        verdict, volumes = test['classify'](pair, point)
        if tuple(volumes[:2]) != tuple(map(certificate, pair)):
            raise ValueError('input volume disagreement')
        return verdict == 'omission'

    verify(state, omitted, trace['audit']['checked'], 'omission', trace['audit'].get('pairs'))
    if counts != (len(bpy.data.objects), len(bpy.data.meshes)):
        raise ValueError('leaked Blender data')


if __name__ == '__main__':
    main(*sys.argv[1:])
