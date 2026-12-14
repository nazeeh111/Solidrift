"""Time one cold saved-case replay without measuring native solver speed."""
import hashlib
import json
from pathlib import Path
import platform
import time

from solidrift.verify import verify


def main():
    case = Path(__file__).resolve().parents[1] / 'docs/presentation/case/report.json'
    checksum = hashlib.sha256(case.read_bytes()).hexdigest()
    wall = time.perf_counter()
    cpu = time.process_time()
    result = verify(case)
    cpu = time.process_time() - cpu
    wall = time.perf_counter() - wall
    assert result['valid'] and result['replayed_steps'] == 60
    print(json.dumps({'report_sha256': checksum, 'python': platform.python_version(),
                      'steps': result['replayed_steps'], 'process_cpu_seconds': cpu,
                      'elapsed_seconds': wall}))


if __name__ == '__main__':
    main()
