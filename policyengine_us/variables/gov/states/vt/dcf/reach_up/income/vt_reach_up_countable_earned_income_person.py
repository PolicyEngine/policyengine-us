from policyengine_us.model_api import *


class vt_reach_up_countable_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Vermont Reach Up countable earned income for each person"
    unit = USD
    definition_period = MONTH
    reference = (
        # PDF pages 75, 78
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=75"
    )
    defined_for = StateCode.VT

    def formula(person, period, parameters):
        p = parameters(period).gov.states.vt.dcf.reach_up.income.earned_disregard
        gross_earned = person("tanf_gross_earned_income", period)
        return _apply_earned_income_disregard(gross_earned, p)

    def formula_2024_08_01(person, period, parameters):
        p = parameters(period).gov.states.vt.dcf.reach_up.income.earned_disregard
        year = period.this_year
        gross_earned = person("tanf_gross_earned_income", period)
        student = (
            person("is_full_time_student", year)
            | person("is_in_secondary_school", year)
            | person("is_in_k12_school", year)
            | person("is_part_time_college_student", year)
            | person("technical_institution_student", year)
        )
        dependent_child = person("vt_reach_up_dependent_child", period)
        gross_earned = where(dependent_child & student, 0, gross_earned)
        return _apply_earned_income_disregard(gross_earned, p)


def _apply_earned_income_disregard(gross_earned, p):
    after_flat = max_(gross_earned - p.flat, 0)
    return after_flat * (1 - p.rate)
