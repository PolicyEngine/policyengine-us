from policyengine_us.model_api import *


class co_collegeinvest_contributions_over_limit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado CollegeInvest contributions above per-beneficiary limits"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.CO
    reference = "https://content.leg.colorado.gov/sites/default/files/images/olls/crs2024-title-39.pdf#page=392"
    documentation = (
        "Add the amounts above the annual limit for each beneficiary. "
        "For example, a single filer who pays $52,300 for one beneficiary "
        "and $100 for another in 2026 enters $26,100 ($52,300 minus the "
        "$26,200 limit). Combine both spouses' payments for each beneficiary "
        "on a joint return."
    )
