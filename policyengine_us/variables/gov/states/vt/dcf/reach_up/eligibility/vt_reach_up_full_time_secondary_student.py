from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.reach_up.income.vt_reach_up_student import (
    entered,
    resolved,
    annual_enrollment,
)


class vt_reach_up_full_time_secondary_student(Variable):
    value_type = bool
    entity = Person
    label = "Vermont Reach Up full-time secondary student"
    documentation = "Include equivalent training and the month of completion. Supply monthly status when it differs from annual attendance. An entry here takes precedence over vt_reach_up_student. Without one, a person who is not a student in the month does not attend full time."
    definition_period = MONTH
    defined_for = StateCode.VT
    reference = "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=33"

    def formula(person, period, parameters):
        return secondary_attendance(person, period)


def secondary_attendance(person, period):
    year = period.this_year
    student = resolved(person, period, "vt_reach_up_student", annual_enrollment)
    # Annual full-time status defaults to false after age 17. Assume
    # secondary enrollment is full time unless reported otherwise.
    part_time = entered(person, "is_full_time_student", year) & ~person(
        "is_full_time_student", year
    )
    return student & person("is_in_secondary_school", year) & ~part_time
