from policyengine_us.model_api import *


def get_wa_countable_earned_income(spm_unit, period, parameters, earnings_exempt):
    """Earnings after the student exclusion and the earned income disregards.

    A person's self-employment loss doesn't offset another person's earnings
    (WAC 388-450-0085(4)).
    """
    person = spm_unit.members
    earnings = max_(person("tanf_gross_earned_income", period), 0)
    gross_earned = spm_unit.sum(where(earnings_exempt, 0, earnings))
    p = parameters(
        period
    ).gov.states.wa.dshs.tanf.income.deductions.earned_income_disregard
    remainder = max_(gross_earned - p.amount, 0) if p.in_effect else gross_earned
    return remainder * (1 - p.rate)


class wa_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington TANF countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0170",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0070",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0085",
    )
    defined_for = StateCode.WA

    def formula(spm_unit, period, parameters):
        exempt = spm_unit.members("wa_tanf_student_earnings_exempt", period)
        return get_wa_countable_earned_income(spm_unit, period, parameters, exempt)
