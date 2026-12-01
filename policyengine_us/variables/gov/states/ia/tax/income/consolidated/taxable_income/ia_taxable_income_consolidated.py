from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.tax.income._ia_separate_returns import (
    ia_separate_return_heads,
)


class ia_taxable_income_consolidated(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa taxable income for years on or after 2023"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenue.iowa.gov/media/2746/download?inline",
        "https://www.legis.iowa.gov/docs/code/422.7.pdf",
        "https://revenue.iowa.gov/media/4152/download?inline#page=9",
        # PDF pages 9-10
        "https://revenue.iowa.gov/media/4435/download?inline#page=9",
    )
    defined_for = "ia_return_income_required"

    def formula(tax_unit, period, parameters):
        fed_taxable_income = tax_unit("taxable_income", period)
        modifications = tax_unit("ia_taxable_income_modifications_consolidated", period)
        paired = tax_unit.any(ia_separate_return_heads(tax_unit, period, parameters))
        taxable_income = fed_taxable_income + modifications
        return where(paired, taxable_income, max_(0, taxable_income))

    def formula_2024(tax_unit, period, parameters):
        fed_taxable_income = tax_unit("taxable_income", period)
        paired = tax_unit.any(ia_separate_return_heads(tax_unit, period, parameters))
        # Iowa line 2 restores negative federal taxable income for the combined test.
        agi = tax_unit("adjusted_gross_income", period)
        deductions = tax_unit("taxable_income_deductions", period)
        federal_line_2 = where(
            paired & (fed_taxable_income == 0),
            min_(0, agi - deductions),
            fed_taxable_income,
        )
        modifications = tax_unit("ia_taxable_income_modifications_consolidated", period)
        taxable_income = federal_line_2 + modifications
        return where(paired, taxable_income, max_(0, taxable_income))
