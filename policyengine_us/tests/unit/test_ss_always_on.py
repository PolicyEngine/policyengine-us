"""Dating of reforms to the minimum age in the always-on basic amount.

YAML cases can only set a parameter for all years at once, so a change dated
in the middle of a career needs Python. This builds no model.
"""

from types import SimpleNamespace

import numpy as np

from policyengine_us.tools.social_security.always_on import eligibility_years


def _tree(minimum_age):
    return SimpleNamespace(
        gov=SimpleNamespace(
            ssa=SimpleNamespace(
                social_security=SimpleNamespace(minimum_retirement_age=minimum_age)
            )
        )
    )


BIRTH_YEARS = np.array([1954, 1960, 1962, 1963, 1980, 1910])


def test_turning_62_fixes_the_year():
    years = eligibility_years(_tree(lambda instant: 62), BIRTH_YEARS, 2024)
    assert years.tolist() == [2016, 2022, 2024, 2024, 2024, 1983]


def test_a_later_change_leaves_eligible_workers_alone():
    raised = _tree(lambda instant: 65 if instant >= "2024-01-01" else 62)
    assert eligibility_years(raised, BIRTH_YEARS, 2024).tolist()[:2] == [2016, 2022]
    lowered = _tree(lambda instant: 60 if instant >= "2024-01-01" else 62)
    # Born in 1963: 61 in 2024, so newly eligible that year.
    assert eligibility_years(lowered, BIRTH_YEARS, 2025).tolist()[:4] == [
        2016,
        2022,
        2024,
        2024,
    ]
