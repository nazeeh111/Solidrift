// warp regression. Exit 0 for the control behavior, 1 for the same failure,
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
      -1.0225, 1.2522013521281687e-16, -0.5,
      0.9637549330146786, -0.3069313675636375, 0.49999999999999983,
      -0.005271256952586454, 0.9024886996048814, 0.49999999999999983,
      -0.5499873776559532, -0.7663659987803801, 0.49999999999999983};
  mesh.triVerts = {
      0, 2, 1,
      0, 1, 3,
      0, 3, 2,
      1, 2, 3};
  const Manifold source(mesh);
  const double v = source.Volume();
  if (source.Status() != Manifold::Error::NoError || !std::isfinite(v) ||
      source.NumTri() != 4 || !near(v, 0.3793257528790133)) return 2;
  std::cout << std::setprecision(17);
  const auto full = source.CalculateNormals(90).SmoothByNormals();
  const auto warped = full.Warp([](vec3& p) { p.x *= 2; });
  const auto refined = warped.Refine(4);
  for (const auto* m : {&full, &warped, &refined})
    if (m->Status() != Manifold::Error::NoError ||
        !std::isfinite(m->Volume())) return 2;
  const auto n = full.GetMeshGL64().halfedgeTangent.size();
  const auto after = warped.GetMeshGL64().halfedgeTangent.size();
  if (n == 0 || !near(warped.Volume(), 2*v)) return 2;
  std::cout << n << " -> " << after << " tangents; volumes "
            << warped.Volume() << " -> " << refined.Volume() << '\n';
  if (after == 0 && near(warped.Volume(), refined.Volume())) return 0;
  return n == after && refined.Volume() > 1.001 * warped.Volume() ? 1 : 2;
}
