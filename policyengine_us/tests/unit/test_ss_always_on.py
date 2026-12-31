"""Dates and whole dollars in the always-on basic amount.

YAML cases can only set a parameter for all years at once, so a change dated
in the middle of a career needs Python. This builds no model.
"""

from types import SimpleNamespace

import numpy as np
import pytest

from policyengine_us.tools.social_security.always_on import (
    eligibility_years,
    whole_dollar_aime,
)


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
    assert years.tolist() == [2016, 2022, 2024, 2024, 2024, 1972]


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


def test_an_entered_year_stands_whatever_the_retirement_age():
    lowered = _tree(lambda instant: 60 if instant >= "2022-01-01" else 62)
    born = np.array([1962, 1962, 1962])
    # 60 in 2022. An entered 2024 stays, and a year still to come counts as 2024.
    entered = np.array([0, 2024, 2030])
    assert eligibility_years(lowered, born, 2024, entered).tolist() == [
        2022,
        2024,
        2024,
    ]


@pytest.mark.parametrize("year, last", [(2024, 2024), (2200, 2200), (2201, 2200)])
def test_the_search_ends_with_the_calculators_last_year(year, last):
    asked = []

    def minimum_age(instant):
        asked.append(int(instant[:4]))
        return 62

    born = np.array([year - 70, last - 62, year - 40])
    years = eligibility_years(_tree(minimum_age), born, year)
    assert years.tolist() == [year - 8, last, year]
    assert max(asked) == last


def test_whole_dollars_stay_and_fractions_are_cut():
    whole = np.arange(0, 14_001, dtype=np.float32)
    low = np.nextafter(whole, np.float32(0))
    assert (whole_dollar_aime(whole) == whole).all()
    assert (whole_dollar_aime(low) == np.maximum(whole - 1, 0)).all()
    assert (whole_dollar_aime(whole + np.float32(0.99)) == whole).all()
    assert whole_dollar_aime([1_449.9976, 1_449.9998, -5]).tolist() == [1_449, 1_449, 0]
