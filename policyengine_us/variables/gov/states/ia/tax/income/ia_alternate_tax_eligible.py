from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.tax.income._separate_filers import (
    separate_filer_carries_loss,
)


def _eligible_by_status_and_claim(tax_unit, period):
    filing_status = tax_unit("filing_status", period)
    nonsingle = filing_status != filing_status.possible_values.SINGLE
    disqualified = tax_unit("ia_claimed_filer_income_disqualified", period)
    return nonsingle & ~disqualified


class ia_alternate_tax_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Iowa alternate tax eligible"
    definition_period = YEAR
    reference = (
        "https://revenue.iowa.gov/sites/default/files/2022-01/IA1040%2841-001%29.pdf",
        "https://revenue.iowa.gov/media/2650/download?inline#page=53",
        "https://revenue.iowa.gov/sites/default/files/2023-01/2022IA1040%2841001%29.pdf",
        "https://revenue.iowa.gov/media/2721/download?inline#page=53",
        # PDF pages 1-2: 422.5(2)(b) alternate tax within the subsection whose
        # benefit a claimed dependent loses when the claimant's income is high.
        "https://www.legis.iowa.gov/docs/code/2024/422.5.pdf#page=1",
    )
    defined_for = "ia_income_tax_base_applies"

    def formula(tax_unit, period, parameters):
        return _eligible_by_status_and_claim(tax_unit, period)

    def formula_2023(tax_unit, period, parameters):
        eligible = _eligible_by_status_and_claim(tax_unit, period)
        # Iowa Code 422.5(2)(b) and (3)(b): an election by either spouse to
        # carry a net operating loss bars both separate returns.
        return eligible & ~separate_filer_carries_loss(tax_unit, period)
