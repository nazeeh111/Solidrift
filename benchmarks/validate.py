"""Cross-check every published panel, including exclusions and trial accounting."""
from collections import Counter
from pathlib import Path
import json
import math
import re

from .cases import fixtures
from .costs import summarize as summarize_cpu
from .models import METHODS, REVISION
from .summary import summarize
from .development import LIMIT as PAIR_LIMIT, METHODS as PAIR_METHODS, score
from .reflection import CAP, NAMES, ORDERS, PARENT, REPAIRED


def require(test, context):
    if not test:
        raise ValueError(f'inconsistent evidence: {context}')


def check_hash(value):
    require(isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value), 'geometry digest')


def check_observations(op, n, record):
    old, new = record['affected'], record['control']
    require(len(old) == len(new) == (6 if op in ('warp', 'mirror') else 5), 'native fields')
    require(all(type(x) in (int, float) and math.isfinite(x) for x in old+new), 'native numbers')
    require(old[1] == new[1] == n and old[0] > 0 and
            math.isclose(old[0], new[0], rel_tol=2.1e-8), 'input load')
    if op == 'mirror':
        require(all(x >= 0 and int(x) == x for x in old[2:]+new[2:]), 'reflection counts')
        require(old[2] == new[2] == new[3] >= 4 and new[4] == new[5] == 0, 'reference reflection')
        require(old[3] > old[2] and 0 < old[4] <= min(old[2], old[3]-old[2])
                and old[4] <= old[5] <= old[3], 'conflicting normals')
    elif op == 'warp':
        require(old[2] == old[3] > 0 and new[2] > 0 and new[3] == 0, 'stale tangents')
        require(all(math.isclose(x[4], 2*x[0], rel_tol=1e-8) for x in (old, new)), 'stretch')
        require(old[5] > 1.001*old[4] and math.isclose(new[5], new[4], rel_tol=1e-8), 'refinement')
    else:
        require(op in ('hull', 'hull-deficit'), 'unknown operation')
        require(old[2] == new[2] == 0 and min(old[3], new[3]) > 0, 'hull status')
        require(old[4] < 0 if op == 'hull' else 0 < old[4] < .5*old[0], 'hull branch')
        require(new[4] >= .99999999*new[0], 'reference volume')


def case(record, methods, seconds, external=False):
    check_hash(record['source'])
    name, initial = record['op'], record['initial']
    require(type(initial) is int and initial >= 4, 'input size')
    require(record['max_trials'] == 48 and record['max_seconds'] == seconds, 'budget')
    require(Counter(row['method'] for row in record['runs']) == Counter(methods), 'method set')
    check_observations(name, initial, record)
    for row in record['runs']:
        if 'incomplete' in row:
            raise ValueError(f"incomplete run: {row['method']}")
        check_observations(name, row['faces'], row)
        check_hash(row['final'])
        curve = row['curve']
        counts = row['counts']
        trials = len(curve)
        require(0 < trials == row['trials'] <= 48 and row['faces'] == curve[-1], 'trial count')
        require(set(counts) <= {'kept', 'invalid', 'changed', 'reference'} and
                all(type(n) is int and n >= 0 for n in counts.values()), 'decision counts')
        require(sum(counts.values()) == trials and
                row['native'] == trials-counts.get('invalid', 0), 'query accounting')
        require(all(type(n) is int and n >= 4 and not n % 2 for n in curve), 'triangle counts')
        require([initial]+curve == sorted([initial]+curve, reverse=True), 'descent')
        changes = [k+1 for k, (prev, curr) in enumerate(zip([initial]+curve, curve)) if prev > curr]
        require(len(changes) == counts.get('kept', 0), 'successful steps')
        require(0 <= row['seconds'] < seconds, 'time limit')
        if external:
            require(row['references'] == counts.get('kept', 0)+counts.get('reference', 0)
                    <= row['native'], 'control accounting')
            require([trial for trial, _ in row['path']] == changes, 'accepted path')
            for _, identity in row['path']:
                check_hash(identity)
            require((row['path'][-1][1] if changes else record['source']) == row['final'], 'endpoint')
            if row['method'] == 'spread':
                require(row['audit'] == {'minimal': True, 'checked': {'invalid': 12}}
                        and row['faces'] == 4, 'external audit')


