import numpy as np

from policyengine_us.tools.general import meets_limit_with_share


def test_infinite_individual_limit_keeps_children_in_the_division():
    with np.errstate(invalid="raise"):
        actual = meets_limit_with_share(
            own=np.array([0, 1_983.90, 1_966.67]),
            excess=100,
            divisor=3,
            limit=np.inf,
        )
    np.testing.assert_array_equal(actual, [True, True, True])


def test_exact_share_comparison_with_mixed_limits():
    with np.errstate(invalid="raise"):
        actual = meets_limit_with_share(
            own=np.array([1_899.99, 1_966.67, 1_966.67, 0, 0]),
            excess=np.array([100.01, 100, 100, 0, 0]),
            divisor=np.array([1, 3, 3, 1, 1]),
            limit=np.array([2_000, 2_000, np.inf, -np.inf, np.nan]),
        )
    np.testing.assert_array_equal(actual, [True, False, True, False, False])
