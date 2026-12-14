"""LTSS reform detection and CSRA precision probes use Core's source periods."""

import pytest
from policyengine_core.periods import period
from policyengine_us import Simulation
from policyengine_us.tests.core.abolition_periods import MidyearSwitches
from policyengine_us.tools.ltss_mn_inputs import _is_reformed_in_tbs, _is_var_reformed
from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_csra import (
    _is_variable_abolished,
)


@pytest.fixture(scope="module")
def simulation():
    return Simulation(reform=MidyearSwitches, situation={"people": {"p": {}}})


@pytest.mark.parametrize("check", [_is_reformed_in_tbs, _is_var_reformed])
def test_annual_input_routing(simulation, check):
    system = simulation.tax_benefit_system
    name = "medicaid_ltss_gross_earned_income"
    # January is off, but the other eleven payments still use the baseline.
    assert check(system, name, period("2026-01"))
    assert not check(system, name, period("2026"))
    assert not check(system, "dividend_income", period("2026-07"))


def test_csra_components(simulation):
    # A monthly CSRA calculation can include an annual component.
    assert not _is_variable_abolished(simulation, "dividend_income", period("2026-07"))
    assert not _is_variable_abolished(
        simulation, "medicaid_ltss_gross_earned_income", period("2026")
    )


def test_csra_stock_uses_december(simulation):
    # The monthly stock is active in January, then off in December.
    assert _is_variable_abolished(simulation, "strike_benefits", period("2026"))
