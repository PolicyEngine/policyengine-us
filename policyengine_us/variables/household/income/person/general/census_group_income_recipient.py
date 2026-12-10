from policyengine_us.model_api import *


class census_group_income_recipient(Variable):
    value_type = bool
    entity = Person
    label = "Reported recipient of Census money income paid to a group"
    definition_period = YEAR
    documentation = (
        "Whether this person was reported to receive the payments to their "
        "group. Use this when the modeled payments have a known common "
        "recipient. If more than one person is marked, the oldest marked "
        "member receives any payment without a source-specific recipient, "
        "except a group total the model sums from amounts it computes for "
        "each person, such as an SSI state supplement, which goes to members "
        "in proportion to those amounts when any is positive."
    )
