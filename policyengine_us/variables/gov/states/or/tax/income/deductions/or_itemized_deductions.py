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
        # ORS 316.821 and the line 5 note: no income tax after a sales tax election.
        "https://www.oregon.gov/dor/forms/FormsPubs/schedule-or-a-inst_101-007-1_2025.pdf#page=3",
    )
    defined_for = StateCode.OR

    def formula(tax_unit, period):
        # A filer who deducts sales tax on the federal return enters zero on
        # Schedule OR-A line 5. The federal amount identifies that election
        # only when it exactly matches sales tax alone. A tie or a supplied
        # amount matching neither tax keeps local income tax.
        local_income_tax = tax_unit("local_income_tax", period)
        income_tax = tax_unit("state_withheld_income_tax", period) + local_income_tax
        sales_tax = add(tax_unit, period, ["state_sales_tax", "local_sales_tax"])
        federal_amount = tax_unit("state_and_local_sales_or_income_tax", period)
        sales_tax_elected = (federal_amount == sales_tax) & (
            federal_amount != income_tax
        )
        # Schedule OR-A excludes Oregon income tax and caps eligible local
        # income and property taxes together.
        property_taxes = tax_unit("capped_property_taxes", period)
        eligible_taxes = property_taxes + where(sales_tax_elected, 0, local_income_tax)
        allowed_taxes = min_(eligible_taxes, tax_unit("salt_cap", period))
        deductions = tax_unit("itemized_deductions_less_salt", period) + allowed_taxes
        allowed_share = tax_unit(
            "itemized_taxable_income_deductions_allowed_share", period
        )
        return deductions * allowed_share
