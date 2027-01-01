from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.geographic.county.county_str import (
    entered_county_str,
)


class in_denver(Variable):
    value_type = bool
    entity = Household
    definition_period = YEAR
    label = "Is in Denver County"
    reference = "https://denvergov.org/files/assets/public/v/1/housing-stability/documents/property-tax-relief-program-guidelines-2026.pdf#page=2"

    # Denver's property tax relief is modeled from 2023.
    def formula_2023(household, period, parameters):
        # Denver is both a city and a county.
        return entered_county_str(household, period) == "DENVER_COUNTY_CO"
