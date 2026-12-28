"""Validate the results and compute equal-weight, normalized size curves."""
from collections import defaultdict
import json
from pathlib import Path
import statistics
import sys


def summarize(folder):
    scores = defaultdict(list)
    for path in sorted(Path(folder).glob('*.json')):
        d = json.loads(path.read_bytes())
        if not d['runs'] and d.get('excluded') == 'signature absent':
            print(path.stem, 'signature absent')
            continue
        for row in d['runs']:
            seq = row['curve']
            limit = d['max_trials']
            if not (0 < len(seq) == row['trials'] <= limit == 48 and
                    row['seconds'] < d['max_seconds'] and
                    4 <= row['faces'] == seq[-1] <= seq[0] <= d['initial'] and
                    seq == sorted(seq, reverse=True) and sum(row['counts'].values()) == len(seq)
                    and row['native'] == len(seq)-row['counts'].get('invalid', 0)):
                raise ValueError(path)
            score = sum(seq + [seq[-1]]*(limit-len(seq))) / (limit*d['initial'])
            scores[row['method']].append((score, row['faces'], row['seconds'],
                                          seq.index(seq[-1])+1))
    if not scores or len(set(map(len, scores.values()))) != 1:
        raise ValueError('unbalanced results')
    print('method, n, mean remaining %, total final faces, seconds, mean first best trial')
    for name, rows in sorted(scores.items()):
        scores_, faces, seconds, trials = zip(*rows)
        print(name, len(rows), round(100*statistics.mean(scores_), 3), sum(faces),
              round(sum(seconds), 3), round(statistics.mean(trials), 2))
    return scores


if __name__ == '__main__':
    for name in sys.argv[1:]:
        print(name)
        summarize(name)
