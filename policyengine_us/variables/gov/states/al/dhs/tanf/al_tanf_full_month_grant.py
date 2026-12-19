from policyengine_us.model_api import *


class al_tanf_full_month_grant(Variable):
    value_type = float
    entity = SPMUnit
    label = "Alabama TANF full-month grant before non-financial eligibility rules"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=8",
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=26",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=20",
    )
    defined_for = StateCode.AL

    def formula(spm_unit, period, parameters):
        payment_standard = spm_unit("al_tanf_payment_standard", period)
        countable_income = spm_unit("al_tanf_countable_income", period)
        return min_(max_(payment_standard - countable_income, 0), payment_standard)

    # Use Rule .32 in the month of its June 28, 1983 effective date.
    def formula_1983_06_01(spm_unit, period, parameters):
        payment_standard = spm_unit("al_tanf_payment_standard", period)
        countable_income = spm_unit("al_tanf_countable_income", period)
        rounded_income = np.floor(countable_income + 0.5)
        return min_(max_(payment_standard - rounded_income, 0), payment_standard)

    # Use the minimum in the month of its November 10, 1997 effective date.
    def formula_1997_11_01(spm_unit, period, parameters):
        grant = al_tanf_full_month_grant.formula_1983_06_01(
            spm_unit, period, parameters
        )
        minimum_payment = parameters(period.stop).gov.states.al.dhs.tanf.minimum_payment
        return where(grant >= minimum_payment, grant, 0)
