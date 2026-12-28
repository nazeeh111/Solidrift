// MeshGL64 load regression. Return 0 for correct volume, 1 for drift, 2 for error.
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
  if (solid.Status() != manifold::Manifold::Error::NoError ||
      !std::isfinite(solid.Volume())) return 2;
  std::cout << std::setprecision(17) << solid.Volume() << " expected " << expected << '\n';
  return std::abs(solid.Volume() - expected) <= 4.733333333333334e-10 ? 0 : 1;
}
