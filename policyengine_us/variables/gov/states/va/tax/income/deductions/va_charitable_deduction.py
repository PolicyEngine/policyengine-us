from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction import (
    charitable_deduction_given_contribution_base,
)


class va_charitable_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia itemized deduction for gifts to charity"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VA
    reference = "https://www.tax.virginia.gov/sites/default/files/taxforms/individual-income-tax/2025/schedule-2025.pdf#page=2"

    documentation = (
        "Recomputes the deduction when the gift categories are available. Supply "
        "Virginia Schedule A line 14 directly if only a filed federal total is "
        "available and it needs adjustment."
    )

    def formula(tax_unit, period, parameters):
        federal_deduction = tax_unit("charitable_deduction", period)
        federal_agi = tax_unit("positive_agi", period)
        conformity_agi = max_(tax_unit("va_conformity_agi", period), 0)
        federal_calculated = charitable_deduction_given_contribution_base(
            tax_unit, period, parameters, federal_agi
        )
        cash_carryover = max_(0, tax_unit("va_charitable_cash_carryover", period))
        conservation = max_(
            0, tax_unit("va_qualified_conservation_contributions", period)
        )
        farmer_conservation = max_(
            0, tax_unit("va_qualified_farmer_conservation_contributions", period)
        )
        va_calculated = charitable_deduction_given_contribution_base(
            tax_unit,
            period,
            parameters,
            conformity_agi,
            cash_50_carryover=cash_carryover,
            qualified_conservation_contributions=(conservation, farmer_conservation),
        )

        # An unexplained filed total can include amounts in a different limit
        # category. Recompute when the ordinary gifts explain the total or the
        # caller supplies the separately limited amounts.
        matches_federal = np.isclose(
            federal_deduction, federal_calculated, rtol=0, atol=0.01
        )
        has_details = (cash_carryover + conservation + farmer_conservation) > 0
        return where(
            matches_federal | has_details, va_calculated, max_(0, federal_deduction)
        )
