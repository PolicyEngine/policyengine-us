from policyengine_us.model_api import *


class ia_fip_ssi_exclusion_not_in_effect(Variable):
    value_type = bool
    entity = Person
    label = "SSI does not exclude this person from Iowa FIP in this month"
    definition_period = MONTH
    reference = "https://hhs.iowa.gov/media/3968/download#page=49"
    documentation = (
        "Set to true when the person's only SSI is a retroactive payment with "
        "no ongoing award, or in the month of the first ongoing payment to a "
        "current FIP recipient, whom Iowa removes the following month. Supply it for every month, "
        "because an unsupplied later month repeats the last value."
    )
