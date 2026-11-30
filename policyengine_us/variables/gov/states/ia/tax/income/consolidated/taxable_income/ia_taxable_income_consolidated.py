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
    )
    defined_for = StateCode.IA

    def formula(tax_unit, period, parameters):
        fed_taxable_income = tax_unit("taxable_income", period)
        modifications = tax_unit("ia_taxable_income_modifications_consolidated", period)
        taxable_income = fed_taxable_income + modifications
        paired_heads = ia_separate_return_heads(tax_unit, period, parameters)
        # A spouse's negative line 4 must enter the combined income test.
        return where(
            tax_unit.any(paired_heads), taxable_income, max_(0, taxable_income)
        )
