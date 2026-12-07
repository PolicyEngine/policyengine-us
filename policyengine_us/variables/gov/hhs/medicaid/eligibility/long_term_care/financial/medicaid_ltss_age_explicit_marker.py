from policyengine_us.model_api import *


class medicaid_ltss_age_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS annual age explicit input marker"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Internal year-scoped marker set to True when age was explicitly "
        "supplied for this person in this year, isolating per-person age "
        "presence detection in mixed-person batches."
    )
    reference = "https://www.ssa.gov/OP_Home/cfr20/416/416-1112.htm"

    def formula(person, period, parameters):
        return False
