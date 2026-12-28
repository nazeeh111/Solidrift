"""Compare a fresh terminal path to the index-only public record."""
from hashlib import sha256
import json
from pathlib import Path
import sys


def check_production_path(reference, actual):
    expected = json.loads(Path(reference).read_bytes())
    result = json.loads(Path(actual).read_bytes())
    if 'witness_sha256' in expected:
        indexed = json.dumps(result.pop('witness'), separators=(',', ':'), allow_nan=False)
        result['witness_sha256'] = sha256(indexed.encode('ascii')).hexdigest()
    if result != expected:
        fields = sorted(k for k in result.keys() | expected.keys() if result.get(k) != expected.get(k))
        raise ValueError(('fresh search differs', fields))
    print('fresh path agrees', expected['source'], result['trials'],
          len(result['steps']), result['steps'][-1]['faces'])


if __name__ == '__main__':
    check_production_path(*sys.argv[1:])
