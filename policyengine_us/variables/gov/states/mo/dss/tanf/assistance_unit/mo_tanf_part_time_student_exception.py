from policyengine_us.model_api import *


class mo_tanf_part_time_student_exception(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF exception for a part-time secondary student"
    documentation = (
        "Whether an 18-year-old who attends secondary school at least half "
        "time also regularly works part time, is available for and "
        "actively seeks part-time work, or has a verified physical "
        "disability that prevents full-time school or part-time work."
    )
    definition_period = YEAR
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-015-00/"
    )
    defined_for = StateCode.MO
