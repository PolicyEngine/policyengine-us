from policyengine_us.model_api import *


class in_yonkers(Variable):
    value_type = bool
    entity = Household
    label = "Resident of Yonkers, New York"
    definition_period = YEAR

    def formula(household, period, parameters):
        state = household("state_code", period)
        place = np.asarray(household("place_fips", period)).astype(str)
        return (state == StateCode.NY) & (place == "84000")
