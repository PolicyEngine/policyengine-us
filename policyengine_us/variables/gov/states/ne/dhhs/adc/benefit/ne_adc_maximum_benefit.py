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
        "https://nebraskalegislature.gov/FloorDocs/104/PDF/Slip/LB607.pdf#page=3",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_468.pdf/223#page=35",
    )
    defined_for = StateCode.NE

    def formula(spm_unit, period, parameters):
        countable_earned = spm_unit("ne_adc_countable_earned_income", period)
        return _maximum_from_gap(spm_unit, period, countable_earned)

    def formula_2015_08_30(spm_unit, period, parameters):
        # LB607 first applies to a full monthly budget in September 2015.
        p = parameters(period).gov.states.ne.dhhs.adc.income
        countable_earned = where(
            spm_unit("is_tanf_enrolled", period),
            spm_unit("ne_adc_countable_earned_income", period),
            calculate_ne_adc_net_earned_income(
                spm_unit, period, p.earned_income_disregard.ongoing
            ),
        )
        return _maximum_from_gap(spm_unit, period, countable_earned)


def _maximum_from_gap(spm_unit, period, countable_earned):
    need_standard = spm_unit("ne_adc_need_standard", period)
    payment_standard = spm_unit("ne_adc_payment_standard", period)
    return min_(max_(need_standard - countable_earned, 0), payment_standard)
