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

    def formula_2026(tax_unit, period, parameters):
        credit = tax_unit("az_charitable_contributions_credit_for_payment_year", period)
        federal_exclusion = tax_unit(
            "az_prior_year_charitable_credit_federal_reduction", period
        )
        federal_deduction = tax_unit("charitable_deduction", period)
        positive_agi = tax_unit("positive_agi", period)
        # The Arizona and federal deductions agree when their exclusions match.
        arizona_deduction = charitable_deduction_given_contribution_base(
            tax_unit, period, parameters, positive_agi, cash_exclusion=credit
        )
        return where(credit == federal_exclusion, federal_deduction, arizona_deduction)
