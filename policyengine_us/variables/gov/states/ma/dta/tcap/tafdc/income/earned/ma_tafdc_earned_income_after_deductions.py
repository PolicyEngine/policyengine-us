from policyengine_us.model_api import *


class ma_tafdc_earned_income_after_deductions(Variable):
    value_type = float
    unit = USD
    entity = SPMUnit
    label = "Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) earned income after deductions"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-280",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-236",
    )
    defined_for = StateCode.MA

    def formula(spm_unit, period, parameters):
        # The 50% disregard only applies the unit has received TAFDC in the past 4 months and
        # is re-applying due to temporary ineligibility
        person = spm_unit.members
        # Per 106 CMR 704.236, the income of a teen parent's parents is deemed
        # to the teen parent's filing unit instead of counted directly.
        in_unit = ~person("ma_tafdc_excluded_from_teen_parent_unit", period)
        gross_earned_income = spm_unit.sum(
            person("ma_tcap_gross_earned_income", period, options=[ADD]) * in_unit
        )
        work_related_expense_deduction = spm_unit.sum(
            person("ma_tafdc_work_related_expense_deduction", period, options=[ADD])
            * in_unit
        )
        dependent_care_deduction = add(
            spm_unit, period, ["ma_tafdc_dependent_care_deduction"]
        )
        deductions = work_related_expense_deduction + dependent_care_deduction
        return max_(gross_earned_income - deductions, 0)
