from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.tax.income._separate_filers import (
    separate_filer_income_limits,
    separate_filers,
)


def _exempt_by_filing_status(tax_unit, period, parameters):
    filing_status = tax_unit("filing_status", period)
    is_single = filing_status == filing_status.possible_values.SINGLE
    p = parameters(period).gov.states.ia.tax.income.tax_exempt
    elderly_head = tax_unit("age_head", period) >= p.elderly_age
    elderly_spouse = tax_unit("age_spouse", period) >= p.elderly_age
    is_elderly = elderly_head | elderly_spouse
    pil = p.income_limit
    modified_income_limit = where(
        is_single,
        where(is_elderly, pil.single_elderly, pil.single_nonelderly),
        where(is_elderly, pil.other_elderly, pil.other_nonelderly),
    )
    exempt = tax_unit("ia_modified_income", period) <= modified_income_limit
    # Iowa Code 422.5 denies the exemption to a claimed dependent only
    # when the person claiming them has net income over the limit. The
    # instructions instead test the dependent's own income against
    # $5,000 and limit the exemption to filers not claimed on another
    # Iowa return; the statute governs.
    disqualified = tax_unit("ia_claimed_filer_income_disqualified", period)
    return exempt & ~disqualified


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
        # PDF pages 7-8: Iowa Admin. Code r. 701-301.5(11) and (13), which name
        # separate filers from February 14, 2024.
        "https://www.legis.iowa.gov/docs/iac/chapter/701.301.pdf#page=7",
    )
    defined_for = StateCode.IA

    def formula(tax_unit, period, parameters):
        return _exempt_by_filing_status(tax_unit, period, parameters)

    def formula_2023(tax_unit, period, parameters):
        exempt = _exempt_by_filing_status(tax_unit, period, parameters)
        separate, spouse = separate_filers(tax_unit, period)
        # Iowa Code 422.5(2)(a) and (3)(a) also bar the couple when either spouse
        # elects to carry a net operating loss.
        income, individual_limit, couple_qualifies = separate_filer_income_limits(
            tax_unit, period, parameters, spouse
        )
        disqualified = tax_unit("ia_claimed_filer_income_disqualified", period)
        separate_exempt = (
            couple_qualifies & (income <= individual_limit) & ~disqualified
        )
        return where(separate, separate_exempt, exempt)
