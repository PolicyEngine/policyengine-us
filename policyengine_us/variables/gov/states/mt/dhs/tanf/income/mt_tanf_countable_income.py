from policyengine_us.model_api import *


class mt_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Montana Temporary Assistance for Needy Families (TANF) countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/tanf602-1jan012018.pdf#page=2"
    )
    defined_for = StateCode.MT

    def formula(spm_unit, period, parameters):
        countable_earned = spm_unit("mt_tanf_countable_earned_income", period)
        dependent_care_deduction = spm_unit("mt_tanf_dependent_care_deduction", period)
        earned_after_deductions = max_(countable_earned - dependent_care_deduction, 0)
        gross_unearned = spm_unit("mt_tanf_gross_unearned_income", period)
        return earned_after_deductions + gross_unearned

    def formula_2018_01_01(spm_unit, period, parameters):
        combined_income = mt_tanf_countable_income.formula(spm_unit, period, parameters)
        # Deduct legally obligated child support paid to non-household members.
        child_support_paid = add(spm_unit, period, ["child_support_expense"])
        return max_(combined_income - child_support_paid, 0)
