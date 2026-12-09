from policyengine_us.model_api import *


class in_denver(Variable):
    value_type = bool
    entity = Household
    definition_period = YEAR
    label = "Is in Denver County"

    def formula(household, period, parameters):
        return household("county_str", period) == "DENVER_COUNTY_CO"
