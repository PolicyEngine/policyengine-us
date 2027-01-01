from policyengine_us.model_api import *


class nc_net_operating_loss_carryforward(Variable):
    value_type = float
    entity = Person
    label = "North Carolina net operating loss carried into the year"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NC
    reference = "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_105/GS_105-153.5A.html"
    documentation = (
        "Enter the head's or spouse's positive North Carolina balance, which "
        "may differ from the federal loss. Exclude expired losses (15 years). "
        "Include eligible unused federal losses from before 2022 and, from "
        "2026, earlier excess business losses. No next-year balance is calculated."
    )
