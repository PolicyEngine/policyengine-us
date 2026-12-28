from policyengine_us.model_api import *


class current_pregnancy_month(Variable):
    value_type = int
    entity = Person
    label = "Current pregnancy month"
    documentation = (
        "Month of the pregnancy, from 1. WIC reads this in every state. "
        "An entry carries forward unchanged to "
        "every later month without an entry. So if you enter it for one month, "
        "enter it for the others too, with 0 after the birth."
    )
    definition_period = MONTH
