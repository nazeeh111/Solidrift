from copy import deepcopy
from unittest import TestCase

from benchmarks.counter import counter_order
from solidrift.defects import canopy
from solidrift.orders import CounterOrder, multistart, strategies
from solidrift.shrink import audit, digest, replay, search, size


class Orders(TestCase):
    def test_reindexed_counter_matches_original_projection(self):
        start = (canopy(1), canopy(2))
        state = start
        path = []
        for i, trial in enumerate(counter_order(lambda: state), start=1):
            if trial and all(m.valid() for m in trial) and size(trial) >= 12:
                path.append((i, digest(trial)))
                state = trial
        end, report = search(start, {}, lambda s: size(s) >= 12, 5000, CounterOrder())
        self.assertEqual([(s['trial'], s['sha256']) for s in report['steps']], path)
        self.assertEqual(end, state)

    def test_budget_and_replay(self):
        start = (canopy(1),)
        for budget in (1, 150, 3000):
            for pairs in (False, True):
                accept = lambda s: size(s) >= 6
                state, report = multistart(start, {}, accept, budget, pairs=pairs)
                self.assertLessEqual(report['trials'], budget)
                self.assertEqual(report['trials'], sum(report['exploration']['totals'].values()))
                self.assertEqual(report['trials'], sum(a['trials'] for a in report['exploration']['attempts']))
                report['audit'] = audit(state, accept, pairs=pairs)
                self.assertEqual(replay(start, report, {}, accept, pairs=pairs), report['audit'])
                self.assertEqual(report['witness'], [m.data() for m in state])

    def test_every_strategy_produces_replayable_moves(self):
        start = (canopy(1),)
        for name, generate in strategies():
            with self.subTest(name=name):
                accept = lambda _: True
                state, report = search(start, {}, accept, 100, generate)
                report['audit'] = audit(state, accept)
                self.assertTrue(replay(start, deepcopy(report), {}, accept)['minimal'])

    def test_exploration_metadata(self):
        start = (canopy(1),)
        accept = lambda s: size(s) >= 6
        state, report = multistart(start, {}, accept, 5000, pairs=True)
        report['audit'] = audit(state, accept, pairs=True)
        for mutation in ('selected', 'totals', 'endpoint', 'trials', 'missing'):
            bad = deepcopy(report)
            route = bad['exploration']
            if mutation == 'selected':
                route['selected'] = 'unknown'
            elif mutation == 'totals':
                route['totals']['retained'] += 1
            elif mutation == 'endpoint':
                route['attempts'][-1]['final'] = '0'*64
            elif mutation == 'trials':
                route['attempts'][0]['trials'] = False
            else:
                del bad['exploration']
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                replay(start, bad, {}, accept, pairs=True)
