from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction import (
    charitable_deduction_given_contribution_base,
)


class az_itemized_charitable_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arizona itemized charitable deduction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AZ
    reference = (
        "https://www.azleg.gov/ars/43/01042.htm",
        "https://azdor.gov/sites/default/files/document/FORMS_INDIVIDUAL_2025_140SCHAi.pdf#page=2",
    )

    def formula(tax_unit, period):
        federal_deduction = tax_unit("charitable_deduction", period)
        credit = tax_unit("az_charitable_contributions_credit_potential", period)
        return max_(federal_deduction - credit, 0)

    def formula_2025(tax_unit, period):
        credit = tax_unit("az_charitable_contributions_credit_for_payment_year", period)
        federal_reduction = tax_unit(
            "charitable_deduction_state_credit_reduction", period
        )
        federal_deduction = tax_unit("charitable_deduction", period)
        return max_(federal_deduction - max_(credit - federal_reduction, 0), 0)

    def formula_2026(tax_unit, period, parameters):
        credit = tax_unit("az_charitable_contributions_credit_for_payment_year", period)
        federal_reduction = tax_unit(
            "charitable_deduction_state_credit_reduction", period
        )
        federal_deduction = tax_unit("charitable_deduction", period)
        positive_agi = tax_unit("positive_agi", period)
        cash_gifts = add(
            tax_unit,
            period,
            [
                "resolved_charitable_cash_donations_50_pct",
                "resolved_charitable_cash_donations_non_50_pct",
            ],
        )
        arizona_from_gifts = charitable_deduction_given_contribution_base(
            tax_unit,
            period,
            parameters,
            positive_agi,
            cash_exclusion=credit,
            cash_exclusion_non_50_pct=tax_unit(
                "az_charitable_credit_exclusion_non_50_pct", period
            ),
        )
        federal_from_gifts = charitable_deduction_given_contribution_base(
            tax_unit,
            period,
            parameters,
            positive_agi,
            cash_exclusion=federal_reduction,
            cash_exclusion_non_50_pct=tax_unit(
                "charitable_deduction_state_credit_reduction_non_50_pct",
                period,
            ),
        )
        # Use the difference after ceilings and the floor when gifts are known.
        # With a federal total alone, subtract the remaining Arizona adjustment.
        adjustment = where(
            cash_gifts > 0,
            federal_from_gifts - arizona_from_gifts,
            max_(credit - federal_reduction, 0),
        )
        return max_(federal_deduction - adjustment, 0)
