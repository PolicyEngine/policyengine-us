from policyengine_us.model_api import *


class ga_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Georgia TANF gross countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28-.12",
        "https://rules.sos.ga.gov/gac/290-2-28-.13",
        "https://pamms.dhs.ga.gov/dfcs/_exports/tanf-policy-manual.pdf#page=270",
    )
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        return person("tanf_gross_earned_income", period)

    def formula_1997_07_01(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov.states.ga.dfcs.tanf.income
        minor = person("is_child", year)
        in_school = person("is_in_k12_school", year) | person(
            "is_in_secondary_school", year
        )
        older_school_child = in_school & (person("age", year) < p.student_age_limit)
        student_child = (minor | older_school_child) & person(
            "is_full_time_student", year
        )
        earned = person("tanf_gross_earned_income", period)
        return where(student_child, 0, earned)
