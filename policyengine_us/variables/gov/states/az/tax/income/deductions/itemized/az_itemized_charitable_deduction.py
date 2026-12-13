from policyengine_us.model_api import *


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

    # A.R.S. 43-1042(C) allows no deduction for gifts claimed for an Arizona
    # credit. The 2025 Schedule A subtracts them from the federal deduction
    # after the ceilings (line 6). The model's federal deduction includes
    # credited gifts, so a filer whose federal return already excluded them
    # can differ when a ceiling binds. From 2026, the model excludes them
    # before the ceilings and the federal floor.
    def formula_2025(tax_unit, period):
        federal_deduction = tax_unit("charitable_deduction", period)
        credit = tax_unit("az_charitable_contributions_credit_for_payment_year", period)
        return max_(federal_deduction - credit, 0)

    def formula_2026(tax_unit, period):
        return tax_unit("az_charitable_deduction_excluding_credited_gifts", period)
