"""Formulas that compare with current law read it through core's declared calls.

medicaid_slcsp_state_denominator, medicaid_slcsp_relative_cost_index,
fica_pre_tax_contributions and child_care_subsidies declare
``current_law_read = True``. Core's ``export_current_law_values`` saves them
from a simulation without a reform, and a reform simulation given those values
(``current_law_values=``) uses them where its formulas read current law,
instead of calculating them in its current-law copy. The results are the same
either way.
"""

import numpy as np
from policyengine_core.reforms import Reform
from policyengine_core.simulations import export_current_law_values

from policyengine_us import Simulation

YEAR = 2026
DATES = "2020-01-01.2100-12-31"


def employer_rate_reform():
    """Raise the employer Social Security rate from 6.2% to 7%.

    The employee share of the change keeps its default, 1, so
    employer_payroll_tax_fixed_employer_cost_change moves pay.
    """
    return Reform.from_dict(
        {"gov.irs.payroll.social_security.rate.employer": {DATES: 0.07}},
        country_id="us",
    )


def texas_worker_situation():
    """One Texas adult whose pay has FICA pre-tax deductions."""
    return {
        "people": {
            "worker": {
                "age": {YEAR: 40},
                "employment_income": {YEAR: 60_000},
                "pre_tax_health_insurance_premiums": {YEAR: 5_000},
            }
        },
        "tax_units": {"tax_unit": {"members": ["worker"]}},
        "spm_units": {"spm_unit": {"members": ["worker"]}},
        "families": {"family": {"members": ["worker"]}},
        "marital_units": {"marital_unit": {"members": ["worker"]}},
        "households": {
            "household": {"members": ["worker"], "state_code": {YEAR: "TX"}}
        },
    }


def test_supplied_current_law_values_are_not_calculated_by_the_copy():
    current_law = Simulation(situation=texas_worker_situation())
    current_law_values = export_current_law_values(current_law, YEAR)
    supplied = Simulation(
        situation=texas_worker_situation(),
        reform=employer_rate_reform(),
        current_law_values=current_law_values,
    )
    calculated = Simulation(
        situation=texas_worker_situation(), reform=employer_rate_reform()
    )
    assert calculated.calculate("fica_pre_tax_contributions", YEAR).sum() > 0, (
        "the worker's FICA pre-tax contributions must be nonzero"
    )

    for variable in (
        "medicaid_slcsp_state_denominator",
        "employer_payroll_tax_fixed_employer_cost_change",
    ):
        np.testing.assert_array_equal(
            supplied.calculate(variable, YEAR),
            calculated.calculate(variable, YEAR),
            err_msg=variable,
        )

    copy = supplied.current_law_simulation()
    for variable in (
        "medicaid_slcsp_state_denominator",
        "fica_pre_tax_contributions",
    ):
        assert copy.get_array(variable, YEAR) is None, (
            f"the current-law copy calculated {variable}, which was supplied"
        )


def test_branch_named_baseline_calculates_its_own_medicaid_denominator():
    # Built without supplied values, so a branch that read current law would
    # make the current-law copy calculate the denominator.
    simulation = Simulation(
        situation=texas_worker_situation(), reform=employer_rate_reform()
    )
    branch = simulation.get_branch("other").get_branch("baseline")
    assert branch.branch_name == "baseline"
    assert branch.compares_with_current_law

    branch.calculate("medicaid_slcsp_state_denominator", YEAR)

    copy = simulation.current_law_simulation()
    assert copy is not branch
    assert copy.get_array("medicaid_slcsp_state_denominator", YEAR) is None


def new_york_family_situation():
    """A working parent with long-term capital gains and a child of 3 in paid
    care, in New York County."""
    members = ["parent", "child"]
    return {
        "people": {
            "parent": {
                "age": {YEAR: 30},
                "employment_income": {YEAR: 30_000},
                "weekly_hours_worked": {YEAR: 40},
                "weeks_worked": {YEAR: 52},
                "long_term_capital_gains": {YEAR: 10_000},
                "pre_tax_health_insurance_premiums": {YEAR: 2_000},
                "is_tax_unit_head": {YEAR: True},
                "is_household_head": {YEAR: True},
            },
            "child": {
                "age": {YEAR: 3},
                "childcare_hours_per_day": {YEAR: 8},
                "childcare_days_per_week": {YEAR: 5},
                "childcare_attending_days_per_month": {YEAR: 21},
                "is_tax_unit_dependent": {YEAR: True},
            },
        },
        "tax_units": {"tax_unit": {"members": members}},
        "families": {"family": {"members": members}},
        "spm_units": {
            "spm_unit": {
                "members": members,
                "spm_unit_pre_subsidy_childcare_expenses": {YEAR: 14_000},
                "meets_ccdf_activity_test": {YEAR: True},
            }
        },
        "households": {
            "household": {
                "members": members,
                "state_code": {YEAR: "NY"},
                "county_fips": {YEAR: "36061"},
            }
        },
    }


def mark_as_dataset(simulation):
    """Mark a simulation, and its current-law copy, as a dataset's."""
    simulation.is_over_dataset = True
    simulation.current_law_simulation().is_over_dataset = True
    return simulation


def test_current_law_readers_raise_no_undeclared_read_error():
    reform = Reform.from_dict(
        {
            "gov.irs.payroll.social_security.rate.employer": {DATES: 0.07},
            "gov.simulation.labor_supply_responses.elasticities.income": {DATES: -0.05},
            "gov.simulation.labor_supply_responses.elasticities.substitution.all": {
                DATES: 0.25
            },
            "gov.simulation.capital_gains_responses.elasticity": {DATES: -0.7},
        },
        country_id="us",
    )
    simulation = mark_as_dataset(
        Simulation(situation=new_york_family_situation(), reform=reform)
    )
    # Each reads current law through a declared call, which raises
    # UndeclaredCurrentLawReadError for a variable that doesn't declare
    # current_law_read.
    for variable in (
        "medicaid_slcsp_state_denominator",
        "medicaid_slcsp_relative_cost_index",
        "childcare_expenses",
        "labor_supply_behavioral_response",
        "capital_gains_behavioral_response",
        "employer_payroll_tax_fixed_employer_cost_change",
    ):
        simulation.calculate(variable, YEAR)


def test_supplied_values_over_a_dataset_give_the_same_results():
    current_law = mark_as_dataset(Simulation(situation=new_york_family_situation()))
    current_law_values = export_current_law_values(current_law, YEAR)
    supplied = mark_as_dataset(
        Simulation(
            situation=new_york_family_situation(),
            reform=employer_rate_reform(),
            current_law_values=current_law_values,
        )
    )
    calculated = mark_as_dataset(
        Simulation(situation=new_york_family_situation(), reform=employer_rate_reform())
    )
    assert calculated.calculate("child_care_subsidies", YEAR).sum() > 0, (
        "the family must receive a child care subsidy"
    )

    for variable in ("medicaid_slcsp_relative_cost_index", "childcare_expenses"):
        np.testing.assert_array_equal(
            supplied.calculate(variable, YEAR),
            calculated.calculate(variable, YEAR),
            err_msg=variable,
        )

    # The supplied values were used: the copy calculated neither.
    copy = supplied.current_law_simulation()
    for variable in ("medicaid_slcsp_relative_cost_index", "child_care_subsidies"):
        assert copy.get_array(variable, YEAR) is None, (
            f"the current-law copy calculated {variable}, which was supplied"
        )
