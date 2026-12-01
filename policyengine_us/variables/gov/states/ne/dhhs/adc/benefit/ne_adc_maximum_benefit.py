from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.adc.income.ne_adc_countable_earned_income import (
    calculate_ne_adc_net_earned_income,
)


class ne_adc_maximum_benefit(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nebraska ADC maximum benefit before unearned income deduction"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=68-1713",
        "https://nebraskalegislature.gov/laws/statutes.php?statute=68-1726",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_468.pdf/223#page=35",
    )
    defined_for = StateCode.NE

    def formula(spm_unit, period, parameters):
        need_standard = spm_unit("ne_adc_need_standard", period)
        p = parameters(period).gov.states.ne.dhhs.adc.income
        # The payment budget uses the ongoing disregard for approved applicants.
        countable_earned = calculate_ne_adc_net_earned_income(
            spm_unit, period, p, p.earned_income_disregard.ongoing
        )
        payment_standard = spm_unit("ne_adc_payment_standard", period)
        # Gap budgeting: Gap = Standard of Need - Net Earned Income
        gap = max_(need_standard - countable_earned, 0)
        # Benefit = min(Gap, Payment Standard)
        return min_(gap, payment_standard)
