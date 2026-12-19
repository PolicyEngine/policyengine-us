from policyengine_us.model_api import *


class al_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Alabama TANF income eligibility"
    definition_period = MONTH
    reference = (
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=23",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=20",
    )
    defined_for = StateCode.AL

    def formula(spm_unit, period, parameters):
        countable_income = spm_unit("al_tanf_countable_income", period)
        payment_standard = spm_unit("al_tanf_payment_standard", period)
        return countable_income <= payment_standard

    def formula_1997_11_01(spm_unit, period, parameters):
        return spm_unit("al_tanf_full_month_grant", period) > 0
