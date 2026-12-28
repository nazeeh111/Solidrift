// Native observation and original primitive export for Manifold 1781.
#include "../../solidrift/mirror.hpp"
#include <string>

using manifold::Manifold;

Manifold primitive(const std::string& name) {
  if (name == "sphere32") return Manifold::Sphere(1, 32);
  if (name == "sphere12") return Manifold::Sphere(1, 12);
  if (name == "stretched16") return Manifold::Sphere(1, 16).Scale({2, 1, .5});
  if (name == "cylinder7") return Manifold::Cylinder(2, 1, 1, 7);
  if (name == "cylinder17") return Manifold::Cylinder(2, 1, 1, 17);
  if (name == "cone23") return Manifold::Cylinder(1, 1, 0, 23);
  if (name == "cube") return Manifold::Cube();
  return Manifold();
}

int observe(const Manifold& shape, const manifold::MeshGL64& input) {
  Observation o;
  if (!reflect(shape, input, o)) {
    std::cout << "invalid\n";
    return 0;
  }
  std::cout << shape.Volume() << " " << shape.NumTri() << " " << o.input << " "
            << o.output << " " << o.conflicts << " " << o.different << "\n";
  return 0;
}

int main(int argc, char** argv) {
  std::cout << std::setprecision(17);
  if (argc == 3 && std::string(argv[1]) == "--primitive") {
    auto shape = primitive(argv[2]);
    if (shape.IsEmpty() || shape.Status() != Manifold::Error::NoError) return 2;
    const auto input = shape.GetMeshGL64();
    for (size_t i = 0; i < input.vertProperties.size(); i += input.numProp) {
      const auto* p = &input.vertProperties[i];
      std::cout << "v " << p[0] << " " << p[1] << " " << p[2] << "\n";
    }
    for (size_t i = 0; i < input.triVerts.size(); i += 3) {
      const auto* f = &input.triVerts[i];
      std::cout << "f " << f[0]+1 << " " << f[1]+1 << " " << f[2]+1 << "\n";
    }
    return 0;
  }
  if (argc != 2) return 2;
  if (std::string(argv[1]) == "--original") {
    const auto sphere = Manifold::Sphere(1.0, 32);
    return observe(sphere, sphere.GetMeshGL64());
  }
  size_t n, f;
  if (std::string(argv[1]) != "mirror" || !(std::cin >> n >> f) ||
      n < 4 || f < 4 || n > 258 || f > 512) return 2;
  manifold::MeshGL64 input;
  input.numProp = 3;
  input.vertProperties.resize(3*n);
  input.triVerts.resize(3*f);
  for (auto& x : input.vertProperties)
    if (!(std::cin >> x) || !std::isfinite(x)) return 2;
  for (auto& i : input.triVerts)
    if (!(std::cin >> i) || i >= n) return 2;
  return observe(Manifold(input), input);
}
