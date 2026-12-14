"""Replay identity and corruption cases using the preserved 5.2.1 investigation."""
from argparse import Namespace
import json
from pathlib import Path
import re
import tempfile
import unittest

from solidrift.cli import view
from solidrift.io import InputError, parse_report
from solidrift.verify import verify

CASE = Path(__file__).resolve().parents[1] / 'docs/presentation/case/report.json'


class TraceTests(unittest.TestCase):
    def test_preserved_record(self):
        self.assertEqual(verify(CASE)['replayed_steps'], 60)

    def test_first_contraction_is_bound_to_its_predecessor(self):
        for key, value in [('step', 99), ('step', True), ('operand_name', 'B.obj'),
                           ('edge', [False, 2]), ('edge', [2, 0]), ('native_query', 1),
                           ('native_query', 999), ('source_edge', [[False], [2]]),
                           ('vertex_before', [[12345, 0, 0]]), ('vertex_after', [1, 2, 3])]:
            report = json.loads(CASE.read_bytes())
            report['reduction']['accepted_steps'][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(InputError):
                verify(CASE, report=report)

    def test_repair_identity_is_typed_and_bound_to_the_trial(self):
        for key, value in [('side', False), ('vertices', [True, 2, 4]),
                           ('vertices', [1, 2, 4, 4]), ('delta', [False, 0, 0]),
                           ('seed_face', 0)]:
            report = json.loads(CASE.read_bytes())
            trial = report['repair']['accepted']['intervention']
            if key == 'delta':
                value = [False, *trial['delta'][1:]]
            trial[key] = value
            report['repair']['attempts'][-1] = trial
            with self.subTest(key=key), self.assertRaises(InputError):
                verify(CASE, report=report)

    def test_reject_boolean_indices_in_each_correspondence(self):
        for stage in ('witness_check', 'full_check'):
            report = json.loads(CASE.read_bytes())
            mapping = report['repair']['accepted'][stage]['surface_correspondence']['vertex_mapping']
            mapping[mapping.index(0)] = False
            with self.subTest(stage=stage), self.assertRaisesRegex(InputError, 'correspondence'):
                verify(CASE, report=report)

    def test_refuse_ambiguous_json(self):
        for data in (b'{"schema_version":true}', b'{"schema_version":1,"result":1e999}',
                     b'{"schema_version":1,"stage":{"side":0,"side":1}}'):
            with self.subTest(data=data), self.assertRaises(InputError):
                parse_report(data)

    def test_embedded_report_retains_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            src = Path(directory) / 'report.json'
            dst = Path(directory) / 'report.html'
            data = b'\xef\xbb\xbf' + CASE.read_bytes().replace(b'\n', b'\r\n')
            src.write_bytes(data)
            view(Namespace(report=src, out=dst))
            encoded = re.search(r'<script id="solidrift-data" type="application/json">(.*?)</script>',
                                dst.read_text(), re.DOTALL).group(1)
            self.assertEqual(json.loads(encoded).encode('utf-8'), data)
