from policyengine_us.model_api import *
from policyengine_us.tools.railroad_benefits import railroad_benefits_by_receipt_month


class co_ccap_countable_railroad_benefits(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    label = "Railroad benefits counted by Colorado CCAP"
    defined_for = StateCode.CO
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=11042&fileName=8%20CCR%201403-1#page=21",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=44",
    )

    def formula(spm_unit, period, parameters):
        recurring, average, received = railroad_benefits_by_receipt_month(
            spm_unit.members, period
        )
        # Use the more favorable income budget for the month being assessed.
        return spm_unit.sum(recurring) + min_(
            spm_unit.sum(average), spm_unit.sum(received)
        )
