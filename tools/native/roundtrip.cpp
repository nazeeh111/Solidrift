// Read two length-prefixed OBJ operands. Native surfaces on stdout are consumed
// by the local oracle. They are never published by the original-issue job.
#include <manifold/manifold.h>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>

using manifold::Manifold;

bool read(Manifold& solid) {
  size_t count;
  if (!(std::cin >> count) || count == 0 || count > 1048576 ||
      std::cin.get() != '\n') return false;
  std::string text(count, '\0');
  if (!std::cin.read(text.data(), count)) return false;
  std::istringstream file(text);
  solid = Manifold::ReadOBJ(file);
  return true;
}

void describe(const Manifold& m) {
  std::cout << static_cast<int>(m.Status()) << " " << m.NumVert() << " "
            << m.NumTri() << " " << m.Volume() << "\n";
}

void boundary(const Manifold& m) {
  const auto mesh = m.GetMeshGL64();
  for (size_t f = 0; f < mesh.triVerts.size(); f += 3) {
    for (size_t c = 0; c < 3; ++c) {
      const auto i = mesh.triVerts[f + c] * mesh.numProp;
      for (size_t j = 0; j < 3; ++j) std::cout << mesh.vertProperties[i + j] << " ";
    }
    std::cout << "\n";
  }
}

int main(int argc, char** argv) {
  Manifold a, b;
  if (!read(a) || !read(b)) return 2;
  if (a.Status() != Manifold::Error::NoError ||
      b.Status() != Manifold::Error::NoError || a.IsEmpty() || b.IsEmpty()) {
    describe(a);
    describe(b);
    std::cout << "1 0 0 0\n1 0 0 0\n";
    return 0;
  }
  const Manifold c = a ^ b;
  std::stringstream obj;
  if (!c.WriteOBJ(obj)) return 3;
  const Manifold d = Manifold::ReadOBJ(obj);
  std::cout << std::setprecision(17);
  describe(a);
  describe(b);
  describe(c);
  describe(d);
  if (argc == 2 && std::string(argv[1]) == "--boundary") {
    boundary(c);
    boundary(d);
  }
}
