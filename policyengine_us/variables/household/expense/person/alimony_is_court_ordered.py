from policyengine_us.model_api import *


class alimony_is_court_ordered(Variable):
    value_type = bool
    entity = Person
    label = "Alimony paid under a court order"
    documentation = (
        "Leave true (the default) for alimony required by a decree or another "
        "court order. Enter false for payments based only on a written agreement."
    )
    definition_period = YEAR
    default_value = True
