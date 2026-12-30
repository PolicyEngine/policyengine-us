from policyengine_us.model_api import *


class has_co_omnisalud_place(Variable):
    value_type = bool
    entity = Person
    label = "Has a place in Colorado OmniSalud's SilverEnhanced Savings"
    documentation = (
        "Colorado gives this aid to people who had it the year before and draws "
        "lots for the other places. The model assumes a place. Enter false for "
        "somebody who applied and wasn't drawn, or who didn't apply."
    )
    definition_period = YEAR
    default_value = True
    reference = "https://connectforhealthco.com/new-customers/omnisalud/"
