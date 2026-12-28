// Native controls for the independent hull and post-warp regressions.
#include <manifold/manifold.h>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <string>

int main(int argc, char** argv) {
  using namespace manifold;
  size_t n, f;
  if (argc != 2 || !(std::cin >> n >> f) || n < 4 || f < 4 ||
      n > 256 || f > 256) return 2;
  MeshGL64 mesh;
  mesh.numProp = 3;
  mesh.vertProperties.resize(n * 3);
  mesh.triVerts.resize(f * 3);
  for (auto& x : mesh.vertProperties)
    if (!(std::cin >> x) || !std::isfinite(x)) return 2;
  for (auto& i : mesh.triVerts)
    if (!(std::cin >> i) || i >= n) return 2;
  const Manifold source(mesh);
  if (source.Status() != Manifold::Error::NoError || source.IsEmpty()) {
    std::cout << "invalid\n";
    return 0;
  }
  std::cout << std::setprecision(17) << source.Volume() << " " << source.NumTri();
  if (std::string(argv[1]) == "hull") {
    const auto hull = source.Hull();
    std::cout << " " << static_cast<int>(hull.Status()) << " " << hull.NumTri()
              << " " << hull.Volume() << "\n";
  } else if (std::string(argv[1]) == "warp") {
    const auto full = source.CalculateNormals(90).SmoothByNormals();
    const auto warp = full.Warp([](vec3& p) { p.x *= 2; });
    const auto refined = warp.Refine(4);
    if (full.Status() != Manifold::Error::NoError ||
        warp.Status() != Manifold::Error::NoError ||
        refined.Status() != Manifold::Error::NoError) {
      std::cout << " error\n";
      return 0;
    }
    std::cout << " " << full.GetMeshGL64().halfedgeTangent.size()
              << " " << warp.GetMeshGL64().halfedgeTangent.size()
              << " " << warp.Volume() << " " << refined.Volume() << "\n";
  } else {
    return 2;
  }
}
