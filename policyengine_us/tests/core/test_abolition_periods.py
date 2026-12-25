"""LTSS reform detection and CSRA precision probes use Core's source periods."""

import numpy as np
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


def test_exact_period_input_uses_requested_period_switch():
    # Without an exact July input, annual dividend_income uses January's switch.
    # With an exact July input stored on the holder, Core obeys July's switch.
    sim = Simulation(
        reform=MidyearSwitches,
        situation={"people": {"p": {}}},
    )
    holder = sim.get_holder("dividend_income")
    holder._set(period("2026-07"), np.array([100.0], dtype=np.float32))
    assert _is_variable_abolished(sim, "dividend_income", period("2026-07"))
    assert not _is_variable_abolished(sim, "dividend_income", period("2026-06"))


def test_exact_monthly_inputs_obey_requested_month_abolition_in_ltss():
    # Exact July CSRA snapshot on an annual variable abolished in 2026-07
    # returns the abolished default (0 -> 2026 federal floor $32,532).
    csra_sim = Simulation(
        reform=MidyearSwitches,
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_has_community_spouse": {"2026-07": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-07": True
                    },
                }
            },
            "households": {"h": {"members": ["p"], "state_code": {"2026": "AZ"}}},
        },
    )
    snap_var = "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
    snap_h = csra_sim.get_holder(snap_var)
    snap_h._set(period("2026-07"), np.array([100_000.0], dtype=np.float32))
    assert csra_sim.calculate("medicaid_ltss_csra", "2026-07")[0] == pytest.approx(
        32_532.0
    )

    # Exact July AR LTCI input on an annual variable abolished in 2026-07
    # is ignored instead of deducting $1,000.
    ar_sim = Simulation(
        reform=MidyearSwitches,
        situation={
            "people": {
                "p": {"medicaid_ltss_reported_gross_unearned_income": {"2026-07": 3700}}
            },
            "households": {"h": {"members": ["p"], "state_code": {"2026": "AR"}}},
        },
    )
    ltci_h = ar_sim.get_holder("medicaid_ltss_long_term_care_insurance_income")
    ltci_h._set(period("2026-07"), np.array([1_000.0], dtype=np.float32))
    assert ar_sim.calculate("medicaid_ltss_individual_countable_income", "2026-07")[
        0
    ] == pytest.approx(3_700.0)

    # Exact August KY caretaker input on an annual variable abolished in 2026-08
    # obeys August's abolition switch instead of January's.
    ky_sim = Simulation(
        reform=MidyearSwitches,
        situation={
            "people": {
                "parent": {
                    "age": {"2026": 35},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_countable_income": {"2026-08": 1_000},
                },
                "child": {"age": {"2026": 10}},
            },
            "families": {"family": {"members": ["parent", "child"]}},
            "tax_units": {"unit": {"members": ["parent", "child"]}},
            "marital_units": {"unit": {"members": ["parent"]}},
            "households": {
                "home": {"members": ["parent", "child"], "state_code": {"2026": "KY"}}
            },
        },
    )
    cm_h = ky_sim.get_holder("is_child_of_medicaid_caretaker")
    cm_h._set(period("2026-08"), np.array([False, True], dtype=bool))
    assert not bool(
        ky_sim.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-08")[0]
    )
