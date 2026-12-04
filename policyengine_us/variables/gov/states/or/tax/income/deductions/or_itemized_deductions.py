from policyengine_us.model_api import *
from policyengine_us.tools.schedule_a_line_5a import sales_tax_elected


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
        # Schedule OR-A line 5. For an unreported election, the federal
        # amount identifies sales tax only when it matches sales tax alone.
        local_income_tax = tax_unit("local_income_tax", period)
        income_tax = tax_unit("state_withheld_income_tax", period) + local_income_tax
        sales_tax = add(tax_unit, period, ["state_sales_tax", "local_sales_tax"])
        federal_amount = tax_unit("state_and_local_sales_or_income_tax", period)
        deducts_sales_tax = sales_tax_elected(
            tax_unit,
            period,
            (federal_amount == sales_tax) & (federal_amount != income_tax),
        )
        # Schedule OR-A excludes Oregon income tax and caps eligible local
        # income and property taxes together.
        property_taxes = tax_unit("capped_property_taxes", period)
        eligible_taxes = property_taxes + where(deducts_sales_tax, 0, local_income_tax)
        allowed_taxes = min_(eligible_taxes, tax_unit("salt_cap", period))
        deductions = tax_unit("itemized_deductions_less_salt", period) + allowed_taxes
        allowed_share = tax_unit(
            "itemized_taxable_income_deductions_allowed_share", period
        )
        return deductions * allowed_share
