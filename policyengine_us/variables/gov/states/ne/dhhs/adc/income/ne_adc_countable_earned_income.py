from policyengine_us.model_api import *


def calculate_ne_adc_net_earned_income(spm_unit, period, disregard_rate):
    person = spm_unit.members
    excluded_student = person("ne_adc_student_earnings_exempt", period)
    person_earnings = person("tanf_gross_earned_income", period)
    gross_earned = spm_unit.sum(where(excluded_student, 0, person_earnings))

    earned_after_disregard = gross_earned * (1 - disregard_rate)
    child_care = max_(spm_unit("ne_adc_qualifying_child_care_expenses", period), 0)
    return earned_after_disregard - min_(child_care, max_(earned_after_disregard, 0))


class ne_adc_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nebraska ADC countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=68-1726",
        # PDF pages 24, 27, 35
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_468.pdf/223#page=24",
    )
    defined_for = StateCode.NE

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.adc.income
        disregard = p.earned_income_disregard
        is_enrolled = spm_unit("is_tanf_enrolled", period)
        disregard_rate = where(is_enrolled, disregard.ongoing, disregard.initial)
        return calculate_ne_adc_net_earned_income(spm_unit, period, disregard_rate)
