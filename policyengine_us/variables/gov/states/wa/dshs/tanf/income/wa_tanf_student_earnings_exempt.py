from policyengine_us.model_api import *


class wa_tanf_student_earnings_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Washington TANF student earnings exemption"
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=74.08A.230",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-450-0070",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-404-0005",
    )
    defined_for = StateCode.WA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wa.dshs.tanf.income
        year = period.this_year
        age = person("age", year)
        is_minor = person("is_child", year)
        full_time_student = person("is_full_time_student", year)
        # WAC 388-450-0070(2)(a) & WAC 388-404-0005(1)(b): full-time secondary
        # students under age 19 also qualify for the child earnings disregard.
        secondary_student_under_max_age = (
            (age < p.student_secondary_max_age)
            & person("is_in_secondary_school", year)
            & full_time_student
        )
        # RCW 74.08A.230(2)(b): minor part-time students carrying at least half
        # the normal load and working fewer than 35 hours per week qualify.
        part_time_minor_student = (
            is_minor
            & person("is_part_time_college_student", year)
            & (
                person("weekly_hours_worked", year)
                < p.student_part_time_max_weekly_hours
            )
        )
        return (
            (is_minor & full_time_student)
            | secondary_student_under_max_age
            | part_time_minor_student
        )
