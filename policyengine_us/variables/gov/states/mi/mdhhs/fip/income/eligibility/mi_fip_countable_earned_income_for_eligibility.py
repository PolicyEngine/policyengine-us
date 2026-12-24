from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.mdhhs.fip.income._budget import (
    worksheet_earned_income,
)


class mi_fip_countable_earned_income_for_eligibility(Variable):
    value_type = float
    entity = SPMUnit
    label = "Michigan FIP countable earned income for eligibility"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/518.pdf",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/520.pdf",
    )
    defined_for = StateCode.MI

    def formula(spm_unit, period, parameters):
        # BEM 518: "Apply this disregard separately to each program group
        # member's earned income"
        return add(
            spm_unit,
            period,
            ["mi_fip_earned_income_after_deductions_for_eligibility_person"],
        )

    # January 2023 is the date of the cited whole-dollar worksheet.
    def formula_2023(spm_unit, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.fip.income.disregard
        return worksheet_earned_income(spm_unit, period, p, p.initial_rate)
