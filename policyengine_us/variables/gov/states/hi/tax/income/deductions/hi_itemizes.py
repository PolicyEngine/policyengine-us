from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction_for_non_itemizers import (
    non_itemizer_charitable_deduction,
)


class hi_itemizes(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Elects to itemize deductions on the Hawaii resident return"
    documentation = (
        "The requested election defaults to the method that yields the larger "
        "permitted deduction. Use hi_itemizes_effective for the result after "
        "applying mandatory itemization."
    )
    definition_period = YEAR
    defined_for = StateCode.HI
    reference = (
        "https://files.hawaii.gov/tax/forms/2025/n11ins.pdf#page=15",
        "https://files.hawaii.gov/tax/news/announce/ann26-06.pdf#page=2",
    )

    def formula(tax_unit, period, parameters):
        required = tax_unit("hi_required_to_itemize", period)
        eligible = tax_unit("hi_itemized_deductions_eligible", period)
        itemized = tax_unit("hi_itemized_deductions", period)
        standard = tax_unit("hi_standard_deduction", period)
        nonitemizer_charity = non_itemizer_charitable_deduction(
            tax_unit,
            period,
            parameters,
            "hi_agi",
            # HRS §235-2.3(b)(1) excludes IRC §25F(e).
            cash_variable="charitable_cash_donations_50_pct_after_state_credits",
        )
        return required | (eligible & (itemized > standard + nonitemizer_charity))
