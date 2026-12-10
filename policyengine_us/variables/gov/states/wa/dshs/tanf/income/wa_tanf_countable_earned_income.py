from policyengine_us.model_api import *


class wa_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington TANF countable earned income"
    unit = USD
    definition_period = MONTH
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0170"
    defined_for = StateCode.WA

    def formula(spm_unit, period, parameters):
        gross_earned = spm_unit("wa_tanf_gross_earned_income", period)
        p = parameters(
            period
        ).gov.states.wa.dshs.tanf.income.deductions.earned_income_disregard

        return countable_earned_income(gross_earned, p)


def countable_earned_income(gross_earned, disregard):
    if disregard.in_effect:
        gross_earned = max_(gross_earned - disregard.amount, 0)
    return gross_earned * (1 - disregard.rate)
