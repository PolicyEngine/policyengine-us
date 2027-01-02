from policyengine_us.model_api import *


class managed_rental_income(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Net rent from managed properties"
    documentation = (
        "Part of rental_income covered by rental_management_hours_per_week. "
        "Omit when the hours apply to all rent. Enter zero if none qualifies "
        "or if the managed properties make a loss."
    )
    default_value = -1
    unit = USD
    reference = "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)(ii)"
