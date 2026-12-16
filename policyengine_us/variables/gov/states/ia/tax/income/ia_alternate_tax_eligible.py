from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.tax.income._ia_separate_returns import (
    ia_files_separate_return,
    ia_separate_return_heads,
    ia_separate_return_nol_election,
)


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
        "https://revenue.iowa.gov/media/4098/download?inline#page=1",
    )
    defined_for = "ia_return_income_required"

    def formula(tax_unit, period, parameters):
        filing_status = tax_unit("filing_status", period)
        nonsingle = filing_status != filing_status.possible_values.SINGLE
        disqualified = tax_unit("ia_claimed_filer_income_disqualified", period)
        separate = ia_files_separate_return(tax_unit, period, parameters)
        paired_heads = ia_separate_return_heads(tax_unit, period, parameters)
        carries_loss = ia_separate_return_nol_election(tax_unit, period, paired_heads)
        # Separate filers must report both spouses' income to use the worksheet.
        eligible_separate = tax_unit.any(paired_heads) & ~carries_loss
        return nonsingle & ~disqualified & (~separate | eligible_separate)
