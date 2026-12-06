from policyengine_us.model_api import *


class ok_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/adult-and-family-services/OklahomaTANFPlan.pdf#page=8"
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        # Per OAC 340:10-3-39: Unearned income counted at gross amount
        person = spm_unit.members
        member = person("ok_tanf_is_assistance_unit_member", period)
        unearned_income = spm_unit.sum(
            member * person("tanf_gross_unearned_income", period)
        )
        income = spm_unit("ok_tanf_countable_earned_income", period) + unearned_income
        # Per OAC 340:10-3-33(b): Deduct dependent care expenses
        dependent_care_deduction = spm_unit("ok_tanf_dependent_care_deduction", period)
        return max_(income - dependent_care_deduction, 0)
