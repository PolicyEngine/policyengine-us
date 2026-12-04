from policyengine_us.model_api import *


class va_capped_state_and_local_sales_or_income_tax(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Capped state and local sales or income tax for Virginia itemized deductions purposes"
    unit = USD
    reference = (
        # 2024 Schedule A instructions, PDF pages 1-2.
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2024-schedule-a-instructions.pdf#page=1",
        # 2024 Limited Itemized Deduction Worksheet.
        "https://www.tax.virginia.gov/sites/default/files/taxforms/individual-income-tax/2024/schedule-2024.pdf#page=2",
        # 2025 Schedule A instructions, PDF pages 1-2.
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2025-sch-a-instructions.pdf#page=1",
        # 2025 Limited Itemized Deduction Worksheet.
        "https://www.tax.virginia.gov/sites/default/files/taxforms/individual-income-tax/2025/schedule-2025.pdf#page=2",
    )

    def formula(tax_unit, period, parameters):
        uncapped_state_and_local_tax = tax_unit(
            "state_and_local_sales_or_income_tax", period
        )
        p_salt = parameters(period).gov.irs.deductions.itemized.salt_and_real_estate
        filing_status = tax_unit("filing_status", period)
        real_estate_tax = add(tax_unit, period, ["real_estate_taxes"])
        state_and_local_tax_cap = p_salt.cap[filing_status]
        cap_reduced_by_real_estate_tax = max_(
            state_and_local_tax_cap - real_estate_tax, 0
        )
        return min_(uncapped_state_and_local_tax, cap_reduced_by_real_estate_tax)

    def formula_2024(tax_unit, period, parameters):
        # Virginia caps line 5a separately from lines 5b and 5c.
        taxes_paid = max_(tax_unit("state_and_local_sales_or_income_tax", period), 0)
        return min_(taxes_paid, tax_unit("salt_cap", period))
