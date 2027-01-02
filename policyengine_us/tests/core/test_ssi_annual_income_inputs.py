"""SSI monthly budgets must preserve existing annual input overrides.

Policy examples and monthly allocation caps are covered in YAML. These tests
exercise Core's period conversion, supplied-input detection and branch caches,
which require the Python API. Small Core systems reuse production variable
classes and either share read-only country parameters or supply only
abolition flags. They never construct or copy another country model.
This belongs to Rest/core.
"""

import numpy as np
import pytest
from policyengine_core.parameters import ParameterNode
from policyengine_core.periods import period as make_period
from policyengine_core.simulations import Simulation
from policyengine_core.taxbenefitsystems import TaxBenefitSystem

from policyengine_us.entities import Household, MaritalUnit, Person, TaxUnit
from policyengine_us.system import system as country_system
from policyengine_us.tools.period_branch import get_override_branch
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._ssi_annual_spousal_deeming import (
    ssi_budget_spousal_deeming_applies,
)

YEAR = 2026
MONTH = "2026-01"
ANNUAL_CURRENCY_VARIABLES = (
    "ssi_countable_income",
    "ssi_unearned_income_deemed_from_ineligible_parent",
    "ssi_earned_income_deemed_from_ineligible_spouse",
    "ssi_unearned_income_deemed_from_ineligible_spouse",
    "ssi_income_deemed_from_ineligible_spouse",
    "ssi_ineligible_child_allocation",
    "ssi_in_kind_support_and_maintenance",
    "ssi_pmv_amount",
    "medicaid_optional_senior_or_disabled_countable_income",
    "medicaid_optional_senior_or_disabled_unearned_income_deemed_from_ineligible_parent",
    "medicaid_optional_senior_or_disabled_income_deemed_from_ineligible_spouse",
)

ANNUAL_INPUT_VARIABLES = (*ANNUAL_CURRENCY_VARIABLES, "is_ssi_spousal_deeming_applies")


def make_small_system(parameters):
    result = TaxBenefitSystem(entities=[Person, MaritalUnit, TaxUnit, Household])
    names = (
        "parent_1_id",
        "parent_2_id",
        "co_resident_parent_1_index",
        "co_resident_parent_2_index",
        "ssi_co_resident_spouse_index",
        "marital_unit_lived_apart",
        "is_homeless",
        "age",
        "is_full_time_student",
        "is_full_time_college_student",
        "is_in_k12_school",
        "is_in_secondary_school",
        "is_ssi_eligible",
        "person_id",
        "is_tax_unit_head_or_spouse",
        "is_tax_unit_dependent",
        "tax_unit_married",
        "is_ssi_eligible_individual",
        "is_ssi_ineligible_spouse",
        "receives_veterans_pension",
        "veterans_benefits",
        "ssi_receives_public_income_maintenance",
        "ssi_earned_income",
        "ssi_earned_income_after_spousal_loss",
        "ssi_unearned_income",
        "ssi_student_earned_income",
        "ssi_ineligible_spouse_student_earned_income",
        "child_support_expense",
        "alimony_expense",
        "ssi_spousal_deeming_child_allocations",
        "pa_ssp_personal_care_separation",
        "ssi_public_institution_exclusion_applies",
        "ssi_household_separation_applies",
        *ANNUAL_INPUT_VARIABLES,
        *(f"{name}_monthly" for name in ANNUAL_INPUT_VARIABLES),
    )
    result.add_variables(*(type(country_system.variables[name]) for name in names))
    result.parameters = parameters
    # No state here, so nobody is in Pennsylvania's personal care.
    result.neutralize_variable("pa_ssp_personal_care_separation")
    # The bar's inputs are not here either, and nobody is in an institution.
    result.neutralize_variable("ssi_public_institution_exclusion_applies")
    return result


@pytest.fixture(scope="module")
def small_system():
    return make_small_system(country_system.parameters)


@pytest.mark.parametrize("input_period", [YEAR, MONTH])
@pytest.mark.parametrize("name", ANNUAL_INPUT_VARIABLES)
def test_annual_input_overrides_reach_monthly_budgets(small_system, name, input_period):
    amount = 1_200 if name in ANNUAL_CURRENCY_VARIABLES else True
    monthly = 100 if name in ANNUAL_CURRENCY_VARIABLES else True
    changed = 2_400 if name in ANNUAL_CURRENCY_VARIABLES else False
    changed_monthly = 200 if name in ANNUAL_CURRENCY_VARIABLES else False
    simulation = Simulation(
        tax_benefit_system=small_system,
        situation={
            "people": {
                "claimant": {
                    name: {input_period: amount},
                    # Supplied inputs bypass the formula's eligibility gate.
                    "is_ssi_eligible_individual": {YEAR: False},
                }
            },
            "marital_units": {"unit": {"members": ["claimant"]}},
        },
    )
    assert small_system.variables[name].definition_period == "year"
    np.testing.assert_array_equal(simulation.calculate(name, YEAR), [amount])
    np.testing.assert_array_equal(simulation.calculate(name, MONTH), [monthly])
    np.testing.assert_array_equal(
        simulation.calculate(f"{name}_monthly", MONTH), [monthly]
    )

    branch = get_override_branch(
        simulation, "annual_override", YEAR, {name: np.array([changed])}
    )
    np.testing.assert_array_equal(
        branch.calculate(f"{name}_monthly", MONTH), [changed_monthly]
    )
    np.testing.assert_array_equal(
        simulation.calculate(f"{name}_monthly", MONTH), [monthly]
    )


