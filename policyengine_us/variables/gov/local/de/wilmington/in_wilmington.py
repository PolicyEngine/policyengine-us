from policyengine_us.model_api import *


class in_wilmington(Variable):
    value_type = bool
    entity = Household
    label = "Resident of Wilmington, Delaware"
    definition_period = YEAR

    def formula(household, period, parameters):
        state = household("state_code", period)
        place = np.asarray(household("place_fips", period)).astype(str)
        return (state == StateCode.DE) & (place == "77580")
