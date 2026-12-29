from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.tanf.income.deductions.il_tanf_childcare_deduction import (
    il_tanf_intake_care,
)


class il_tanf_countable_earned_income_for_initial_eligibility(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) countable earned income for initial eligibility"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=15864",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-112.143",
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        countable_gross_earned_income = spm_unit(
            "il_tanf_countable_gross_earned_income", period
        )
        childcare_deduction = spm_unit("il_tanf_childcare_deduction", period)
        childcare_deduction = where(
            spm_unit("is_tanf_enrolled", period),
            childcare_deduction,
            max_(
                childcare_deduction, il_tanf_intake_care(spm_unit, period, parameters)
            ),
        )
        adjusted_earned_income = max_(
            countable_gross_earned_income - childcare_deduction, 0
        )
        initial_employment_deduction = add(
            spm_unit, period, ["il_tanf_initial_employment_deduction_person"]
        )
        return max_(adjusted_earned_income - initial_employment_deduction, 0)
