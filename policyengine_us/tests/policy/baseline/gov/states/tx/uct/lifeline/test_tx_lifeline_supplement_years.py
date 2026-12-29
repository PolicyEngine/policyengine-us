"""The Texas Lifeline discount in the years around the model's first year.

The model has the discount's amount from 2014 (16 TAC § 26.412(f)(1)(C)). It
has the income limits of CHIP and other listed programs only from 2015, so it
can't test eligibility in 2014 and gives every Texas home the amount. Before
2014 it has no amount, so the calculation stops instead of returning zero.
"""

import pytest
from policyengine_core.errors import ParameterNotFoundError

from policyengine_us import Simulation


def yearly_supplement(year):
    # One adult in each of three homes: two in Texas, with $50,000 and $10,000
    # of wages, and one in Oklahoma. Nobody enters a benefit.
    people = {
        "tx_above_limit": ("TX", 50_000),
        "tx_below_limit": ("TX", 10_000),
        "ok": ("OK", 10_000),
    }
    return (
        Simulation(
            situation={
                "people": {
                    name: {"age": {year: 35}, "employment_income": {year: wages}}
                    for name, (_, wages) in people.items()
                },
                **{
                    group: {name: {"members": [name]} for name in people}
                    for group in ("tax_units", "spm_units", "families", "marital_units")
                },
                "households": {
                    name: {"members": [name], "state_code": {year: state}}
                    for name, (state, _) in people.items()
                },
            }
        )
        .calculate("tx_lifeline_supplement", year)
        .tolist()
    )


# 12 x $3.50 = $42 a year.
@pytest.mark.parametrize(
    "year, expected",
    [(2014, [42, 42, 0]), (2015, [0, 42, 0]), (2026, [0, 42, 0])],
)
def test_supplement_by_year(year, expected):
    assert yearly_supplement(year) == expected


def test_no_amount_before_2014():
    with pytest.raises(ParameterNotFoundError):
        yearly_supplement(2012)
