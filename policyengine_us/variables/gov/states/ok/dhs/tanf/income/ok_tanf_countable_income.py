from policyengine_us.model_api import *


class ok_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-10%20Circulation.pdf#page=35"
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        earned = spm_unit("ok_tanf_countable_earned_income", period)
        unearned = spm_unit.members("tanf_gross_unearned_income", period)
        receives_ssi = spm_unit.members("ok_tanf_receives_ssi", period)
        income = earned + spm_unit.sum(where(receives_ssi, 0, unearned))
        # Per OAC 340:10-3-33(b): Deduct dependent care expenses
        dependent_care_deduction = spm_unit("ok_tanf_dependent_care_deduction", period)
        return max_(income - dependent_care_deduction, 0)
