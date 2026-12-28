"""Replay two panels under fixed aggregate process CPU budgets on Unix."""
import argparse
import json
import platform
from pathlib import Path
import statistics
import time

from solidrift import gate
from solidrift.io import parse_obj
from solidrift.shrink import digest, Mesh
from .cases import fixtures
from .models import compare
from .run import run

ROOT = Path(__file__).with_name('results')
LIMITS = (500_000, 2_000_000, 10_000_000)
PASSES = 3


def cpu():
    # Unix is needed to collect timings, never to inspect the stored data.
    import resource
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time_ns()//1000 + round((children.ru_utime+children.ru_stime)*1_000_000)


def paths(panel):
    if panel not in ('barrel', 'models'):
        raise ValueError('unknown timing panel')
    subdir = 'models/runs' if panel == 'models' else 'barrel'
    return sorted((ROOT/subdir).glob('*.json'))


def load_model(args, record):
    if 'file' in record:
        raw = (args.repo/'test/models'/record['file']).read_bytes()
        mesh = Mesh.read(parse_obj(raw, binary64=True)[0])
    else:
        mesh, = [mesh for op, r, s, mesh in fixtures('barrel')
                 if record['op'].startswith(op) and
                 (r,s) == (record['rings'],record['sectors'])]
    if digest((mesh,)) != record['source'] or not mesh.valid():
        raise ValueError('wrong source geometry or numerical platform')
    return mesh


def measure(args):
    args.output.mkdir()
    metadata = dict(python=platform.python_version(), os=platform.system(),
                    arch=platform.machine(), passes=PASSES, limits_us=LIMITS)
    (args.output/'host.json').write_text(json.dumps(metadata, indent=2)+'\n')
    for panel in ('barrel', 'models'):
        for path in paths(panel):
            record = json.loads(path.read_bytes())
            source = load_model(args, record)
            runs = record['runs']
            measured = {row['method']: [] for row in runs}
            for repetition in range(PASSES):
                offset = (3*repetition) % len(runs)
                for reference in runs[offset:]+runs[:offset]:
                    method = reference['method']
                    label = (path.name, repetition, method)
                    gate.clear_cache()
                    marks = []
                    def tick():
                        marks.append(cpu()-start)
                    start = cpu()
                    if panel == 'barrel':
                        result = run(args.affected, args.control, record['op'], record['rings'],
                                     record['sectors'], source, method, 'barrel', tick)
                    else:
                        result = compare(args, record['op'], source, method, tick)
                    for key in ('curve', 'counts', 'final', 'native'):
                        if result[key] != reference[key]:
                            raise ValueError((label, 'divergence', key))
                    if len(marks) != reference['trials']:
                        raise ValueError((label, 'missing trial'))
                    measured[method].append(marks)
                    print(*label, marks[-1], flush=True)
            out = args.output/(path.stem+'.json')
            out.write_text(json.dumps(dict(source=record['source'], cpu_us=measured),
                                      separators=(',', ':'))+'\n')


def summarize(folder, panel):
    from collections import defaultdict
    host = json.loads((folder/'host.json').read_bytes())
    if (host['passes'] != PASSES or host['limits_us'] != list(LIMITS)
            or not all(isinstance(host[k], str) and host[k] for k in ('python', 'os', 'arch'))):
        raise ValueError('missing host or inconsistent CPU protocol')
    expected = {path.name for name in ('barrel', 'models') for path in paths(name)}
    if len(expected) != 11 or expected | {'host.json'} != {p.name for p in folder.glob('*.json')}:
        raise ValueError('incomplete or unexpected CPU panel')
    samples = defaultdict(list)
    for path in paths(panel):
        record = json.loads(path.read_bytes())
        cost = json.loads((folder/path.name).read_bytes())
        if cost['source'] != record['source'] or set(cost['cpu_us']) != {x['method'] for x in record['runs']}:
            raise ValueError('mismatched source or methods')
        for row in record['runs']:
            marks = cost['cpu_us'][row['method']]
            if len(marks) != PASSES or not all(isinstance(t, list) and len(t) == row['trials']
                     and all(type(x) is int and x > 0 for x in t) and t == sorted(t) for t in marks):
                raise ValueError('incomplete or unordered time trace')
            sizes = [record['initial']] + row['curve']
            for budget in LIMITS:
                faces = [sizes[sum(m <= budget for m in t)] for t in marks]
                samples[row['method'], budget].append(statistics.median(faces)/record['initial'])
    for method in sorted({name for name, _ in samples}):
        print(panel, method, *[round(100*statistics.mean(samples[method, t]), 3) for t in LIMITS])
    return samples


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    for name in ('repo', 'affected', 'control', 'meshopt'):
        parser.add_argument('--'+name, type=Path)
    opts = parser.parse_args()
    engines = (opts.repo, opts.affected, opts.control, opts.meshopt)
    if all(engines):
        measure(opts)
    elif any(engines):
        parser.error('provide all engines and the corpus or none')
    for name in ('barrel', 'models'):
        summarize(opts.output, name)
