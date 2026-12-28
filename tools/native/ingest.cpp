// One text request per process. Use the same ABI flags as the linked library.
#include <manifold/manifold.h>
#include <cmath>
#include <iomanip>
#include <iostream>

int main() {
  using namespace manifold;
  MeshGL64 mesh;
  size_t n, f;
  if (!(std::cin >> n >> f >> mesh.tolerance) || n < 4 || n > 256 ||
      f < 4 || f > 256 || !std::isfinite(mesh.tolerance) || mesh.tolerance < 0)
    return 2;
  mesh.numProp = 3;
  mesh.vertProperties.resize(3 * n);
  mesh.triVerts.resize(3 * f);
  for (auto& x : mesh.vertProperties)
    if (!(std::cin >> x) || !std::isfinite(x)) return 2;
  for (auto& i : mesh.triVerts)
    if (!(std::cin >> i) || i >= n) return 2;

  const Manifold solid(mesh);
  if (solid.Status() != Manifold::Error::NoError) {
    std::cout << "error " << static_cast<int>(solid.Status()) << "\n";
    return 0;
  }
  const auto out = solid.GetMeshGL64();
  std::cout << std::setprecision(17) << solid.Volume() << ' '
            << out.vertProperties.size() / out.numProp << ' '
            << out.triVerts.size() / 3 << '\n';
  for (size_t i = 0; i < out.vertProperties.size(); i += out.numProp)
    std::cout << out.vertProperties[i] << ' ' << out.vertProperties[i + 1]
              << ' ' << out.vertProperties[i + 2] << '\n';
  for (auto i : out.triVerts) std::cout << i << ' ';
  std::cout << '\n';
}
