from policyengine_us.model_api import *


class wa_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington TANF countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-450-0170&pdf=true#page=1",
    )
    defined_for = StateCode.WA

    def formula(spm_unit, period, parameters):
        gross_earned = add(spm_unit, period, ["tanf_gross_earned_income"])
        p = parameters(period)
        deductions = p.gov.states.wa.dshs.tanf.income.deductions
        disregard = deductions.earned_income_disregard

        if disregard.in_effect:
            remainder = max_(gross_earned - disregard.amount, 0)
        else:
            remainder = gross_earned

        countable_earned = remainder * (1 - disregard.rate)
        care_deduction = add(
            spm_unit, period, ["wa_cash_assistance_dependent_care_deduction"]
        )
        return countable_earned - min_(care_deduction, max_(countable_earned, 0))