def all_panels(root):
    total = 0
    for panel, mode in [('initial', False), ('skew', True), ('ripple', 'ripple'), ('barrel', 'barrel')]:
        names = {'guided', 'ddmin', 'qem', 'batch-qem', 'generator'}
        if mode:
            names.update(('spread', 'random-hull'))
        if mode == 'barrel':
            names.add('mixed')
        expected = {(op, r, s) for op, r, s, _ in fixtures(mode)}
        for path in sorted((root/panel).glob('*.json')):
            data = json.loads(path.read_bytes())
            op, r, s = data['op'], data['rings'], data['sectors']
            key = (op.split('-')[0], r, s)
            require(key in expected and data['initial'] == 2*r*s, path.name)
            expected.remove(key)
            if panel == 'skew' and op == 'hull':
                require(not data['runs'] and data['excluded'] == 'signature absent'
                        and data['affected'][4] >= 0, path.name)
                continue
            case(data, names, 300 if panel == 'barrel' else 120)
            total += len(names)
        require(not expected, panel)
    manifest = json.loads((root/'models/manifest.json').read_bytes())
    require(manifest['revision'] == REVISION and len(manifest['models']) == 30, 'model corpus')
    models = {}
    for item in manifest['models']:
        check_hash(item['sha256'])
        require(item['file'] not in models, 'repeated model')
        models[item['file']] = item
    expected = {(name, entry['op']) for name, item in models.items()
                for entry in item.get('cases', []) if not entry['excluded']}
    require(len(expected) == 3, 'matched models')
    for path in sorted((root/'models/runs').glob('*.json')):
        data = json.loads(path.read_bytes())
        key = data['file'], data['op']
        require(key in expected, 'external case')
        expected.remove(key)
        source = models[data['file']]
        require(source['source'] == data['source'] and source['faces'] == data['initial'], 'model identity')
        require(any(all(entry[k] == data[k] for k in ('op', 'affected', 'control'))
                    for entry in source['cases']), 'baseline observations')
        case(data, METHODS, 300, external=True)
        total += len(METHODS)
    require(not expected, 'missing external case')
    return total


def reflection(folder):
    paths = sorted(folder.glob('*.json'))
    require({p.stem for p in paths} == set(NAMES), 'mirror inputs')
    total = 0
    for path in paths:
        data = json.loads(path.read_bytes())
        require((data['parent'],data['fix']) == (PARENT,REPAIRED), 'mirror versions')
        require((data['op'],data['shape']) == ('mirror',path.stem), 'mirror case')
        require(data['vertices'] == data['affected'][2], 'initial vertex count')
        check_hash(data['input_bytes'])
        if path.stem == 'sphere32':
            check_observations('mirror', 512, data['constructor'])
            require(data['initial'] == 512 and data['vertices'] == 258, 'reported sphere')
        case(data, ORDERS, CAP, external=True)
        total += len(ORDERS)
    return total


def development(folder):
    panel = {}
    for name, fn in [('issue1744','recipe.json'), ('omission','trace.json')]:
        source = Path(__file__).resolve().parents[1]/'examples'/name/fn
        trace = json.loads(source.read_bytes())
        data = json.loads((folder/(name+'.json')).read_bytes())
        require(data['source'] == trace['source'] and data['case'] == name, 'development input')
        require(data['initial'] == (380 if name == 'issue1744' else 132) and
                data['limit'] == PAIR_LIMIT, 'pair budget and size')
        require(tuple(row['method'] for row in data['runs']) == PAIR_METHODS, 'pair methods')
        scores = {}
        for row in data['runs']:
            check_hash(row['final'])
            counts = row['counts']
            path = row['path']
            require(set(counts) <= {'invalid', 'changed', 'kept'} and
                    all(type(x) is int and x >= 0 for x in counts.values()), 'pair decisions')
            require(sum(counts.values()) == row['trials'] <= PAIR_LIMIT and
                    counts.get('kept',0) == len(path), 'pair trials')
            require(all(type(x) is int for item in path for x in item) and
                    (not path or path[-1][0] <= row['trials']), 'pair curve')
            require(row['faces'] == (path[-1][1] if path else data['initial']), 'final count')
            if row['method'] == 'guided':
                require(path == [[s['trial'],s['faces']] for s in trace['steps']]
                        and row['final'] == trace.get('witness_sha256',trace['steps'][-1].get('sha256')),
                        'original reduction path')
            scores[row['method']] = (score(data['initial'],path), row['faces'])
        panel[name] = scores
    return panel


if __name__ == '__main__':
    root = Path(__file__).parent/'results'
    print(all_panels(root), 'comparisons checked')
    for name in ('initial', 'skew', 'ripple', 'barrel', 'models/runs'):
        print(name)
        summarize(root/name)
    print('Median fraction per input, mean percentage at 0.5, 2 and 10 CPU seconds')
    for name in ('barrel', 'models'):
        summarize_cpu(root/'cpu', name)
    pairs = development(root/'development')
    print('Development pairs (reported separately)')
    for case_name, table in pairs.items():
        for method, (r, n) in table.items():
            print(case_name, method, round(r,3), n)
    print(reflection(root/'reflection'), 'reflection comparisons checked')
    summarize(root/'reflection')
