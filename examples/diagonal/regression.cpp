// MeshGL64 load regression. Exit 0 for stable volume, 1 for this defect, 2 otherwise.
// Targets the API with an explicit mesh.tolerance field.
#include <manifold/manifold.h>
#include <cmath>
#include <iomanip>
#include <iostream>

int main() {
  manifold::MeshGL64 mesh;
  mesh.numProp = 3;
  mesh.tolerance = 0.01;
  mesh.vertProperties = {
      0.0, 0.0, 0.0,
      0.47, 0.0025, -0.004,
      1.0, 0.0, 0.0,
      0.52, -0.71, 0.0,
      0.46, -0.3, 1.2};
  mesh.triVerts = {
      0, 1, 2,
      0, 2, 3,
      0, 4, 1,
      4, 2, 1,
      2, 4, 3,
      4, 0, 3};
  const manifold::Manifold solid(mesh);
  const double expected = 0.14229999999999998;
  if (solid.Status() != manifold::Manifold::Error::NoError || solid.IsEmpty() ||
      !std::isfinite(solid.Volume())) return 2;
  std::cout << std::setprecision(17) << solid.Volume() << " expected " << expected << '\n';
  constexpr double target = 0.00047333333333333336;
  const double difference = solid.Volume() - expected;
  if (std::abs(difference) <= std::abs(target)*1e-6) return 0;
  if (std::abs(difference-target) > std::abs(target)*1e-6) return 2;
  const auto output = solid.GetMeshGL64();
  auto contains = [&](size_t i, size_t j, size_t k) {
    for (size_t f = 0; f < output.triVerts.size(); f += 3) {
      int matches = 0;
      for (size_t src : {i, j, k}) {
        for (size_t v = 0; v < 3; ++v) {
          const auto off = output.numProp*output.triVerts[f+v];
          bool same = true;
          for (int t = 0; t < 3; ++t)
            same &= mesh.vertProperties[src*3+t] == output.vertProperties[off+t];
          if (same) { ++matches; break; }
        }
      }
      if (matches == 3) return true;
    }
    return false;
  };
  return !contains(0,2,1) && !contains(0,2,3) &&
          contains(1,3,0) && contains(1,3,2) ? 1 : 2;
}
