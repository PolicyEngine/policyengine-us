from policyengine_us.model_api import *


class mo_tanf_attends_secondary_school_at_least_half_time(Variable):
    value_type = bool
    entity = Person
    label = "Attends secondary school at least half time for Missouri TANF"
    documentation = (
        "Whether the child attends a qualifying secondary program at least "
        "half time. Include official school or training program vacations."
    )
    definition_period = YEAR
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-015-00/"
    )
    defined_for = StateCode.MO
