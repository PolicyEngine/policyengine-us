from policyengine_us.model_api import *


class wv_works(Variable):
    value_type = float
    entity = SPMUnit
    label = "West Virginia WV Works benefit"
    unit = USD
    definition_period = MONTH
    # PDF pages 129, 587
    reference = "https://bfa.wv.gov/media/40020/download?inline#page=129"
    defined_for = "wv_works_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.wv.dhhr.works
        size = spm_unit("spm_unit_size", period.this_year)
        capped_size = min_(size, p.max_household_size)
        payment_standard = p.payment_standard.amount[capped_size]
        countable_income = spm_unit("wv_works_countable_income", period)
        benefit = payment_standard - countable_income
        issuance = where(benefit > 0, max_(benefit, p.minimum_payment), 0)
        return min_(issuance, payment_standard)
