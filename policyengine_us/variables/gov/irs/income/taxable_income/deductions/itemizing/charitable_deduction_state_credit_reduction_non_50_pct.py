from policyengine_us.model_api import *


class charitable_deduction_state_credit_reduction_non_50_pct(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal credit-related cash reduction for non-50%-limit organizations"
    unit = USD
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partVI-sec170.htm"
    documentation = (
        "Enter the portion of the federal charitable cash reduction attributable "
        "to gifts to organizations outside the 50%-limit category."
    )

    def formula(tax_unit, period):
        return 0
