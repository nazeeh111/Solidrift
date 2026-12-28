// Historical OBJ pipeline. Reads exactly two bounded OBJ payloads from stdin.
// The Python caller checks both operand geometries before issuing this request.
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

int main() {
  Manifold a, b;
  if (!read(a) || !read(b)) return 2;
  const Manifold c = a ^ b;
  std::stringstream obj;
  if (!c.WriteOBJ(obj)) return 3;
  const Manifold d = Manifold::ReadOBJ(obj);
  std::cout << std::setprecision(17);
  for (const auto* m : {static_cast<const Manifold*>(&a),
                        static_cast<const Manifold*>(&b), &c, &d}) describe(*m);
}
