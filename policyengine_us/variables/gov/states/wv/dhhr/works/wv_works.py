from policyengine_us.model_api import *


class wv_works(Variable):
    value_type = float
    entity = SPMUnit
    label = "West Virginia WV Works benefit"
    unit = USD
    definition_period = MONTH
    # PDF pages 129, 398, 587
    reference = "https://bfa.wv.gov/media/40020/download?inline#page=129"
    defined_for = "wv_works_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.wv.dhhr.works
        size = spm_unit("wv_works_assistance_group_size", period)
        capped_size = np.clip(size, 1, p.max_household_size)
        payment_standard = p.payment_standard.amount[capped_size]
        # Subtract the same cent-rounded income that the net screen tests.
        countable_income = np.round(spm_unit("wv_works_countable_income", period), 2)
        benefit = np.round(payment_standard - countable_income, 2)
        issuance = where(benefit > 0, max_(benefit, p.minimum_payment), 0)
        return where(size > 0, min_(issuance, payment_standard), 0)
