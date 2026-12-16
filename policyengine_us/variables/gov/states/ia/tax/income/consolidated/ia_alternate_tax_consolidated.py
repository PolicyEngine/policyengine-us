from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.tax.income._ia_separate_returns import (
    ia_files_separate_return,
    ia_separate_return_heads,
    ia_separate_return_total,
)


class ia_alternate_tax_consolidated(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa alternate tax for years on or after 2023"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenue.iowa.gov/media/2754/download?inline",
        "https://revenue.iowa.gov/media/4098/download?inline",
        "https://revenue.iowa.gov/media/4386/download?inline",
        "https://www.legis.iowa.gov/docs/code/2026/422.5.pdf#page=2",
    )
    defined_for = "ia_return_income_required"

    def formula(tax_unit, period, parameters):
        paired_heads = ia_separate_return_heads(tax_unit, period, parameters)
        modified_income = tax_unit("ia_modified_income", period)
        combined_modified_income = ia_separate_return_total(
            tax_unit, paired_heads, modified_income
        )
        p = parameters(period).gov.states.ia.tax.income.alternate_tax
        elderly = tax_unit("greater_age_head_spouse", period) >= p.elderly_age
        either_elderly = ia_separate_return_total(tax_unit, paired_heads, elderly) > 0
        deduction = where(either_elderly, p.deduction.elderly, p.deduction.nonelderly)
        alternate_tax = max_(0, combined_modified_income - deduction) * p.rate

        # Form 41-145 line 7 uses each spouse's line 1g, including add-backs.
        smaller_income = min_(
            modified_income, combined_modified_income - modified_income
        )
        smaller_share = np.divide(
            smaller_income,
            combined_modified_income,
            out=np.zeros_like(combined_modified_income),
            where=combined_modified_income > 0,
        )
        # Round to a tenth of a percent and give the other return the remainder.
        rounded_share = np.floor(smaller_share * 1_000 + 0.5 + 1e-9) / 1_000
        share = where(
            modified_income == smaller_income, rounded_share, 1 - rounded_share
        )
        separate = ia_files_separate_return(tax_unit, period, parameters)
        return where(
            tax_unit.any(paired_heads),
            alternate_tax * share,
            where(separate, 0, alternate_tax),
        )
