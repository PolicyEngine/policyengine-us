from policyengine_us.model_api import *


class wy_power_student_earnings_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Wyoming POWER student earnings are exempt"
    definition_period = MONTH
    reference = "https://wyoleg.gov/statutes/compress/title42.pdf#page=25"
    documentation = (
        "W.S. 42-2-202(d)(iii) excludes a dependent full-time student's "
        "earnings before age 18, except for minor parents. Ages 5 through 17 "
        "default to full-time attendance unless is_full_time_student is entered. "
        "Every adult in the SPM unit, on SSI or not, is presumed to be a caretaker. "
        "Set wy_power_student_earnings_exempt to false if none provides care."
    )
    defined_for = StateCode.WY

    def formula(person, period, parameters):
        year = period.this_year
        age = person("age_in_month", period)
        lives_with_adult = person.spm_unit.any(age >= 18)
        return (
            (age < 18)
            & person("is_full_time_student", year)
            & ~person("is_parent", year)
            & ~person("wy_power_emancipated", period)
            & lives_with_adult
        )
