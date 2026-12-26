from policyengine_us.model_api import *


class mo_tanf_attends_secondary_school_part_time(Variable):
    value_type = bool
    entity = Person
    label = "Attends secondary school less than full time for Missouri TANF"
    documentation = (
        "Whether a secondary student attends less than full time. Without "
        "this input, attendance in secondary school counts as full time. "
        "Full-time college attendance does not make secondary attendance "
        "full time."
    )
    definition_period = YEAR
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-015-00/"
    )
    defined_for = StateCode.MO
