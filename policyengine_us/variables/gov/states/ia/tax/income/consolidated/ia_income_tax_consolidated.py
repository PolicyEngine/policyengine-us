from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.tax.income._ia_separate_returns import (
    ia_separate_return_heads,
    ia_separate_return_total,
)


class ia_income_tax_consolidated(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa income tax for years on or after 2023"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenue.iowa.gov/media/2746/download?inline",
        "https://revenue.iowa.gov/media/4098/download?inline",
        "https://www.legis.iowa.gov/docs/code/422.7.pdf",
    )
    defined_for = StateCode.IA

    def formula(tax_unit, period, parameters):
        reg_tax = tax_unit("ia_regular_tax_consolidated", period)
        alt_tax_eligible = tax_unit("ia_alternate_tax_eligible", period)
        alt_tax = tax_unit("ia_alternate_tax_consolidated", period)
        paired_heads = ia_separate_return_heads(tax_unit, period, parameters)
        combined_regular_tax = ia_separate_return_total(tax_unit, paired_heads, reg_tax)
        combined_alternate_tax = ia_separate_return_total(
            tax_unit, paired_heads, alt_tax
        )
        both_eligible = (
            ia_separate_return_total(tax_unit, paired_heads, alt_tax_eligible) == 2
        )
        # The worksheet chooses one calculation for the two returns.
        use_alternate_tax = (
            both_eligible
            & (combined_alternate_tax > 0)
            & (combined_alternate_tax < combined_regular_tax)
        )
        smaller_tax = where(
            tax_unit.any(paired_heads),
            where(use_alternate_tax, alt_tax, reg_tax),
            min_(reg_tax, alt_tax),
        )
        return where(alt_tax_eligible, smaller_tax, reg_tax)
