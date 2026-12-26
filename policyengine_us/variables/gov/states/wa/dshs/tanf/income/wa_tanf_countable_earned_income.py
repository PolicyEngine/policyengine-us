from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.benefit.wa_tanf_assistance_unit_size import (
    get_wa_ssi_income_left_out,
)
from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_income_eligible import (
    _person_gross_earned_f64,
)


def get_wa_countable_earned_income(spm_unit, period, parameters, earnings_exempt):
    """Earnings after the student exclusion and the earned income disregards.

    A self-employment loss offsets no other earnings, neither the person's own
    nor another person's (WAC 388-450-0085(4)). The result is in double precision.
    """
    person = spm_unit.members
    earnings = max_(_person_gross_earned_f64(person, period, parameters), 0)
    exempt = earnings_exempt | get_wa_ssi_income_left_out(person, period, parameters)
    gross_earned = spm_unit.sum(where(exempt, 0, earnings))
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
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-408-0020",
    )
    defined_for = StateCode.WA

    def formula(spm_unit, period, parameters):
        exempt = spm_unit.members("wa_tanf_student_earnings_exempt", period)
        return get_wa_countable_earned_income(spm_unit, period, parameters, exempt)
