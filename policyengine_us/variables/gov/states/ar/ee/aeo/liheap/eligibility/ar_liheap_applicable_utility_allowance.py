from policyengine_us.model_api import *


class ar_liheap_applicable_utility_allowance(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Arkansas LIHEAP applicable utility allowance"
    documentation = (
        "Annual allowance available to this unit for its reported energy bills. "
        "Exclude amounts restricted to other utilities. A HUD allowance alone "
        "does not establish applicability under section 4.8.2."
    )
    defined_for = StateCode.AR
    reference = "https://liheapch.acf.gov/docs/2026/manuals/AR_Manual_2026.pdf#page=55"
