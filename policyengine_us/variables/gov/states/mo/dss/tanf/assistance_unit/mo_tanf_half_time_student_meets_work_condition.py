from policyengine_us.model_api import *


class mo_tanf_half_time_student_meets_work_condition(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF half-time student meets the work condition"
    documentation = (
        "Whether the child regularly works part time or is available for "
        "and actively seeking part-time employment."
    )
    definition_period = YEAR
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-015-00/"
    )
    defined_for = StateCode.MO
