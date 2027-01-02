from policyengine_us.model_api import *


class managed_rental_income(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Net rent from managed properties"
    documentation = (
        "Part of rental_income covered by rental_management_hours_per_week. "
        "Omit when the hours apply to all rent and any prior answer covered "
        "all rent. After a loss, zero or partial profit, enter this year's "
        "managed amount even if all rent now qualifies. Enter zero if none qualifies. "
        "A reported loss counts as zero profit. Prior-year flat arrays without "
        "person records use -1 for a blank. Use individual records to carry "
        "an actual $1 loss forward."
    )
    default_value = -1
    unit = USD
    reference = "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)(ii)"
