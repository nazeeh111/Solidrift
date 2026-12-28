"""Compare a complete fresh reproduction with the tracked panel evidence."""
import argparse
import json
from pathlib import Path
from .validate import all_panels, reflection


def without_time(data):
    for row in data.get('runs', []):
        row.pop('seconds', None)
    return data


def compare(expected, replay, *, mirror=False):
    check = reflection if mirror else all_panels
    count = check(expected)
    if check(replay) != count:
        raise ValueError('different experiment counts')
    checked = 0
    panels = ('.',) if mirror else ('initial', 'skew', 'ripple', 'barrel', 'models')
    for panel in panels:
        members = lambda d: {f.relative_to(d) for f in (d/panel).rglob('*.json')}
        if members(expected) != members(replay):
            raise ValueError(f'changed panel membership in {panel}')
        for member in sorted(members(expected)):
            a, b = [without_time(json.loads((root/member).read_bytes()))
                    for root in (expected, replay)]
            if a != b:
                if a.get('runs') and b.get('runs'):
                    for x, y in zip(a['runs'], b['runs']):
                        changed = [k for k in x.keys() | y.keys() if x.get(k) != y.get(k)]
                        if changed:
                            raise ValueError((str(member), x.get('method'), sorted(changed)))
                raise ValueError(f'source or measurement mismatch: {member}')
            checked += len(a.get('runs', ()))
    if checked != count:
        raise ValueError('partial comparison')
    return checked


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--reflection', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).parent/'results'
    print(compare(root/'reflection' if args.reflection else root, args.directory, mirror=args.reflection),
          'matching comparisons, excluding only elapsed seconds')
