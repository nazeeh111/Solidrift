// Regression for the 22- or 32-face intersection from Manifold #1744.
// Invoke with A.obj and B.obj from rebuild.py. Only depends on Manifold.
// Exit 0 for stable volume, 1 for the recorded gain, 2 for another outcome.
#include <manifold/manifold.h>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>

int main(int argc, char** argv) {
  using manifold::Manifold;
  if (argc != 3) return 2;
  std::ifstream left(argv[1]), right(argv[2]);
  if (!left || !right) return 2;
  const auto a = Manifold::ReadOBJ(left);
  const auto b = Manifold::ReadOBJ(right);
  const bool small = a.NumTri() == 8 && b.NumTri() == 14;
  if (!small && !(a.NumTri() == 14 && b.NumTri() == 18)) return 2;
  const auto c = a ^ b;
  std::stringstream file;
  if (!c.WriteOBJ(file)) return 2;
  const auto d = Manifold::ReadOBJ(file);
  for (const auto* m : {&a, &b, &c, &d})
    if (m->Status() != Manifold::Error::NoError || m->IsEmpty() ||
        !std::isfinite(m->Volume()) || m->Volume() <= 0) return 2;
  const double gain = d.Volume() - c.Volume();
  std::cout << std::setprecision(17) << c.Volume() << " -> " << d.Volume()
            << " gain " << gain << '\n';
  const double expected = small ? 0.004559697480076795 : 0.006143325021482649;
  if (c.NumTri() != (small ? 24 : 38) || std::abs(c.Volume() - expected) > 1e-8*expected)
    return 2;
  if (std::abs(gain) <= c.Volume() * 1e-10 && d.NumTri() == c.NumTri()) return 0;
  return d.NumTri() == (small ? 22 : 36) && std::abs(gain - 0.000555293115040538) <= 5.55293115040538e-9 ? 1 : 2;
}
