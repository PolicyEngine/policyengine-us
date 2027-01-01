from policyengine_us.model_api import *


class ia_modified_income_worksheet_taxable_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa taxable income for the modified income worksheet"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.legis.iowa.gov/docs/code/422.7.pdf#page=1",
        "https://revenue.iowa.gov/media/2811/download?inline#page=11",
        "https://revenue.iowa.gov/media/4152/download?inline#page=9",
        "https://revenue.iowa.gov/media/4435/download?inline#page=9",
    )
    defined_for = "ia_income_tax_base_applies"

    def formula_2023(tax_unit, period, parameters):
        return add(
            tax_unit,
            period,
            ["taxable_income", "ia_taxable_income_modifications_consolidated"],
        )

    def formula_2024(tax_unit, period, parameters):
        federal_taxable_income = tax_unit("taxable_income", period)
        agi = tax_unit("adjusted_gross_income", period)
        federal_deductions = tax_unit("taxable_income_deductions", period)
        modifications = tax_unit("ia_taxable_income_modifications_consolidated", period)
        # Iowa line 2 uses the amount before the federal zero floor.
        line_2 = where(
            federal_taxable_income == 0,
            agi - federal_deductions,
            federal_taxable_income,
        )
        return line_2 + modifications
