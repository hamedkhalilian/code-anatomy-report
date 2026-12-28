"""Expected values are computed here with exact fractions, not copied from the output."""
import sys
from fractions import Fraction as F
import loans_L3_bricks as K
near = lambda a, b: abs(a - float(b)) <= 1e-9 * max(1, abs(float(b)))
a = F(100000) * F(4, 100) / (1 - 1 / F(104, 100) ** 10)
pv = sum(a / F(103, 100) ** t for t in range(1, 11))
pvb = sum(F(10000) / F(103, 100) ** t for t in range(1, 6))   # loan B, the next one added to the total
tests = {'K1': K.is_zero(0.0) and not K.is_zero(0.06), 'K2': near(K.equal_parts(50000.0, 5), 10000), 'K3': near(K.annuity(100000.0, 0.04, 10), a),
         'K4': all(near(K.discounted(float(a), 0.03, t), a / F(103, 100) ** t) for t in range(1, 11)), 'K5': near(K.net(float(pv), 0.01), pv * F(99, 100)),
         'K6': near(K.add(K.net(float(pv), 0.01), K.net(float(pvb), 0.01)), (pv + pvb) * F(99, 100))}
print(', '.join(f'{k} ' + ('pass' if v else 'FAIL') for k, v in tests.items()) + '.')
sys.exit(not all(tests.values()))
