from policyengine_us.model_api import *


class or_itemized_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "OR itemized deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.oregonlegislature.gov/bills_laws/ors/ors316.html",  # 316.695 (1)(d)
        "https://www.oregon.gov/dor/forms/FormsPubs/schedule-or-a_101-007_2025.pdf#page=1",  # Lines 5 to 9
    )
    defined_for = StateCode.OR

    def formula(tax_unit, period):
        # Schedule OR-A excludes Oregon income tax and caps eligible local
        # income and property taxes together.
        eligible_taxes = add(
            tax_unit, period, ["capped_property_taxes", "local_income_tax"]
        )
        allowed_taxes = min_(eligible_taxes, tax_unit("salt_cap", period))
        deductions = tax_unit("itemized_deductions_less_salt", period) + allowed_taxes
        allowed_share = tax_unit(
            "itemized_taxable_income_deductions_allowed_share", period
        )
        return deductions * allowed_share
