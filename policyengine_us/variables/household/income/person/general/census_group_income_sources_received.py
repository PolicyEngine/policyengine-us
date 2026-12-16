from policyengine_us.model_api import *


class census_group_income_sources_received(Variable):
    value_type = str
    entity = Person
    label = "Census money income sources received from paying groups"
    definition_period = YEAR
    documentation = (
        "Comma-separated model variable names for group payments this person "
        "was reported to receive. Each named payment is attributed to its "
        "reported recipient within the paying group. The oldest marked member "
        "receives the payment if more than one member names the same source."
    )
