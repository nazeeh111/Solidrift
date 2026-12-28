"""A signature on the composite intersection, serialization and reload operation."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess

from .defects import volume
from .guard import cross, dot, sub
from .io import parse_obj
from .shrink import Mesh

# The native OBJ format honors these exact comment forms, unlike plain OBJ.
_HINT = re.compile(rb'# (tolerance|epsilon) = (-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?)\s*')


def read_pair(raw):
    state, hints = [], []
    for payload in raw:
        mesh = Mesh.read(parse_obj(payload, binary64=True, max_faces=512)[0])
        if not mesh.valid():
            raise ValueError('invalid intersection operand')
        metadata = {}
        for line in payload.splitlines():
            match = _HINT.fullmatch(line)
            if match:
                k, v = match.groups()
                if k in metadata or len(v) > 64 or not 0 <= float(v) <= 1e6:
                    raise ValueError('invalid native OBJ precision hint')
                metadata[k] = v
        state.append(mesh)
        hints.append(b''.join(b'# '+k+b' = '+v+b'\n' for k, v in metadata.items()))
    if len(state) != 2:
        raise ValueError('two intersection operands required')
    return tuple(state), tuple(hints)


def obj(mesh, hints):
    rows = ['v ' + ' '.join(map(repr, p)) for p in mesh.vertices]
    rows.extend('f ' + ' '.join(str(i+1) for i in f) for f in mesh.faces)
    return hints + ('\n'.join(rows)+'\n').encode('ascii')


def observe(engine, payloads, boundary=True):
    request = b''.join(str(len(p)).encode('ascii') + b'\n' + p for p in payloads)
    command = [str(Path(engine).resolve())] + (['--boundary'] if boundary else [])
    response = subprocess.check_output(command, input=request, timeout=30,
                                       stderr=subprocess.PIPE).decode('ascii').splitlines()
    if len(response) < 4:
        raise ValueError('incomplete roundtrip response')
    result = {}
    for name, line in zip('abcd', response[:4]):
        status, vertices, faces, value = line.split()
        if not math.isfinite(float(value)) or min(int(vertices), int(faces)) < 0:
            raise ValueError('malformed roundtrip measurement')
        result[name] = dict(status=int(status), vertices=int(vertices),
                            faces=int(faces), volume=float(value))
    result['delta'] = result['d']['volume'] - result['c']['volume']
    expected = 4 + (result['c']['faces'] + result['d']['faces'] if boundary else 0)
    if len(response) != expected:
        raise ValueError('inconsistent native triangle counts')
    return result, response[4:]


def faces(lines):
    """Multiset of oriented triangles, invariant to cyclic indexing."""
    out = Counter()
    for line in lines:
        values = tuple(map(float, line.split()))
        if len(values) != 9 or not all(map(math.isfinite, values)):
            raise ValueError('malformed native triangle')
        points = tuple(tuple(round(x, 9) for x in values[i:i+3]) for i in (0, 3, 6))
        out[min(points, points[1:]+points[:1], points[2:]+points[:2])] += 1
    return out


def feature(face):
    # Keep coordinates private when publishing an index-only recipe.
    return hashlib.sha256(json.dumps(face, separators=(',', ':')).encode()).hexdigest()


def area_key(face):
    a, b, c = face
    n = cross(sub(b, a), sub(c, a))
    return dot(n, n), face


def valid_run(state, result):
    if any(result[k]['status'] or result[k]['faces'] < 4 or
           result[k]['volume'] <= 0 for k in 'abcd'):
        return False
    return all(result[k]['faces'] == len(mesh.faces)
               and result[k]['vertices'] == len(mesh.vertices)
               and math.isclose(result[k]['volume'], volume(mesh), rel_tol=1e-8)
               for k, mesh in zip('ab', state))


def defect(state, result, lines, signature=None):
    if not valid_run(state, result) or result['d']['faces'] >= result['c']['faces']:
        return None
    gain = result['delta']
    if gain <= 1e-9 * result['c']['volume']:
        return None
    if signature and not math.isclose(gain, signature['gain'], rel_tol=1e-5):
        return None
    cut = result['c']['faces']
    c, d = faces(lines[:cut]), faces(lines[cut:])
    lost, added = c - d, d - c
    if not lost or not added:
        return None
    if signature:
        if (signature['lost'] not in {feature(t) for t in lost} or
                signature['added'] not in {feature(t) for t in added}):
            return None
        return signature
    return dict(family='intersection-reload-gain-v1', gain=gain,
                lost=feature(max(lost, key=area_key)), added=feature(max(added, key=area_key)))


def stable(state, original, control):
    return (valid_run(state, control)
            and original['c']['faces'] == control['c']['faces'] == control['d']['faces']
            and math.isclose(original['c']['volume'], control['c']['volume'], rel_tol=1e-8)
            and math.isclose(control['c']['volume'], control['d']['volume'], rel_tol=1e-10))


def prepare(raw, affected, fixed):
    state, hints = read_pair(raw)
    original, lines = observe(affected, raw)
    control, _ = observe(fixed, raw, False)
    signature = defect(state, original, lines)
    if signature is None or not stable(state, original, control):
        raise ValueError('no controlled intersection/reload signature')
    signature['inputs'] = [hashlib.sha256(v).hexdigest() for v in raw]

    def oracle(pair):
        payloads = [obj(m, h) for m, h in zip(pair, hints)]
        result, triangles = observe(affected, payloads)
        if not defect(pair, result, triangles, signature):
            return False
        reference, _ = observe(fixed, payloads, False)
        return stable(pair, result, reference)

    if not oracle(state):
        raise ValueError('OBJ normalization changed the signature')
    return state, signature, oracle


def verify_measurements(state, raw, report, affected, fixed):
    """Do not present edited native values as checked observations."""
    recorded = report.get('measurements')
    if not isinstance(recorded, dict) or set(recorded) != {'affected', 'control'}:
        raise ValueError('missing final measurements')
    _, hints = read_pair(raw)
    payloads = [obj(m, h) for m, h in zip(state, hints)]
    for label, exe in [('affected', affected), ('control', fixed)]:
        result, _ = observe(exe, payloads, False)
        item = recorded[label]
        if not isinstance(item, dict) or set(item) != set(result):
            raise ValueError('malformed roundtrip record')
        for key in 'abcd':
            fields = item[key]
            measured = result[key]
            if not isinstance(fields, dict) or set(fields) != set(measured):
                raise ValueError('unexpected native fields')
            for field in ('status', 'vertices', 'faces'):
                if type(fields[field]) is not int or fields[field] != measured[field]:
                    raise ValueError('native geometry counts or status changed')
            if type(fields['volume']) is not float or not math.isclose(
                    fields['volume'], measured['volume'], rel_tol=1e-10):
                raise ValueError('native volume changed')
        if type(item['delta']) not in (int, float) or not math.isclose(
                item['delta'], result['delta'], rel_tol=1e-10,
                abs_tol=1e-12 * result['c']['volume']):
            raise ValueError('native volume change mismatch')


def export(state, raw, signature, affected, fixed):
    """A local self-contained native test with the two fixed face witnesses."""
    _, hints = read_pair(raw)
    payloads = [obj(m, h) for m, h in zip(state, hints)]
    result, lines = observe(affected, payloads)
    reference, _ = observe(fixed, payloads, False)
    if not defect(state, result, lines, signature) or not stable(state, result, reference):
        raise ValueError('native export lost its controlled defect')
    cut = result['c']['faces']
    c, d = faces(lines[:cut]), faces(lines[cut:])

    def corners(delta, key):
        face, = [t for t in delta if feature(t) == signature[key]]
        return ', '.join(f'"{x:.9f}"' for point in face for x in point)

    source = f'''// Self-contained OBJ intersection/reload regression. Compile against Manifold.
// Exit 0 for a stable reload, 1 for the same defect, 2 for other behavior.
#include <manifold/manifold.h>
#include <array>
#include <algorithm>
#include <string>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <sstream>

using namespace manifold;

// Use the same nine-decimal bins as the reduction predicate.
using OrientedTriangleKey = std::array<std::string, 9>;
int countFace(const MeshGL64& mesh, const OrientedTriangleKey& face) {{
  int count = 0;
  for (size_t i = 0; i < mesh.triVerts.size(); i += 3) {{
    for (size_t start = 0; start < 3; ++start) {{
      bool match = true;
      for (size_t v = 0; v < 3; ++v) {{
        const auto off = mesh.triVerts[i + (v + start) % 3] * mesh.numProp;
        for (size_t j = 0; j < 3; ++j) {{
          std::ostringstream key;
          key << std::fixed << std::setprecision(9) << mesh.vertProperties[off + j];
          match &= key.str() == face[3*v + j];
        }}
      }}
      if (match) {{ ++count; break; }}
    }}
  }}
  return count;
}}

int main() {{
  std::istringstream left(R"obj({payloads[0].decode('ascii')})obj");
  std::istringstream right(R"obj({payloads[1].decode('ascii')})obj");
  const auto a = Manifold::ReadOBJ(left);
  const auto b = Manifold::ReadOBJ(right);
  if (a.NumTri() != {len(state[0].faces)} || b.NumTri() != {len(state[1].faces)}) return 2;
  if (a.NumVert() != {len(state[0].vertices)} || b.NumVert() != {len(state[1].vertices)} ||
      std::abs(a.Volume() - {volume(state[0])!r}) > 1e-8*a.Volume() ||
      std::abs(b.Volume() - {volume(state[1])!r}) > 1e-8*b.Volume()) return 2;
  const auto c = a ^ b;
  std::stringstream file;
  if (!c.WriteOBJ(file)) return 2;
  const auto d = Manifold::ReadOBJ(file);
  for (const auto* m : {{&a, &b, &c, &d}})
    if (m->Status() != Manifold::Error::NoError || m->IsEmpty() ||
        !std::isfinite(m->Volume()) || m->Volume() <= 0) return 2;
  const double gain = d.Volume() - c.Volume();
  std::cout << std::setprecision(17) << c.Volume() << " -> " << d.Volume() << '\\n';
  if (c.NumTri() != {result['c']['faces']} ||
      std::abs(c.Volume() - {result['c']['volume']!r}) > 1e-8*c.Volume()) return 2;
  if (c.NumTri() == d.NumTri() && std::abs(gain) <= c.Volume()*1e-10) return 0;
  const auto before = c.GetMeshGL64(), after = d.GetMeshGL64();
  const OrientedTriangleKey lost = {{{corners(c-d, 'lost')}}};
  const OrientedTriangleKey added = {{{corners(d-c, 'added')}}};
  constexpr double expected = {signature['gain']!r};
  return d.NumTri() < c.NumTri() && gain > 1e-9*c.Volume() &&
         std::abs(gain - expected) <= 1e-5*std::max(gain, expected) &&
         countFace(before, lost) > countFace(after, lost) &&
         countFace(after, added) > countFace(before, added) ? 1 : 2;
}}
'''
    return source, payloads, dict(affected=result, control=reference)
