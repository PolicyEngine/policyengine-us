from policyengine_us.model_api import *


class co_tanf_full_time_secondary_student(Variable):
    value_type = bool
    entity = Person
    label = "Colorado Works full-time secondary student"
    definition_period = YEAR
    defined_for = StateCode.CO
    reference = "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=6"

    def formula(person, period, parameters):
        secondary = person("is_in_secondary_school", period)
        attendance = person("co_tanf_secondary_attendance", period)
        status = attendance.possible_values
        # The general flag can come entirely from full-time college attendance.
        inferred = person("is_full_time_student", period) & ~person(
            "is_full_time_college_student", period
        )
        full_time = (attendance == status.FULL_TIME) | (
            (attendance == status.UNKNOWN) & inferred
        )
        return secondary & full_time
