from policyengine_us.model_api import *


class current_pregnancy_month(Variable):
    value_type = int
    entity = Person
    label = "Current pregnancy month"
    documentation = (
        "Month of the pregnancy, from 1. WIC reads this in every state. "
        "WIC counts forward from a repeated "
        "entry through month nine. Enter 0 in the first month after an "
        "earlier end. A 0 holds until the next entry, so enter the months "
        "of a later pregnancy too."
    )
    definition_period = MONTH
