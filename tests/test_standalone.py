import json
from pathlib import Path
from unittest import TestCase

from solidrift.defects import blender_case, membership, volume
from solidrift.shrink import Mesh
from solidrift.standalone import measure
from solidrift.regression import blender_script, cpp


class NativeExport(TestCase):
    def test_no_drift(self):
        root = Path(__file__).resolve().parents[1]
        example = root/'examples/omission'
        report = json.loads((example/'trace.json').read_bytes())
        pair = tuple(map(Mesh.read, report['witness']))
        self.assertEqual((example/'regression.py').read_text(), blender_script(pair, report['signature']))
        original, sig = blender_case()
        saved = json.loads((root/'docs/presentation/case/report.json').read_bytes())
        for m in (*pair, *original, *map(Mesh.read, saved['baseline']['outputs'].values())):
            for p in (sig['probe'], (1, 2, 3), m.vertices[0], (-30, 35, 5)):
                self.assertEqual(measure((m.vertices, m.faces), p), (volume(m), membership(m, p)))

    def test_native_cpp_matches_record(self):
        path = Path(__file__).resolve().parents[1]/'examples/diagonal'
        report = json.loads((path/'trace.json').read_bytes())
        m = Mesh.read(report['witness'][0])
        self.assertEqual((path/'regression.cpp').read_text(), cpp(m, report['signature']))
