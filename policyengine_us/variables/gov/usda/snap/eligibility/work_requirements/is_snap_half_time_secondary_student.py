from policyengine_us.model_api import *


class is_snap_half_time_secondary_student(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Secondary pupil attending at least half time but below full time for SNAP"
    documentation = (
        "Secondary attendance defaults to full time through is_full_time_student. "
        "For part-time pupils set is_full_time_student to false and enter true "
        "here only for attendance of at least half time. This entry has no "
        "effect without is_in_secondary_school."
    )
    reference = "https://uscode.house.gov/us/usc/t7/s2015/#d-2-C"
