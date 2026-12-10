from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.tax.income._ia_separate_returns import (
    ia_files_separate_return,
    ia_separate_return_heads,
    ia_separate_return_nol_election,
    ia_separate_return_total,
)


class ia_is_tax_exempt(Variable):
    value_type = bool
    entity = TaxUnit
    label = "whether or not exempt from Iowa income tax because of low income"
    definition_period = YEAR
    reference = (
        "https://revenue.iowa.gov/sites/default/files/2022-01/IA1040%2841-001%29.pdf",
        "https://revenue.iowa.gov/media/2650/download?inline#page=38",
        "https://revenue.iowa.gov/sites/default/files/2023-01/2022IA1040%2841001%29.pdf",
        "https://revenue.iowa.gov/media/2721/download?inline#page=37",
        "https://revenue.iowa.gov/media/2811/download?inline#page=12",
        "https://revenue.iowa.gov/media/4152/download?inline#page=10",
        "https://revenue.iowa.gov/media/4435/download?inline#page=11",
        # PDF pages 7-8: Iowa Code 422.5(2)(a) and (3)(a).
        "https://www.legis.iowa.gov/docs/code/2026/422.pdf#page=7",
        # 422.5(3)(a) before the 2023 renumbering.
        "https://www.legis.iowa.gov/docs/code/2022/422.5.pdf#page=3",
    )
    defined_for = StateCode.IA

    def formula(tax_unit, period, parameters):
        filing_status = tax_unit("filing_status", period)
        is_single = filing_status == filing_status.possible_values.SINGLE
        income = parameters(period).gov.states.ia.tax.income
        p = income.tax_exempt
        paired_heads = ia_separate_return_heads(tax_unit, period, parameters)
        paired = tax_unit.any(paired_heads)
        is_elderly = (tax_unit("age_head", period) >= p.elderly_age) | (
            tax_unit("age_spouse", period) >= p.elderly_age
        )
        either_elderly = (
            ia_separate_return_total(tax_unit, paired_heads, is_elderly) > 0
        )
        pil = p.income_limit
        individual_limit = where(
            either_elderly, pil.single_elderly, pil.single_nonelderly
        )
        combined_limit = where(either_elderly, pil.other_elderly, pil.other_nonelderly)
        modified_income = tax_unit("ia_modified_income", period)
        combined_income = ia_separate_return_total(
            tax_unit, paired_heads, modified_income
        )
        # Separate returns must meet both limits under Iowa Code 422.5(2)-(3).
        separate = ia_files_separate_return(tax_unit, period, parameters)
        modified_income_limit = where(
            is_single | separate, individual_limit, combined_limit
        )
        carries_loss = ia_separate_return_nol_election(tax_unit, period, paired_heads)
        exempt = (modified_income <= modified_income_limit) & (
            ~paired | ((combined_income <= combined_limit) & ~carries_loss)
        )
        # Iowa Code 422.5 denies the exemption to a claimed dependent only
        # when the person claiming them has net income over the limit. The
        # instructions instead test the dependent's own income against
        # $5,000 and limit the exemption to filers not claimed on another
        # Iowa return; the statute governs.
        disqualified = tax_unit("ia_claimed_filer_income_disqualified", period)
        return exempt & ~disqualified
