// CLI adapter for meshoptimizer's unmodified index-only simplifier.
// Input coordinates are cast for cost computation only. The caller uses the
// returned indices against the original binary64 coordinates for both oracles.
#include <meshoptimizer.h>

#include <cmath>
#include <iostream>
#include <limits>
#include <vector>

int main() {
  size_t nv, nf, target;
  if (!(std::cin >> nv >> nf >> target) || nv < 4 || nv > 258 || nf < 4 ||
      nf > 512 || target < 4 || target >= nf) return 2;
  std::vector<float> vertices(3 * nv);
  std::vector<unsigned int> indices(3 * nf), reduced(3 * nf);
  for (float& x : vertices)
    if (!(std::cin >> x) || !std::isfinite(x)) return 2;
  for (auto& i : indices)
    if (!(std::cin >> i) || i >= nv) return 2;
  const size_t count = meshopt_simplify(
      reduced.data(), indices.data(), indices.size(), vertices.data(), nv,
      3 * sizeof(float), 3 * target, std::numeric_limits<float>::max());
  if (count % 3 != 0 || count > indices.size()) return 3;
  for (size_t i = 0; i < count; ++i) std::cout << reduced[i] << ' ';
  std::cout << '\n';
}
