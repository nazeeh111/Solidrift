import copy
import json
import unittest
from unittest.mock import patch
from pathlib import Path

from solidrift.defects import canopy, volume
from solidrift.roundtrip import defect, faces, obj, read_pair, stable, verify_measurements
from solidrift.shrink import audit, digest, replay, search
from tools.check_witness import certificate, double_neighbors, neighbors


class TestRoundtrip(unittest.TestCase):
    def test_metadata_and_geometry(self):
        hint = b'# tolerance = 0.00001\n# epsilon = 1.0e-12\n'
        original = canopy(0)
        payload = obj(original, hint)
        state, hints = read_pair([payload, payload])
        self.assertEqual(state, (original, original))
        self.assertEqual(hints, (hint, hint))
        with self.assertRaises(ValueError):
            read_pair([payload, hint+payload])
        with self.assertRaises(ValueError):
            read_pair([payload, b'v 0 0 0\n'])

    def test_face_signature_and_control(self):
        m = canopy(0)
        state = (m, m)
        stats = dict(status=0, vertices=5, faces=6, volume=volume(m))
        result = dict(a=stats, b=stats, c=stats,
                      d=dict(stats, faces=4, volume=volume(m)+.01), delta=.01)
        lines = ['0 0 0 1 0 0 0 1 0']*6 + ['1 0 0 0 1 0 0 0 1']*4
        self.assertEqual(faces([lines[0]]), faces(['1 0 0 0 1 0 0 0 0']))
        self.assertNotEqual(faces([lines[0]]), faces(['0 0 0 0 1 0 1 0 0']))
        sig = defect(state, result, lines)
        self.assertEqual(defect(state, result, lines, sig), sig)
        self.assertIsNone(defect(state, dict(result, delta=-.01), lines, sig))
        self.assertIsNone(defect(state, dict(result, delta=.012), lines, sig))
        self.assertIsNone(defect(state, result, [lines[-1]]*10, sig))
        self.assertIsNone(defect(state, result, lines, dict(sig, added='other')))
        self.assertTrue(stable(state, result, dict(result, d=stats, delta=0)))
        self.assertFalse(stable(state, result, result))

    def test_index_only_trace(self):
        source = (canopy(1),)
        oracle = lambda _: True
        out, trace = search(source, {}, oracle)
        trace['audit'] = audit(out, oracle)
        trace['witness_sha256'] = digest(out)
        del trace['witness']
        for step in trace['steps']:
            del step['sha256']
        self.assertTrue(replay(source, trace, {}, oracle)['minimal'])
        for field in ('trials', 'budget', 'counts', 'witness_sha256'):
            bad = copy.deepcopy(trace)
            bad[field] = True
            with self.assertRaises(ValueError):
                replay(source, bad, {}, oracle)
        trace['audit']['minimal'] = 1
        with self.assertRaises(ValueError):
            replay(source, trace, {}, oracle)

    def test_independent_surface_certificate(self):
        root = Path(__file__).resolve().parents[1]/'examples'
        for name in ('diagonal', 'omission'):
            data = json.loads((root / name / 'trace.json').read_bytes())
            pair = tuple((tuple(map(tuple, m['vertices'])), tuple(map(tuple, m['faces'])))
                         for m in data['witness'])
            self.assertTrue(all(map(certificate, pair)))
            invalid = sum(not all(map(certificate, n)) for _, n in neighbors(pair))
            self.assertEqual(invalid, data['audit']['checked']['invalid'])
            v, f = pair[0]
            self.assertIsNone(certificate((v, f[:-1])))
            self.assertIsNone(certificate((v, tuple(face[::-1] for face in f))))

    def test_final_measurements_are_checked(self):
        m = canopy(0)
        data = obj(m, b'')
        values = dict(status=0, vertices=5, faces=6, volume=volume(m))
        test = dict(a=values, b=values, c=values, d=values, delta=0.)
        record = {'measurements': {'affected': test, 'control': dict(test, delta=0)}}
        with patch('solidrift.roundtrip.observe', return_value=(test, [])):
            verify_measurements((m,m), [data,data], record, 'old', 'fixed')
            for target in ('vertices', 'volume', 'status', 'delta'):
                wrong = copy.deepcopy(record)
                metric = wrong['measurements']['control']
                if target == 'delta':
                    metric[target] = False
                else:
                    metric['c'][target] = 123
                with self.assertRaises(ValueError):
                    verify_measurements((m,m), [data,data], wrong, 'old', 'fixed')

    def test_independent_pairs(self):
        folder = Path(__file__).resolve().parents[1]/'examples'
        expected = json.loads((folder/'pair-audits.json').read_text())
        for name in ('omission', 'diagonal', 'warp', 'hull'):
            report = json.loads((folder/name/'trace.json').read_text())
            pair = tuple((tuple(map(tuple, m['vertices'])), tuple(map(tuple, m['faces'])))
                         for m in report['witness'])
            moves = list(double_neighbors(pair))
            self.assertEqual(len(moves), sum(expected[name].values()))
            self.assertEqual(sum(not all(map(certificate, c)) for e, c in moves),
                             expected[name]['invalid'])
