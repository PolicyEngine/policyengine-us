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
