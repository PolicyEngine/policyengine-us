from policyengine_us.model_api import *


class ssi_receives_food_from_others(Variable):
    value_type = bool
    entity = Person
    label = "Receives food from others for SSI ISM purposes"
    documentation = (
        "Whether others give this person food, or pay for it, in the month. "
        "Food received since September 30, 2024 doesn't count. "
        "For someone who already got SSI last year, enter last November and "
        "December too: January and February count them (see "
        "ssi_in_kind_support_month)."
    )
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.420",
        "https://www.ecfr.gov/current/title-20/section-416.1130",
        "https://www.federalregister.gov/documents/2024/03/27/2024-06464/omitting-food-from-in-kind-support-and-maintenance-calculations",
    )
