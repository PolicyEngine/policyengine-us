from policyengine_us.model_api import *


class nh_fanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "New Hampshire FANF gross earned income after the student exclusion"
    definition_period = MONTH
    unit = USD
    reference = (
        "https://gc.nh.gov/rsa/html/xii/167/167-80.htm",
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",
    )
    defined_for = StateCode.NH

    def formula(person, period, parameters):
        return person("tanf_gross_earned_income", period)

    def formula_1996_08_02(person, period, parameters):
        year = period.this_year
        in_school = person("is_in_k12_school", year) | person(
            "is_in_secondary_school", year
        )
        exclude = (
            person("nh_fanf_dependent_child", period)
            & person("is_full_time_student", year)
            & in_school
        )
        return where(exclude, 0, person("tanf_gross_earned_income", period))