def spouse_income_simulation(system, allocations):
    return Simulation(
        tax_benefit_system=system,
        situation={
            "people": {
                "claimant": {
                    "person_id": {YEAR: 1},
                    "is_tax_unit_head_or_spouse": {YEAR: True},
                    "is_tax_unit_dependent": {YEAR: False},
                    "is_ssi_ineligible_spouse": {YEAR: False},
                    "ssi_earned_income": {YEAR: 0},
                    "ssi_unearned_income": {YEAR: 0},
                    "ssi_spousal_deeming_child_allocations": allocations,
                },
                "spouse": {
                    "person_id": {YEAR: 2},
                    "is_tax_unit_head_or_spouse": {YEAR: True},
                    "is_tax_unit_dependent": {YEAR: False},
                    "is_ssi_ineligible_spouse": {YEAR: True},
                    "ssi_earned_income": {YEAR: 12_000},
                    "ssi_unearned_income": {YEAR: 0},
                    "ssi_spousal_deeming_child_allocations": {
                        month: 0 for month in allocations
                    },
                },
            },
            "marital_units": {"couple": {"members": ["claimant", "spouse"]}},
            "tax_units": {
                "couple": {
                    "members": ["claimant", "spouse"],
                    "tax_unit_married": {YEAR: True},
                }
            },
            "households": {"home": {"members": ["claimant", "spouse"]}},
        },
    )


def test_computed_annual_cache_does_not_replace_monthly_budgets(small_system):
    name = "ssi_earned_income_deemed_from_ineligible_spouse"
    allocations = {
        f"2026-{month:02d}": 0 if month <= 6 else 200 for month in range(1, 13)
    }
    simulation = spouse_income_simulation(small_system, allocations)
    # Six months of $1,000 and six of $800 are not $900 in every month.
    np.testing.assert_array_equal(simulation.calculate(name, YEAR), [10_800, 0])
    np.testing.assert_array_equal(
        simulation.calculate(f"{name}_monthly", MONTH), [1_000, 0]
    )
    np.testing.assert_array_equal(
        simulation.calculate(f"{name}_monthly", "2026-07"), [800, 0]
    )

    # Setting the input on the branch drops the ``_monthly`` values it
    # inherited: before calculating each of them, ``annual_input`` recorded
    # a store of this variable for the year.
    branch = simulation.get_branch("first_annual_override")
    branch.set_input(name, YEAR, [24_000, 0])
    np.testing.assert_array_equal(
        branch.calculate(f"{name}_monthly", MONTH), [2_000, 0]
    )
    np.testing.assert_array_equal(
        simulation.calculate(f"{name}_monthly", MONTH), [1_000, 0]
    )


@pytest.mark.parametrize(
    "mode, expected",
    [("normal", 1_000), ("neutralized", 0), ("abolished", 0)],
)
def test_disabled_annual_interface_reaches_monthly_budget(mode, expected):
    name = "ssi_earned_income_deemed_from_ineligible_spouse"
    parameters = ParameterNode(
        "",
        data={
            "gov": {
                "abolitions": {
                    name: {"values": {"2026-01-01": mode == "abolished"}},
                    "ssi_earned_income": {"values": {"2026-01-01": False}},
                    "is_ssi_eligible": {"values": {"2026-01-01": False}},
                },
                "ssa": {
                    "ssi": {
                        "income": {
                            "exclusions": {
                                "blind_or_disabled_working_student": {
                                    "age_limit": {"values": {"2026-01-01": 22}}
                                }
                            }
                        }
                    }
                },
            }
        },
    )
    system = make_small_system(parameters)
    if mode == "neutralized":
        system.neutralize_variable(name)
    simulation = spouse_income_simulation(system, {MONTH: 0})

    # Raw spouse earnings would otherwise deem 1,000 in this month.
    np.testing.assert_array_equal(
        simulation.calculate("ssi_earned_income", MONTH), [0, 1_000]
    )
    np.testing.assert_array_equal(
        simulation.calculate(f"{name}_monthly", MONTH), [expected, 0]
    )


def test_abolished_deeming_flag_reaches_annual_screens_as_a_boolean_array():
    name = "is_ssi_spousal_deeming_applies"
    parameters = ParameterNode(
        "", data={"gov": {"abolitions": {name: {"values": {"2026-01-01": True}}}}}
    )
    simulation = spouse_income_simulation(make_small_system(parameters), {MONTH: 0})
    person = simulation.populations["person"]

    flag = ssi_budget_spousal_deeming_applies(
        person, make_period(str(YEAR)), parameters
    )
    # The input adapter returns a scalar zero for an abolished name. Annual
    # screens negate the flag and pass it to select, which takes boolean
    # arrays only.
    assert flag.dtype == bool
    np.testing.assert_array_equal(flag, [False, False])
    np.testing.assert_array_equal(np.select([flag, ~flag], [1, 2]), [2, 2])
