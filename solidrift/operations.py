"""Differential checks shared by the benchmark and the production reducer."""
import math
from pathlib import Path
import subprocess

from .defects import volume


def measure(binary, operation, mesh):
    lines = [f'{len(mesh.vertices)} {len(mesh.faces)}']
    lines.extend(' '.join(map(str, row)) for row in mesh.vertices + mesh.faces)
    raw = subprocess.run([str(Path(binary).resolve()), operation.split('-')[0]], text=True,
                         input='\n'.join(lines) + '\n', capture_output=True,
                         check=True, timeout=10).stdout.split()
    if 'invalid' in raw or 'error' in raw:
        return None
    if len(raw) != (6 if operation in ('warp', 'mirror') else 5):
        raise ValueError('unexpected operation response')
    return list(map(float, raw))


def retained(operation, mesh, observation):
    if observation is None or not all(map(math.isfinite, observation)):
        return False
    v, n, *details = observation
    if n != len(mesh.faces) or not math.isclose(v, volume(mesh), rel_tol=1e-8):
        return False
    if operation == 'mirror':
        before, after, conflicts, wrong = details
        return (before == len(mesh.vertices) and after > before and
                0 < conflicts <= min(before, after-before) and conflicts <= wrong <= after)
    if operation.startswith('hull'):
        status, count, result = details
        wrong = result < 0 if operation == 'hull' else 0 < result < .5 * v
        return status == 0 and count > 0 and wrong
    original, stale, stretched, refined = details
    return (original == stale > 0 and math.isclose(stretched, 2*v, rel_tol=1e-8)
            and refined > 1.001 * stretched)


def healthy(op, mesh, obs):
    if not obs or not all(map(math.isfinite, obs)):
        return False
    v, n, *details = obs
    if not math.isclose(v, volume(mesh), rel_tol=1e-8) or n != len(mesh.faces):
        return False
    if op == 'mirror':
        before, after, conflicts, wrong = details
        return before == after == len(mesh.vertices) and conflicts == wrong == 0
    if op.startswith('hull'):
        status, count, result = details
        return status == 0 and count > 0 and result >= .99999999 * v
    original, stale, stretched, refined = details
    return (original > 0 and stale == 0 and math.isclose(stretched, 2*v, rel_tol=1e-8)
            and math.isclose(refined, stretched, rel_tol=1e-8))


def prepare(mesh, operation, affected, control):
    if not mesh.valid():
        raise ValueError('invalid operation input')
    if operation not in ('warp', 'hull', 'mirror'):
        raise ValueError('unknown operation')
    observed = measure(affected, operation, mesh)
    if operation == 'hull' and observed and observed[-1] > 0:
        operation = 'hull-deficit'
    if not retained(operation, mesh, observed):
        raise ValueError('input does not exhibit the requested failure')

    def oracle(state):
        candidate, = state
        return (retained(operation, candidate, measure(affected, operation, candidate))
                and healthy(operation, candidate, measure(control, operation, candidate)))

    if not healthy(operation, mesh, measure(control, operation, mesh)):
        raise ValueError('control build does not establish the expected contrast')
    return (mesh,), {'family': 'native-operation-v1', 'operation': operation}, oracle, None


def cpp(mesh, signature):
    """The native result distinguishes the target behavior from unrelated errors."""
    def rows(items):
        return ',\n      '.join(', '.join(map(str, row)) for row in items)

    op = signature['operation']
    if op == 'mirror':
        prelude = Path(__file__).with_name('mirror.hpp').read_text(encoding='utf-8')
        return prelude + f'''
// Exit 1 for conflicting reflected normals, 0 for a correct reflection, 2 otherwise.
int main() {{
  manifold::MeshGL64 mesh;
  mesh.numProp = 3;
  mesh.vertProperties = {{
      {rows(mesh.vertices)}}};
  mesh.triVerts = {{
      {rows(mesh.faces)}}};
  const manifold::Manifold source(mesh);
  Observation result;
  if (!reflect(source, mesh, result) || !near(source.Volume(), {volume(mesh)!r})) return 2;
  std::cout << result.input << " -> " << result.output << " vertices, "
            << result.conflicts << " conflicting positions" << std::endl;
  return result.stable() ? 0 : result.defect() ? 1 : 2;
}}
'''
    if op == 'warp':
        check = """  const auto full = source.CalculateNormals(90).SmoothByNormals();
  const auto warped = full.Warp([](vec3& p) { p.x *= 2; });
  const auto refined = warped.Refine(4);
  for (const auto* m : {&full, &warped, &refined})
    if (m->Status() != Manifold::Error::NoError ||
        !std::isfinite(m->Volume())) return 2;
  const auto n = full.GetMeshGL64().halfedgeTangent.size();
  const auto after = warped.GetMeshGL64().halfedgeTangent.size();
  if (n == 0 || !near(warped.Volume(), 2*v)) return 2;
  std::cout << n << " -> " << after << " tangents; volumes "
            << warped.Volume() << " -> " << refined.Volume() << '\\n';
  if (after == 0 && near(warped.Volume(), refined.Volume())) return 0;
  return n == after && refined.Volume() > 1.001 * warped.Volume() ? 1 : 2;"""
    elif op in ('hull', 'hull-deficit'):
        condition = 'h < 0' if op == 'hull' else 'h > 0 && h < .5 * v'
        check = f"""  const auto hull = source.Hull();
  const double h = hull.Volume();
  if (hull.Status() != Manifold::Error::NoError || hull.IsEmpty() ||
      !std::isfinite(h)) return 2;
  std::cout << "source volume " << v << " hull volume " << h << '\\n';
  if (h >= .99999999 * v) return 0;
  return {condition} ? 1 : 2;"""
    else:
        raise ValueError('unknown operation')
    return f"""// {op} regression. Exit 0 for the control behavior, 1 for the same failure,
// 2 for an unexpected result. Requires a Manifold build with this API.
#include <manifold/manifold.h>
#include <algorithm>
#include <cmath>
#include <iomanip>
#include <iostream>

bool near(double a, double b) {{
  return std::abs(a-b) <= 1e-8 * std::max(std::abs(a), std::abs(b));
}}

int main() {{
  using namespace manifold;
  MeshGL64 mesh;
  mesh.numProp = 3;
  mesh.vertProperties = {{
      {rows(mesh.vertices)}}};
  mesh.triVerts = {{
      {rows(mesh.faces)}}};
  const Manifold source(mesh);
  const double v = source.Volume();
  if (source.Status() != Manifold::Error::NoError || !std::isfinite(v) ||
      source.NumTri() != {len(mesh.faces)} || !near(v, {volume(mesh)!r})) return 2;
  std::cout << std::setprecision(17);
{check}
}}
"""
