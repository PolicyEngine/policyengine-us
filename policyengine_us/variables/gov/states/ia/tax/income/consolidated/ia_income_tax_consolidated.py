from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.tax.income._separate_filers import (
    separate_filers,
)


class ia_income_tax_consolidated(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa income tax for years on or after 2023"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenue.iowa.gov/media/2746/download?inline",
        "https://www.legis.iowa.gov/docs/code/422.7.pdf",
        "https://revenue.iowa.gov/media/4435/download?inline#page=13",
    )
    defined_for = StateCode.IA

    def formula(tax_unit, period, parameters):
        reg_tax = tax_unit("ia_regular_tax_consolidated", period)
        alt_tax_eligible = tax_unit("ia_alternate_tax_eligible", period)
        alt_tax = tax_unit("ia_alternate_tax_consolidated", period)
        smaller_tax = min_(reg_tax, alt_tax)
        tax = where(alt_tax_eligible, smaller_tax, reg_tax)

        separate, spouse = separate_filers(tax_unit, period)
        combined_alt_tax = alt_tax + alt_tax[spouse]
        combined_reg_tax = reg_tax + reg_tax[spouse]
        use_alternate = (
            alt_tax_eligible
            & alt_tax_eligible[spouse]
            & (spouse != np.arange(tax_unit.count))
            & (combined_alt_tax > 0)
            & (combined_alt_tax < combined_reg_tax)
        )
        return where(separate, where(use_alternate, alt_tax, reg_tax), tax)
