"""Exercise the package-free demo export in a new Python/bpy process."""
import json
from pathlib import Path
import subprocess
import sys

root = Path(sys.argv[1])
trace = json.loads((root / 'trace.json').read_bytes())
if not trace['audit']['minimal'] or not trace['steps']:
    raise RuntimeError('no locally minimal reduction')
# Print the complete edit path for readers without artifact access.
for step in trace['steps']:
    print('contraction', step['trial'], json.dumps(step['edits'], separators=(',', ':')))
print('witness', trace['steps'][-1]['sha256'])
result = subprocess.run([sys.executable, '-I', str(root / 'regression.py')],
                        capture_output=True, text=True, timeout=90)
print(result.stdout)
if result.returncode != 1 or not result.stderr.strip().endswith(
        'AssertionError: FLOAT dropped the second operand at the probe'):
    raise RuntimeError(f'unexpected regression outcome {result.returncode}: {result.stderr}')
