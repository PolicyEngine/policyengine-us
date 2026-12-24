from policyengine_us.model_api import *


class childcare_attending_days_per_month(Variable):
    value_type = float
    entity = Person
    label = "Childcare attending days per month"
    definition_period = YEAR
    # Keep omitted days numerically zero but distinct from a reported zero.
    default_value = -0.0
    unit = "days"
    documentation = (
        "Days left out are stored as -0.0, which equals zero in arithmetic. "
        "Nebraska's child care subsidy pays nothing for a child reported at 0 "
        "days, and it doesn't limit the bill when the days are left out."
    )
