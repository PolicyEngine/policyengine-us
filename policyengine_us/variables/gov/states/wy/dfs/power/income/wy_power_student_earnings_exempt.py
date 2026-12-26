from policyengine_us.model_api import *


class wy_power_student_earnings_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Wyoming POWER student earnings are exempt"
    definition_period = MONTH
    reference = "https://wyoleg.gov/statutes/compress/title42.pdf#page=25"
    documentation = (
        "W.S. 42-2-202(d)(iii) excludes a dependent full-time student's "
        "earnings before age 18, except for minor parents. An adult in the "
        "same assistance unit is a proxy for a caretaker relative. Override "
        "this flag for months when care, dependency or attendance differs."
    )
    defined_for = StateCode.WY

    def formula(person, period, parameters):
        year = period.this_year
        age = person("monthly_age", period)
        # A monthly age supplied only for the student zeroes other members'
        # monthly ages. Use their annual age to identify adult caretakers.
        caretaker_age = where(age == 0, person("age", year), age)
        lives_with_adult = person.spm_unit.any(caretaker_age >= 18)
        return (
            (age < 18)
            & person("is_full_time_student", year)
            & ~person("is_parent", year)
            & ~person("wy_power_emancipated", period)
            & lives_with_adult
        )
