from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction import (
    charitable_deduction_given_contribution_base,
)


class az_charitable_deduction_excluding_credited_gifts(Variable):
    value_type = float
    entity = TaxUnit
    label = "Charitable deduction excluding gifts claimed for Arizona credits"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AZ
    documentation = (
        "Recomputes the federal charitable deduction without the gifts paid this "
        "year that earn an Arizona qualifying charity or foster care credit, "
        "removing them before the federal ceilings and floor."
    )
    reference = (
        "https://www.azleg.gov/ars/43/01042.htm",
        "https://www.azleg.gov/ars/43/01088.htm",
    )

    def formula(tax_unit, period, parameters):
        federal_deduction = tax_unit("charitable_deduction", period)
        credit = tax_unit("az_charitable_contributions_credit_for_payment_year", period)
        positive_agi = tax_unit("positive_agi", period)
        cash_gifts = add(
            tax_unit,
            period,
            [
                "resolved_charitable_cash_donations_50_pct",
                "resolved_charitable_cash_donations_non_50_pct",
            ],
        )
        with_credited_gifts = charitable_deduction_given_contribution_base(
            tax_unit, period, parameters, positive_agi
        )
        without_credited_gifts = charitable_deduction_given_contribution_base(
            tax_unit,
            period,
            parameters,
            positive_agi,
            cash_exclusion=credit,
            cash_exclusion_non_50_pct=tax_unit(
                "az_charitable_credit_exclusion_non_50_pct", period
            ),
        )
        # Exclude credited gifts from the reported cash gifts. Any credit above
        # those gifts, as when only the federal deduction is supplied, comes off
        # the deduction directly.
        adjustment = (with_credited_gifts - without_credited_gifts) + max_(
            credit - cash_gifts, 0
        )
        return max_(federal_deduction - adjustment, 0)
