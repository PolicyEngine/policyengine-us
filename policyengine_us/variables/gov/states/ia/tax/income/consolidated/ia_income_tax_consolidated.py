from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.tax.income._separate_filers import (
    separate_filer_spouse_income,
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
        paired = spouse != np.arange(tax_unit.count)
        spouse_income = separate_filer_spouse_income(tax_unit, period, spouse)
        reported = np.isfinite(spouse_income)
        # A spouse with no return in the model brings income but no regular tax.
        # Their share of the alternate tax follows the income ratio.
        income = tax_unit("ia_modified_income", period)
        spouse_ratio = where(reported, spouse_income, 0) / where(income == 0, 1, income)
        spouse_alt_tax = where(paired, alt_tax[spouse], alt_tax * spouse_ratio)
        spouse_reg_tax = where(paired, reg_tax[spouse], 0)
        combined_alt_tax = alt_tax + spouse_alt_tax
        combined_reg_tax = reg_tax + spouse_reg_tax
        use_alternate = (
            alt_tax_eligible
            & alt_tax_eligible[spouse]
            & reported
            & (combined_alt_tax > 0)
            & (combined_alt_tax < combined_reg_tax)
            # A spouse's loss can lift the filer's share above the couple's tax. No
            # return in the model takes the rest, so compare the share too.
            & (paired | (alt_tax < reg_tax))
        )
        return where(separate, where(use_alternate, alt_tax, reg_tax), tax)
