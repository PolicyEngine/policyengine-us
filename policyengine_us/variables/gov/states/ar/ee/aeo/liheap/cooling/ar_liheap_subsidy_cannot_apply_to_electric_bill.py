from policyengine_us.model_api import *


class ar_liheap_subsidy_cannot_apply_to_electric_bill(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.AR
    label = "Arkansas LIHEAP subsidy cannot be applied to the electric bill"
    documentation = (
        "The utility allowance or stipend cannot be used toward the household's "
        "electric bill, even if it covers total utility expenses."
    )
    reference = (
        # FFY 2026 and 2025 manuals, section 4.8.2.
        "https://liheapch.acf.gov/docs/2026/manuals/AR_Manual_2026.pdf#page=55",
        "https://liheapch.acf.gov/docs/2025/manuals/AR_Manual_2025.pdf#page=63",
    )
