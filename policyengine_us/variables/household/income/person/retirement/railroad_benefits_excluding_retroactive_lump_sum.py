from policyengine_us.model_api import *


class railroad_benefits_excluding_retroactive_lump_sum(Variable):
    value_type = float
    entity = Person
    label = "Railroad Retirement benefits excluding retroactive and other lump sums"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Railroad benefits after deducting railroad_benefits_retroactive_lump_sum "
        "and railroad_benefits_nonretroactive_lump_sum."
    )

    def formula(person, period, parameters):
        gross = person("railroad_benefits", period)
        retroactive = person("railroad_benefits_retroactive_lump_sum", period)
        nonretroactive = person("railroad_benefits_nonretroactive_lump_sum", period)
        return max_(gross - max_(retroactive, 0) - max_(nonretroactive, 0), 0)
