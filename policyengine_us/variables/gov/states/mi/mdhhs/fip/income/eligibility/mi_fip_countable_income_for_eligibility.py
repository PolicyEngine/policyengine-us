from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.mdhhs.fip.income._budget import (
    countable_unearned_income,
)


class mi_fip_countable_income_for_eligibility(Variable):
    value_type = float
    entity = SPMUnit
    label = "Michigan FIP countable income for eligibility"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/520.pdf",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/503.pdf",
    )
    defined_for = StateCode.MI

    # BEM 520 Section C: Qualifying Income Test
    # Line C9: "Enter the sum of line 7 and line 8"
    # Line 7: Countable earned income (20% rate for initial eligibility)
    # Line 8: Countable unearned income
    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.fip.income
        earned = spm_unit("mi_fip_countable_earned_income_for_eligibility", period)
        return earned + countable_unearned_income(spm_unit, period, p)
