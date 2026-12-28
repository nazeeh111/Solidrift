"""Generate LaTeX table rows from complete per-trial evidence, without double rounding."""
import argparse
from contextlib import redirect_stdout
import io
from pathlib import Path
from statistics import mean
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from benchmarks.summary import summarize
from benchmarks.costs import summarize as cpu_scores, LIMITS
from benchmarks.validate import all_panels, development, reflection
import json

DATA = ROOT/'benchmarks/results'
LABELS = {'ddmin':'Delta debugging', 'qem':'Single QEM', 'batch-qem':'Batched QEM',
          'generator':'Generator', 'guided':'Default', 'random-hull':'Random subset',
          'spread':'Spread', 'mixed':'Mixed', 'meshoptimizer':'meshoptimizer', 'cdd':'Counter DD'}


def row(fields):
    return ' & '.join(fields) + r'\\' + '\n'


def complete_rows():
    if all_panels(DATA) != 195 or reflection(DATA/'reflection') != 72:
        raise ValueError('unexpected number of comparisons')
    with redirect_stdout(io.StringIO()):
        panels = [summarize(DATA/f) for f in ('initial','skew','ripple','barrel')]
        external = summarize(DATA/'models/runs')
        mirrors = summarize(DATA/'reflection')
        times = [cpu_scores(DATA/'cpu', name) for name in ('barrel', 'models')]

    def score(runs, method):
        return f"{100*mean(x[0] for x in runs[method]):.2f}" if method in runs else '--'

    yield 'panels.tex', ''.join(
        row([LABELS[name], *(score(panel, name) for panel in panels),
             str(sum(x[1] for x in panels[-1][name]))])
        for name in LABELS if name in panels[-1])
    yield 'models.tex', ''.join(
        row([LABELS[name], score(external, name), str(sum(x[1] for x in external[name])),
             f"{mean(x[3] for x in external[name]):.2f}"])
        for name in ('spread','mixed','random-hull','batch-qem','qem','guided','ddmin','meshoptimizer'))
    yield 'cpu.tex', ''.join(
        row([label, *(f'{100*mean(data[name, limit]):.2f}' if (name, limit) in data else '--'
                      for data in times for limit in LIMITS)])
        for name, label in LABELS.items() if name != 'cdd')
    batches = json.loads((ROOT/'examples/issue1744/batches.json').read_text())
    keys = ('all', 'invalid', 'changed')
    yield 'matchings.tex', (''.join(row([k, *(f'{batches[key].get(k,0):,}' for key in keys)])
                            for k in batches['all']) + r'\midrule' + '\n'
                            + row(['Total', *(f'{sum(batches[key].values()):,}' for key in keys)]))
    dev = development(DATA/'development')
    yield 'development.tex', ''.join(
        row([LABELS[name], *(v for pane in dev.values()
                            for v in (f'{pane[name][0]:.2f}', str(pane[name][1])))])
        for name in dev['omission'])
    linux = json.loads((DATA/'mirror-linux.json').read_bytes())['methods']
    yield 'reflection.tex', ''.join(
        row([LABELS[name], f'{100*mean(x[0] for x in mirrors[name]):.3f}', str(sum(x[1] for x in mirrors[name])),
             f"{linux[name]['mean_remaining']:.3f}", str(linux[name]['final_faces'])])
        for name in ('spread','mixed','meshoptimizer','random-hull','batch-qem',
                     'guided','ddmin','cdd','qem'))


def tables():
    for filename, rows in complete_rows():
        # End the last row in the main source, after the input command.
        suffix = '\\\\\n'
        if not rows.endswith(suffix):
            raise ValueError(f'bad row terminator for {filename}')
        yield filename, rows[:-len(suffix)] + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    for filename, rows in tables():
        path = HERE/filename
        if args.check:
            if path.read_text() != rows:
                raise SystemExit(f'outdated data table {filename}')
        else:
            path.write_text(rows)
        print(filename, len(rows.splitlines()), 'rows')


if __name__ == '__main__':
    main()
