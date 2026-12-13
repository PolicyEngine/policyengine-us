from policyengine_us.model_api import *


class medicaid_ltss_cost_of_care_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Explicit input marker for Medicaid LTSS monthly cost of care"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal marker set True for persons and months where "
        "medicaid_ltss_cost_of_care was explicitly supplied (directly or via "
        "an annual period), allowing one-month calendar-month spenddown "
        "states (MI under BEM 545, WI under MEH 27.6, RI under "
        "210-RICR-50-00-2 § 2.5(B)(4)) to isolate each month's care cost "
        "without carrying a prior month's cost or precision residual forward, "
        "while preserving multi-month carry-forward in WA, VA, and PA."
    )

    def formula(person, period, parameters):
        return False
