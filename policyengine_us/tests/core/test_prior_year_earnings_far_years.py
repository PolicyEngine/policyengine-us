"""Prior-year earnings far past their input.

``employment_income_last_year`` reads itself a year earlier from 2024 on and
uprates by the SOI wage series, so a 2024 input of $50,000 should give
$50,000 times S(Y - 1) / S(2023) for any later year Y. A cold request (no
earlier year computed) nests one call per year back to the input. Core stops
a variable that nests itself more than ``max_spiral_loops`` times and returns
its default, so with Core's default of ten a cold request for 2035 or later
returned zero.
"""

import pytest

from policyengine_us import Simulation

INPUT_YEAR = 2024
WAGES = 50_000


def _simulation():
    members = ["adult"]
    return Simulation(
        situation={
            "people": {
                "adult": {
                    "age": {str(INPUT_YEAR): 35},
                    "employment_income": {str(INPUT_YEAR): WAGES},
                    "employment_income_last_year": {str(INPUT_YEAR): WAGES},
                }
            },
            "families": {"family": {"members": members}},
            "marital_units": {"marital_unit": {"members": members}},
            "tax_units": {"tax_unit": {"members": members}},
            "spm_units": {"spm_unit": {"members": members}},
            "households": {"household": {"members": members}},
        }
    )


@pytest.mark.parametrize("year", [2030, 2034, 2035, 2040, 2044])
def test_cold_request_keeps_uprated_prior_year_earnings(year):
    sim = _simulation()
    wage_series = (
        sim.tax_benefit_system.parameters.calibration.gov.irs.soi.employment_income
    )
    expected = WAGES * wage_series(f"{year - 1}-01-01") / wage_series("2023-01-01")
    actual = sim.calculate("employment_income_last_year", year)[0]
    assert actual == pytest.approx(expected, rel=1e-4)


def test_branches_keep_the_raised_limit():
    sim = _simulation()
    assert sim.max_spiral_loops >= 20
    assert sim.get_branch("prior_year").max_spiral_loops == sim.max_spiral_loops
