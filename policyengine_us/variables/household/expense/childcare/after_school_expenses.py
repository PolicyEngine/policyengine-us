from policyengine_us.model_api import *


class after_school_expenses(Variable):
    value_type = float
    entity = Person
    label = "After school childcare expenses"
    definition_period = YEAR
    uprating = "gov.bls.cpi.cpi_u_less_food_and_energy"
    unit = USD
    documentation = (
        "Separately billed after-school care, before subsidies. If you supply "
        "childcare_expenses as a unit's total out-of-pocket payment, include "
        "after-school care in that amount and leave this at zero. For SPM "
        "expenses, a unit with a nonzero after-school bill nets subsidies "
        "against its gross regular and after-school bills instead of a "
        "supplied childcare_expenses."
    )
