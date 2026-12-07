from policyengine_us.model_api import *


class zip_code(Variable):
    value_type = str
    entity = Household
    label = "ZIP code"
    definition_period = YEAR
    default_value = ""

    def formula(household, period, parameters):
        from policyengine_us.tools.geography.block_resolver import (
            carry_preserved_zip_codes,
        )

        zcta = household("zcta", period)
        return carry_preserved_zip_codes(
            household.simulation,
            period,
            household("block_geoid", period),
            zcta,
        )
