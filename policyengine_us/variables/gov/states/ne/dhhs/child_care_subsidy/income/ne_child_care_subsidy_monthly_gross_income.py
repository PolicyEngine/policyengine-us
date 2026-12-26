from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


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
        return spm_unit(
            "ne_child_care_subsidy_monthly_gross_earned_income", period
        ) + spm_unit("ne_child_care_subsidy_monthly_gross_unearned_income", period)
