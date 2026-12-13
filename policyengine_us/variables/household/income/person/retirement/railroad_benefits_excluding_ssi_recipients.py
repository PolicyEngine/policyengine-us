from policyengine_us.model_api import *


class railroad_benefits_excluding_ssi_recipients(Variable):
    value_type = float
    entity = Person
    label = "Recurring railroad benefits of a person who doesn't receive SSI"
    unit = USD
    definition_period = MONTH
    documentation = (
        "railroad_benefits_excluding_retroactive_lump_sum for a person who doesn't "
        "receive SSI, and $0 for an SSI recipient. Programs that exempt all of an SSI "
        "recipient's income read this amount."
    )

    def formula(person, period, parameters):
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        railroad = person("railroad_benefits_excluding_retroactive_lump_sum", period)
        return where(receives_ssi, 0, railroad)
