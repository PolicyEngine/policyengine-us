from policyengine_us.model_api import *


class medicaid_ltss_medically_needy_expenses_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Explicit input marker for Medicaid LTSS medically needy expenses"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal marker set True for persons and months where "
        "medicaid_ltss_medically_needy_expenses was explicitly supplied so "
        "states whose spenddown rules disallow silent carry-forward of "
        "one-time medical expenses (VA, PA) zero out unspecified months "
        "without altering Washington's recurring-expense carry-forward."
    )

    def formula(person, period, parameters):
        return False
