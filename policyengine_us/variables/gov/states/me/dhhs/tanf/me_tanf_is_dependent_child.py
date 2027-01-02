from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf._relationships import (
    annual_entry,
    reported_caretaker,
)


class me_tanf_is_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Maine TANF dependent child"
    definition_period = MONTH
    # 10-144 C.M.R. Ch. 331, Ch. II, Section A(2)
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=2"
    defined_for = StateCode.ME

    def formula_1997_06_12(person, period, parameters):
        limit = parameters(period).gov.states.me.dhhs.tanf.dependent_child_age_limit
        age = person("age_in_month", period)
        # Rule 124A II A(2)(b). Presume full-time secondary attendance
        # only for a pupil who left the annual answer blank.
        year = period.this_year
        student = (
            person("is_in_secondary_school", year)
            & (
                ~annual_entry(person, "is_full_time_student", year)
                | person("is_full_time_student", year)
            )
            & ~person("me_tanf_part_time_secondary_student", period)
        )
        # A minor who explicitly maintains the home is its caretaker,
        # even when an excluded adult also lives there (II E(3)(b)).
        caretaker = (age < limit.non_student) & reported_caretaker(person, year)
        return (age < where(student, limit.student, limit.non_student)) & ~caretaker
