from policyengine_us.model_api import *
from policyengine_us.tools.general import get_claim_of_right_branch


class income_tax_if_claiming_claim_of_right_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal income tax under section 1341(a)(4)"
    unit = USD
    documentation = (
        "Federal income tax computed with a deduction for the repayment of "
        "claim of right income (section 1341(a)(4))."
    )
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapQ-partV-sec1341.htm"

    def formula(tax_unit, period, parameters):
        branch = get_claim_of_right_branch(tax_unit, period, False)
        return branch.calculate("income_tax", period)
