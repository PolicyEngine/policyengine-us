from policyengine_us.model_api import *


class household_vehicles_owned(Variable):
    value_type = int
    entity = Household
    label = "Vehicles owned"
    documentation = (
        "Number of vehicles the household owns. Enter it again for every year "
        "in which you enter a new vehicle value, loan or equity. Without it, "
        "programs may treat the total as one vehicle."
    )
    definition_period = YEAR
