from policyengine_us.model_api import *


class me_tanf_countable_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine TANF countable real estate equity"
    documentation = (
        "The family's share of equity in real estate that it could sell, such as an "
        "idle lot. Leave out the home and property that is rented out, up for sale "
        "or out of the family's reach. Without an entry, no real estate counts, "
        "because household_other_real_estate_equity doesn't say which kind it is."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = YEAR
    default_value = -1
    reference = "https://legislature.maine.gov/statutes/22/title22sec3762.pdf#page=2"
    defined_for = StateCode.ME
