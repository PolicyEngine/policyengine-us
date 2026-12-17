from policyengine_us.model_api import *


class az_charitable_credit_exclusion_non_50_pct(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arizona credited cash gifts to non-50%-limit organizations"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AZ
    reference = "https://www.azleg.gov/ars/43/01042.htm"
    documentation = (
        "Enter the portion of the Arizona charitable credit exclusion attributable "
        "to gifts paid this year to organizations outside the 50%-limit category. "
        "It defaults to zero, which applies the exclusion to 50%-limit cash "
        "gifts first."
    )

    def formula(tax_unit, period):
        # A formula, unlike a plain input, keeps one year's entry from
        # carrying into later years.
        return 0
