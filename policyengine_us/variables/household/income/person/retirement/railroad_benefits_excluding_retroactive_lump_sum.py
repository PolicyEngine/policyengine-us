from policyengine_us.model_api import *
from policyengine_us.tools.railroad_benefits import (
    railroad_benefits_after_one_time_exclusions,
)


class railroad_benefits_excluding_retroactive_lump_sum(Variable):
    value_type = float
    entity = Person
    label = "Railroad Retirement benefits excluding retroactive and other lump sums"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Railroad benefits after deducting railroad_benefits_retroactive_lump_sum "
        "and railroad_benefits_nonretroactive_lump_sum. Project only the recurring "
        "share when gross benefits are inferred from an earlier year. Enter the "
        "gross amount and the lump sums, and let the formula set this amount."
    )

    def formula(person, period, parameters):
        return railroad_benefits_after_one_time_exclusions(
            person,
            period,
            "railroad_benefits_retroactive_lump_sum",
            "railroad_benefits_nonretroactive_lump_sum",
        )
