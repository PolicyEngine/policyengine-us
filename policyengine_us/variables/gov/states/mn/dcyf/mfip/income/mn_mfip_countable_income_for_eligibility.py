from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip.income._deductions import (
    deduct_mfip_income,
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
        earned = spm_unit("mn_mfip_countable_earned_income_for_eligibility", period)
        unearned = spm_unit("mn_mfip_countable_unearned_income", period)
        earned, unearned = deduct_mfip_income(
            spm_unit, period, parameters, earned, unearned
        )
        return earned + unearned
