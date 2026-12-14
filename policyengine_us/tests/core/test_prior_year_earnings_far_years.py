"""Prior-year earnings far past their input.

``employment_income_last_year`` reads itself a year earlier from 2024 on and
uprates by the SOI wage series, so a 2024 input of $50,000 should give
$50,000 times S(Y - 1) / S(2023) for any later year Y. Core stops a variable
that nests itself more than ``max_spiral_loops`` times (ten by default) and
uses its default value. So a cold request more than ten years past the nearest
input or stored year used to give zero. The formula now lets its own chain
reach 2023.
"""

import pytest

from policyengine_us import Simulation

WAGES = 50_000
NAME = "employment_income_last_year"


def _simulation(wages_by_year):
    members = ["adult"]
    return Simulation(
        situation={
            "people": {"adult": {"age": {"2024": 35}, NAME: wages_by_year}},
            "families": {"family": {"members": members}},
            "marital_units": {"marital_unit": {"members": members}},
            "tax_units": {"tax_unit": {"members": members}},
            "spm_units": {"spm_unit": {"members": members}},
            "households": {"household": {"members": members}},
        }
    )


def _uprated(sim, amount, input_year, year):
    wage_series = (
        sim.tax_benefit_system.parameters.calibration.gov.irs.soi.employment_income
    )
    return (
        amount
        * wage_series(f"{year - 1}-01-01")
        / wage_series(f"{input_year - 1}-01-01")
    )


def _calls(nodes):
    return sum((node.name == NAME) + _calls(node.children) for node in nodes)


@pytest.mark.parametrize("year", [2030, 2034, 2035, 2045, 2054])
def test_cold_request_keeps_uprated_prior_year_earnings(year):
    sim = _simulation({"2024": WAGES})
    actual = sim.calculate(NAME, year)[0]
    assert actual == pytest.approx(_uprated(sim, WAGES, 2024, year), rel=1e-4)


def test_cold_request_matches_requests_in_order():
    cold = _simulation({"2024": WAGES}).calculate(NAME, 2045)[0]
    in_order = _simulation({"2024": WAGES})
    for year in range(2024, 2046):
        warm = in_order.calculate(NAME, year)[0]
    assert cold == pytest.approx(warm, rel=1e-6)


def test_cold_monthly_request():
    # A monthly request adds one more calculation of the variable.
    sim = _simulation({"2024": WAGES})
    actual = sim.calculate(NAME, "2045-06")[0]
    assert actual == pytest.approx(_uprated(sim, WAGES, 2024, 2045) / 12, rel=1e-4)


def test_later_input_leaves_earlier_years_uncalculated():
    # A 2030 input ends the chain for 2040, so 2028 stays uncalculated and
    # reads a 2024 input supplied afterwards.
    sim = _simulation({"2030": 80_000})
    later = sim.calculate(NAME, 2040)[0]
    assert later == pytest.approx(_uprated(sim, 80_000, 2030, 2040), rel=1e-4)
    sim.set_input(NAME, 2024, [WAGES])
    earlier = sim.calculate(NAME, 2028)[0]
    assert earlier == pytest.approx(_uprated(sim, WAGES, 2024, 2028), rel=1e-4)


def test_cold_request_without_a_wage_cache():
    sim = _simulation({"2024": WAGES})
    system = sim.tax_benefit_system
    blacklist = system.cache_blacklist
    system.cache_blacklist = [NAME]
    try:
        sim.trace = True
        sim.opt_out_cache = True
        actual = sim.calculate(NAME, 2035)[0]
    finally:
        system.cache_blacklist = blacklist
    assert actual == pytest.approx(_uprated(sim, WAGES, 2024, 2035), rel=1e-4)
    # One calculation per year from 2035 back to 2023.
    assert _calls(sim.tracer.trees) <= 2035 - 2023 + 1


def test_limit_is_restored():
    sim = _simulation({"2024": WAGES})
    limit = sim.max_spiral_loops
    sim.calculate(NAME, 2045)
    assert sim.max_spiral_loops == limit
