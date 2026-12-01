from policyengine_us.model_api import *


class al_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Alabama TANF"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=8",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=20",
    )
    defined_for = "al_tanf_eligible"

    def formula(spm_unit, period, parameters):
        payment_standard = spm_unit("al_tanf_payment_standard", period)
        countable_income = spm_unit("al_tanf_countable_income", period)
        benefit = max_(payment_standard - countable_income, 0)
        return min_(benefit, payment_standard)

    def formula_1997_11_10(spm_unit, period, parameters):
        payment_standard = spm_unit("al_tanf_payment_standard", period)
        countable_income = spm_unit("al_tanf_countable_income", period)
        rounded_income = np.floor(countable_income + 0.5)
        benefit = min_(max_(payment_standard - rounded_income, 0), payment_standard)
        minimum_payment = parameters(period).gov.states.al.dhs.tanf.minimum_payment
        return where(benefit >= minimum_payment, benefit, 0)
