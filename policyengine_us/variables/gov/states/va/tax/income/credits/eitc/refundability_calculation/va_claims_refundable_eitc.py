from policyengine_us.model_api import *


class va_claims_refundable_eitc(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Filer claims refundable Virginia EITC"
    documentation = "Whether the filer claims the refundable over the non-refundable Virginia Earned Income Tax Credit."
    definition_period = YEAR
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-339.8/",
        # Line 17 offers the EITC only as the refundable credit on line 16b.
        "https://www.tax.virginia.gov/sites/default/files/taxforms/individual-income-tax/2025/schedule-adj-2025.pdf#page=2",
        "https://www.tax.virginia.gov/sites/default/files/taxforms/individual-income-tax/2026/schedule-adj-2026.pdf#page=2",
    )
    defined_for = StateCode.VA

    def formula(tax_unit, period, parameters):
        refundable_credit = tax_unit("va_refundable_eitc_if_claimed", period)
        tax_if_refundable = tax_unit(
            "va_income_tax_if_claiming_refundable_eitc", period
        )
        tax_if_non_refundable = tax_unit(
            "va_income_tax_if_claiming_non_refundable_eitc", period
        )
        # Both credits match 20% of the federal EITC from 2025, so many filers
        # owe the same tax either way. They claim the refundable credit, the
        # only EITC on the form. Taxes less than a cent apart count as the
        # same, so rounding doesn't decide.
        return (refundable_credit > 0) & (
            tax_if_refundable < tax_if_non_refundable + 0.01
        )
