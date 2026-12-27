from policyengine_us.model_api import *


class ok_tanf_owns_household_vehicle(Variable):
    value_type = bool
    entity = Person
    label = "Owner of the household's sole vehicle for Oklahoma TANF"
    documentation = (
        "When only children are outside the case, identify the sole owner "
        "of the household's one vehicle. For shared ownership or several "
        "vehicles, enter ok_tanf_countable_vehicle_equity for each case."
    )
    definition_period = MONTH
    defined_for = StateCode.OK
