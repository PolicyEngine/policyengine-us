from policyengine_us.model_api import *


class pa_ccw_daily_add_on(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.PA
    default_value = -0.0
    label = "Daily amount that Pennsylvania Child Care Works adds to the base maximum for this child"
    reference = "https://www.pa.gov/content/dam/copapwp-pagov/en/dhs/documents/services/children/documents/2025-2027-ocdel-ccdf-state-plan.pdf#page=63"
    documentation = (
        "Enter the extra dollars per day for Keystone STAR 2, 3 or 4, "
        "the 25 percent increase for evening or weekend care, or the "
        "increase in the daily maximum for a second provider on the same "
        "day. Enter 0 for no add-on. Leave blank if unknown."
    )
