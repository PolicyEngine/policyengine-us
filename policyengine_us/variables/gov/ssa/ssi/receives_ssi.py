from policyengine_us.model_api import *


class receives_ssi(Variable):
    value_type = bool
    entity = Person
    label = "Reported to receive SSI"
    definition_period = MONTH
    documentation = (
        "A monthly report carries forward until updated. Report false when "
        "the status ends. In multi-person simulations, enter every month for "
        "everyone. If one person reports a month, a missing entry for another "
        "person in that month is treated as false."
    )
