from policyengine_us.model_api import *


class ny_net_operating_loss_addition(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York federal net operating loss addition"
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.NY
    reference = (
        "https://www.tax.ny.gov/forms/html-instructions/2025/it/it225i-2025.htm",
        "https://www.tax.ny.gov/forms/html-instructions/2026/it/it225i-2026.htm",
    )

    def formula(tax_unit, period, parameters):
        deduction = tax_unit("net_operating_loss_deduction", period)
        if not deduction.any():
            return deduction
        limit = tax_unit("taxable_income_before_net_operating_loss_deduction", period)
        return round_(max_(0, deduction - limit), 2)
