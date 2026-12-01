from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip.income._deductions import (
    deduct_mfip_income,
)


class mn_mfip_combined_payment(Variable):
    value_type = float
    entity = SPMUnit
    label = "Minnesota MFIP combined cash and food payment before eligibility"
    unit = USD
    definition_period = MONTH
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.16#stat.142G.16.2"

    def formula(spm_unit, period, parameters):
        full_standard = spm_unit("mn_mfip_full_transitional_standard", period)
        family_wage_level = spm_unit("mn_mfip_family_wage_level", period)
        countable_earned = spm_unit("mn_mfip_countable_earned_income", period)
        countable_unearned = spm_unit("mn_mfip_countable_unearned_income", period)
        countable_earned, countable_unearned = deduct_mfip_income(
            spm_unit, period, parameters, countable_earned, countable_unearned
        )
        after_earnings = min_(
            max_(family_wage_level - countable_earned, 0), full_standard
        )
        after_unearned = max_(after_earnings - countable_unearned, 0)
        return min_(after_unearned, full_standard)
