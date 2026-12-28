from policyengine_us.model_api import *


class unused_aca_ptc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Unused ACA premium tax credit for Marketplace months"
    documentation = (
        "Credit for Marketplace months remaining after the selected plan cap."
    )
    unit = USD
    definition_period = YEAR

    def formula(tax_unit, period, parameters):
        return max_(
            0,
            tax_unit("aca_ptc", period)
            * tax_unit("marketplace_share_of_year_outside_family_medicaid", period)
            - tax_unit("used_aca_ptc", period),
        )
