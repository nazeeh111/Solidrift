"""Probe an additional Blender build without assuming that it reproduces the defect."""
import json
from pathlib import Path
import runpy
import sys

import bpy

from solidrift.defects import blender_case
from solidrift.shrink import transform, digest

root = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'examples/omission'
test = runpy.run_path(str(root/'regression.py'))
trace = json.loads((root/'trace.json').read_bytes())
state, signature = blender_case()
point = signature['probe']
if digest(state) != trace['source'] or point != test['point']:
    raise ValueError('input mismatch')
print('comparison version', bpy.app.version_string, bpy.app.build_hash)
verdicts = []
for step in [None, *trace['steps']]:
    if step is not None:
        state = transform(state, step['edits'])
        if state is None or digest(state) != step['sha256']:
            raise ValueError('reconstruction mismatch')
    pair = tuple((m.vertices, m.faces) for m in state)
    verdict, volumes = test['classify'](pair, point)
    verdicts.append(verdict)
    if len(verdicts) in (1, len(trace['steps'])+1):
        print('comparison endpoint', len(verdicts)-1, verdict, volumes)
if pair != test['operands']:
    raise ValueError('standalone geometry mismatch')
print('observations', len(verdicts), 'omissions', verdicts.count('omission'))
if all(v == 'omission' for v in verdicts):
    # Repeat the independent check only for an intact failure path.
    runpy.run_path(str(Path(__file__).with_name('check_blender.py')), run_name='__main__')
