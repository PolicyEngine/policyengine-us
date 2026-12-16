from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip.income._child_support_paid import (
    deduct_child_support_paid,
)


class mn_mfip_countable_income_for_eligibility(Variable):
    value_type = float
    entity = SPMUnit
    label = "Minnesota MFIP countable income for eligibility"
    unit = USD
    definition_period = MONTH
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.16#stat.142G.16.1"
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        countable_earned = spm_unit(
            "mn_mfip_countable_earned_income_for_eligibility", period
        )
        countable_unearned = spm_unit("mn_mfip_countable_unearned_income", period)
        earned, unearned = deduct_child_support_paid(
            spm_unit, period, parameters, countable_earned, countable_unearned
        )
        return earned + unearned
