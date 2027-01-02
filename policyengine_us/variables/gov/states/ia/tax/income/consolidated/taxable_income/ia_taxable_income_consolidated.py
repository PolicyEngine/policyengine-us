from policyengine_us.model_api import *


def _federal_taxable_income_with_modifications(tax_unit, period):
    fed_taxable_income = tax_unit("taxable_income", period)
    modifications = tax_unit("ia_taxable_income_modifications_consolidated", period)
    # Modifications include additions and subtractions
    return max_(0, fed_taxable_income + modifications)


class ia_taxable_income_consolidated(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa taxable income for years on or after 2023"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenue.iowa.gov/media/2746/download?inline",
        "https://www.legis.iowa.gov/docs/code/422.7.pdf",
    )
    defined_for = "ia_income_tax_base_applies"

    def formula(tax_unit, period, parameters):
        return _federal_taxable_income_with_modifications(tax_unit, period)

    def formula_2024(tax_unit, period, parameters):
        taxable_income = _federal_taxable_income_with_modifications(tax_unit, period)
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        # Apply the rate schedule after the signed federal amount and Iowa
        # adjustments are combined for the separate-return comparison.
        line_4 = tax_unit("ia_modified_income_worksheet_taxable_income", period)
        return where(separate, max_(0, line_4), taxable_income)
