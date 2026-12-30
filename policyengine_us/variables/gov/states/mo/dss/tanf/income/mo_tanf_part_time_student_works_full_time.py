from policyengine_us.model_api import *


class mo_tanf_part_time_student_works_full_time(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF part-time student is employed full time"
    documentation = (
        "Whether a child who attends school part time is employed full "
        "time as Missouri defines it. That child's earnings count. DSS "
        "Manual 0210.015.35.10 has the definition, which the model does "
        "not work out from hours."
    )
    definition_period = YEAR
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-35-10/"
    )
    defined_for = StateCode.MO
