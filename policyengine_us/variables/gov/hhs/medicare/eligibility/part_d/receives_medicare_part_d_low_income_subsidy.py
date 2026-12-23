from policyengine_us.model_api import *


class receives_medicare_part_d_low_income_subsidy(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Reported Medicare Part D Low Income Subsidy (Extra Help) receipt"
    documentation = (
        "Whether the person is certified for Medicare Part D Extra Help in "
        "this month. This is reported participation, not modeled financial "
        "eligibility or ordinary Part D enrollment."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/xhtml/CFR-2025-title42-vol3-part423-subpartP.html",
        "https://www.medicare.gov/basics/costs/help/drug-costs",
    )
