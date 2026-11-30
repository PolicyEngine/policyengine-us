from policyengine_us.model_api import *


class census_group_income_recipient(Variable):
    value_type = bool
    entity = Person
    label = "Reported recipient of Census money income paid to a group"
    definition_period = YEAR
    documentation = (
        "Whether this person reports the money income paid to their group. "
        "Use this when the modeled group payments have a known common "
        "recipient. If a paying group has more than one person marked, "
        "its oldest marked member receives the group payments."
    )
