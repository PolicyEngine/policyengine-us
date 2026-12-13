from policyengine_us.model_api import *


class mo_tanf_half_time_student_has_verified_disability_barrier(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF half-time student has a verified disability barrier"
    documentation = (
        "Whether a verified physical disability prevents the child from "
        "attending school full time or working part time."
    )
    definition_period = YEAR
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-015-00/"
    )
    defined_for = StateCode.MO
