from policyengine_us.model_api import *


class railroad_benefits_excluding_prior_lump_sums(Variable):
    value_type = float
    entity = Person
    label = "Railroad Retirement benefits excluding lump sums of earlier years"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Railroad benefits, with retroactive and other lump sums only in the year "
        "entered. When gross benefits are projected from an earlier year, only "
        "their recurring share carries over. Programs that count lump sums read "
        "this amount."
    )

    def formula(person, period, parameters):
        recurring = person("railroad_benefits_excluding_retroactive_lump_sum", period)
        lump_sums = max_(
            person("railroad_benefits_retroactive_lump_sum", period), 0
        ) + max_(person("railroad_benefits_nonretroactive_lump_sum", period), 0)
        return min_(person("railroad_benefits", period), recurring + lump_sums)
