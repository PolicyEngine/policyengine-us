from policyengine_us.model_api import *


class co_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Colorado TANF income eligible"
    definition_period = YEAR
    defined_for = StateCode.CO

    reference = "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=52"

    def formula(spm_unit, period, parameters):
        earned = spm_unit("co_tanf_countable_earned_income_need", period)
        unearned = spm_unit("co_tanf_countable_gross_unearned_income", period)
        need_standard = spm_unit("co_tanf_need_standard", period)
        gross_earned = spm_unit("co_tanf_countable_gross_earned_income", period)
        # Section 3.606.1.J uses a strict cutoff when the unit reports earnings.
        reports_earnings = (gross_earned > 0) | (earned > 0)
        income = earned + unearned
        return (income < need_standard) | (
            (income == need_standard) & ~reports_earnings
        )
