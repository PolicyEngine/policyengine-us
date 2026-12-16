from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.mdhhs.fip.income._budget import (
    group_earned_income,
)


class mi_fip_countable_earned_income_for_benefit(Variable):
    value_type = float
    entity = SPMUnit
    label = "Michigan FIP countable earned income for benefit"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/518.pdf",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/520.pdf",
    )
    defined_for = StateCode.MI

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.fip.income
        return group_earned_income(
            spm_unit,
            period,
            p,
            "mi_fip_earned_income_after_deductions_for_benefit_person",
            p.disregard.ongoing_rate,
        )
