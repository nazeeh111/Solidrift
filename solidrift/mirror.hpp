// Check the position-normal correspondence through an x reflection.
// Uses the public API of Manifold before and after change 1784.
#include <manifold/manifold.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <map>
#include <set>

struct Observation {
  size_t input = 0, output = 0, conflicts = 0, different = 0;

  bool defect() const { return output > input && conflicts > 0 && different > 0; }
  bool stable() const { return output == input && conflicts == 0 && different == 0; }
};

bool near(double a, double b) {
  return std::abs(a - b) <= 1e-8 * std::max(std::abs(a), std::abs(b));
}

bool reflect(const manifold::Manifold& source, const manifold::MeshGL64& input,
             Observation& obs) {
  using Vec = std::array<float, 3>;
  using manifold::Manifold;
  const auto full = source.CalculateNormals(0, 180);
  const auto mirrored = full.Mirror({1, 0, 0});
  for (const auto* m : {&source, &full, &mirrored}) {
    if (m->Status() != Manifold::Error::NoError || m->IsEmpty() ||
        m->NumTri() != input.triVerts.size() / 3 ||
        !std::isfinite(m->Volume()) || m->Volume() <= 0 ||
        !near(m->Volume(), source.Volume())) return false;
  }
  const auto before = full.GetMeshGL(), after = mirrored.GetMeshGL();
  if (before.numProp != 6 || after.numProp != 6 ||
      before.NumVert() != input.NumVert() || input.numProp < 3) return false;
  std::set<Vec> original;
  for (size_t i = 0; i < input.vertProperties.size(); i += input.numProp) {
    const auto* x = &input.vertProperties[i];
    original.insert({float(x[0]), float(x[1]), float(x[2])});
  }
  auto vector = [](const auto& mesh, size_t i, size_t offset) -> Vec {
    const auto* p = &mesh.vertProperties[i * mesh.numProp + offset];
    return {p[0], p[1], p[2]};
  };
  auto different = [](const Vec& a, const Vec& b) {
    for (int j = 0; j < 3; ++j)
      if (std::abs(a[j]-b[j]) > 1e-5f) return true;
    return false;
  };
  for (const auto* data : {&before, &after})
    for (float x : data->vertProperties)
      if (!std::isfinite(x)) return false;
  std::map<Vec, Vec> expected, seen;
  for (size_t i = 0; i < before.NumVert(); ++i) {
    Vec p = vector(before, i, 0), n = vector(before, i, 3);
    if (!original.erase(p)) return false;
    p[0] = -p[0];
    n[0] = -n[0];
    expected.emplace(p, n);
  }
  if (!original.empty()) return false;
  std::set<Vec> conflict;
  for (size_t i = 0; i < after.NumVert(); ++i) {
    Vec p = vector(after, i, 0), n = vector(after, i, 3);
    auto found = expected.find(p);
    if (found == expected.end()) return false;
    if (different(found->second, n)) ++obs.different;
    auto [first, unique] = seen.emplace(p, n);
    if (!unique && different(first->second, n)) conflict.insert(p);
  }
  obs.input = before.NumVert();
  obs.output = after.NumVert();
  obs.conflicts = conflict.size();
  return seen.size() == expected.size();
}
