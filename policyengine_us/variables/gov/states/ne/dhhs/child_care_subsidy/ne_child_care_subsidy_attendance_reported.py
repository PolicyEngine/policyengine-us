from policyengine_us.model_api import *


class ne_child_care_subsidy_attendance_reported(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Attendance days reported for Nebraska Child Care Subsidy"
