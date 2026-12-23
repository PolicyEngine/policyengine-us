from policyengine_us.model_api import *


class ny_charitable_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York charitable deduction before income-based reductions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/615",
        "https://www.nysenate.gov/legislation/bills/2025/S9009/amendment/C",
    )

    def formula(tax_unit, period, parameters):
        return tax_unit("charitable_deduction", period)

    def formula_2026(tax_unit, period, parameters):
        return add(
            tax_unit,
            period,
            ["charitable_deduction", "ny_state_only_charitable_deduction"],
        )
