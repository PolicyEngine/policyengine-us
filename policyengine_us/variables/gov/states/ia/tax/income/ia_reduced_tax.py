from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.tax.income._ia_separate_returns import (
    ia_separate_return_heads,
    ia_separate_return_nol_election,
    ia_separate_return_total,
)


class ia_reduced_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa low-income tax reduction cap"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenue.iowa.gov/sites/default/files/2022-01/IA1040%2841-001%29.pdf",
        "https://revenue.iowa.gov/media/2650/download?inline#page=60",
        "https://revenue.iowa.gov/sites/default/files/2023-01/2022IA1040%2841001%29.pdf",
        "https://revenue.iowa.gov/media/2721/download?inline#page=60",
        "https://revenue.iowa.gov/media/4152/download?inline#page=18",
        "https://revenue.iowa.gov/media/4435/download?inline#page=18",
        "https://www.legis.iowa.gov/docs/code/2022/422.5.pdf#page=3",
        # PDF pages 1-2
        "https://www.legis.iowa.gov/docs/code/2024/422.5.pdf#page=1",
    )
    defined_for = StateCode.IA

    def formula(tax_unit, period, parameters):
        income = parameters(period).gov.states.ia.tax.income
        p = income.tax_reduction
        paired_heads = ia_separate_return_heads(tax_unit, period, parameters)
        elderly = tax_unit("age_head", period) >= p.elderly_age
        either_elderly = ia_separate_return_total(tax_unit, paired_heads, elderly) > 0
        individual_limit = where(
            either_elderly, p.threshold.elderly, p.threshold.nonelderly
        )
        modified_income = tax_unit("ia_modified_income", period)
        amount = max_(0, modified_income - individual_limit)

        # Iowa Code 422.5 protects each separate filer's individual limit
        # when the spouses meet the combined limit and neither carries a loss.
        limits = income.tax_exempt.income_limit
        combined_limit = where(
            either_elderly, limits.other_elderly, limits.other_nonelderly
        )
        combined_income = ia_separate_return_total(
            tax_unit, paired_heads, modified_income
        )
        carries_loss = ia_separate_return_nol_election(tax_unit, period, paired_heads)
        eligible_pair = (
            tax_unit.any(paired_heads)
            & (combined_income <= combined_limit)
            & ~carries_loss
        )
        filing_status = tax_unit("filing_status", period)
        is_single = filing_status == filing_status.possible_values.SINGLE
        disqualified = tax_unit("ia_claimed_filer_income_disqualified", period)
        return where((is_single | eligible_pair) & ~disqualified, amount, np.inf)
