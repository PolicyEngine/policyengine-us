from policyengine_us.model_api import *


def _combined_income_before_child_support(spm_unit, period):
    countable_earned = spm_unit("mt_tanf_countable_earned_income", period)
    dependent_care_deduction = spm_unit("mt_tanf_dependent_care_deduction", period)
    earned_after_deductions = max_(countable_earned - dependent_care_deduction, 0)
    gross_unearned = spm_unit("mt_tanf_gross_unearned_income", period)
    return earned_after_deductions + gross_unearned


class mt_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Montana Temporary Assistance for Needy Families (TANF) countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.mt.gov/gateway/RuleNo.asp?RN=37.78.406",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/tanf602-1jan012018.pdf#page=2",
    )
    defined_for = StateCode.MT

    def formula(spm_unit, period, parameters):
        return _combined_income_before_child_support(spm_unit, period)

    def formula_2003_07_01(spm_unit, period, parameters):
        combined_income = _combined_income_before_child_support(spm_unit, period)
        person = spm_unit.members
        in_assistance_unit = person("mt_tanf_payment_eligible_parent", period) | person(
            "mt_tanf_payment_eligible_child", period
        )
        support = max_(person("mt_tanf_qualifying_child_support", period), 0)
        monthly_support = spm_unit.sum(in_assistance_unit * support)
        return max_(combined_income - monthly_support, 0)
