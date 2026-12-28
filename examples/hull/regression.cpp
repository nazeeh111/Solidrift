// hull regression. Exit 0 for the control behavior, 1 for the same failure,
// 2 for an unexpected result. Requires a Manifold build with this API.
#include <manifold/manifold.h>
#include <algorithm>
#include <cmath>
#include <iomanip>
#include <iostream>

bool near(double a, double b) {
  return std::abs(a-b) <= 1e-8 * std::max(std::abs(a), std::abs(b));
}

int main() {
  using namespace manifold;
  MeshGL64 mesh;
  mesh.numProp = 3;
  mesh.vertProperties = {
      1.0492565696389333, -0.13589544155956143, 0.0,
      -0.9449684021531267, 0.24895295547580917, 7.071067811865475e-09,
      -0.568403694738018, -0.7127556889824134, -7.071067811865475e-09,
      -0.1938027978725182, 0.8491055369286913, -7.071067811865475e-09,
      -0.028715751923977514, -0.8646555050131536, 7.071067811865475e-09};
  mesh.triVerts = {
      0, 3, 1,
      0, 1, 4,
      0, 2, 3,
      0, 4, 2,
      1, 3, 2,
      1, 2, 4};
  const Manifold source(mesh);
  const double v = source.Volume();
  if (source.Status() != Manifold::Error::NoError || !std::isfinite(v) ||
      source.NumTri() != 6 || !near(v, 1.1511100910818772e-08)) return 2;
  std::cout << std::setprecision(17);
  const auto hull = source.Hull();
  const double h = hull.Volume();
  if (hull.Status() != Manifold::Error::NoError || hull.IsEmpty() ||
      !std::isfinite(h)) return 2;
  std::cout << "source volume " << v << " hull volume " << h << '\n';
  if (h >= .99999999 * v) return 0;
  return h < 0 ? 1 : 2;
}
