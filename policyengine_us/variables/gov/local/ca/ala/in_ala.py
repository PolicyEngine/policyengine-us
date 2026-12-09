from policyengine_us.model_api import *


class in_ala(Variable):
    value_type = bool
    entity = Household
    definition_period = YEAR
    label = "Is in Alameda County"

    def formula(household, period, parameters):
        return household("county_str", period) == "ALAMEDA_COUNTY_CA"
