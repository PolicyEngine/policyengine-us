from policyengine_us.model_api import *


class medicaid_ltss_monthly_age_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS monthly_age explicit input marker"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal month-scoped marker set to True when monthly_age was "
        "explicitly supplied for this person in this month, isolating "
        "per-person age inference in mixed-person batches."
    )
    reference = "https://www.ssa.gov/OP_Home/cfr20/416/416-1112.htm"

    def formula(person, period, parameters):
        return False
