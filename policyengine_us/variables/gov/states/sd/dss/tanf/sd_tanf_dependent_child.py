from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sd.dss.tanf.sd_tanf_secondary_attendance import (
    SdTanfSecondaryAttendance,
)

# ARSD 67:10:01:01(5) defines both age limits.
NON_STUDENT_AGE_LIMIT = 18
FULL_TIME_SECONDARY_AGE_LIMIT = 19


class sd_tanf_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Meets South Dakota TANF dependent-child age and enrollment rules"
    definition_period = MONTH
    reference = "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A01.html"
    defined_for = StateCode.SD

    def formula(person, period, parameters):
        year = period.this_year
        age = person("age_in_month", period)
        attendance = person("sd_tanf_secondary_attendance", year)
        full_time_secondary = (attendance == SdTanfSecondaryAttendance.FULL_TIME) | (
            (attendance == SdTanfSecondaryAttendance.UNKNOWN)
            & person("is_full_time_student", year)
            & person("is_in_secondary_school", year)
        )
        return age < where(
            full_time_secondary, FULL_TIME_SECONDARY_AGE_LIMIT, NON_STUDENT_AGE_LIMIT
        )
