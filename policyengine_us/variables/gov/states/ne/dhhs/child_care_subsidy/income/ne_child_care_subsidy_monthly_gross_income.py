from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.income.ne_child_care_subsidy_monthly_gross_earned_income import (
    annual_earned_income,
)
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.income.ne_child_care_subsidy_monthly_gross_unearned_income import (
    annual_unearned_income,
)


def annual_with_monthly_input(annual, monthly):
    # A stored monthly input can override the calculation for just one
    # family. Ignore smaller differences from float32 storage.
    monthly = monthly.astype(np.float64)
    average = (annual / MONTHS_IN_YEAR).astype(np.float32)
    entered = np.abs(monthly - average) > np.abs(np.spacing(average))
    return where(entered, monthly * MONTHS_IN_YEAR, annual)


def annual_components(spm_unit, period, parameters):
    earned = annual_with_monthly_input(
        annual_earned_income(spm_unit, period, parameters),
        spm_unit("ne_child_care_subsidy_monthly_gross_earned_income", period),
    )
    unearned = annual_with_monthly_input(
        annual_unearned_income(spm_unit, period, parameters),
        spm_unit("ne_child_care_subsidy_monthly_gross_unearned_income", period),
    )
    return earned, unearned


class ne_child_care_subsidy_monthly_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Nebraska Child Care Subsidy monthly gross program income"
    defined_for = StateCode.NE
    reference = (
        "https://dhhs.ne.gov/Guidance%20Docs/Title%20392%20-%20Child%20Care%20Subsidy.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        year = period.this_year
        if has_input_for_period(
            spm_unit.simulation, "ne_child_care_subsidy_gross_income", year
        ):
            return spm_unit("ne_child_care_subsidy_gross_income", period)
        earned, unearned = annual_components(spm_unit, period, parameters)
        return (earned + unearned) / MONTHS_IN_YEAR
