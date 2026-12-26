from policyengine_us.model_api import *


class ar_liheap_subsidy_cannot_apply_to_heating_bill(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.AR
    label = "Arkansas LIHEAP subsidy cannot be applied to the heating bill"
    documentation = (
        "The utility allowance or stipend cannot pay the bill receiving the "
        "winter grant. This is the requested, separately billed secondary "
        "fuel when eligible, otherwise the primary heating fuel. The restriction "
        "also applies to cooling only when that bill is for electricity."
    )
    reference = (
        # FFY 2026 and 2025 manuals, section 4.8.2.
        "https://liheapch.acf.gov/docs/2026/manuals/AR_Manual_2026.pdf#page=55",
        "https://liheapch.acf.gov/docs/2025/manuals/AR_Manual_2025.pdf#page=63",
    )
