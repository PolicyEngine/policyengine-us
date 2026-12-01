from policyengine_us.model_api import *


def calculate_ne_adc_net_earned_income(
    spm_unit, period, income_parameters, disregard_rate
):
    person = spm_unit.members
    year = period.this_year
    age = person("age", year)
    in_school = (
        person("is_in_secondary_school", year)
        | person("is_full_time_student", year)
        | person("is_part_time_college_student", year)
        | person("technical_institution_student", year)
    )
    is_head_or_spouse = person("is_tax_unit_head_or_spouse", year)
    excluded_student = (
        (age <= income_parameters.student_earnings_exclusion_age_limit)
        & in_school
        & ~is_head_or_spouse
    )
    person_earnings = person("tanf_gross_earned_income", period)
    gross_earned = spm_unit.sum(where(excluded_student, 0, person_earnings))

    earned_after_disregard = gross_earned * (1 - disregard_rate)
    child_care = max_(spm_unit("childcare_expenses", period), 0)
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
        return calculate_ne_adc_net_earned_income(spm_unit, period, p, disregard_rate)
