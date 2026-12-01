from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.ccap.entry.co_ccap_is_in_entry_process import (
    co_ccap_review_flags,
)


class co_ccap_eligible(Variable):
    value_type = float
    entity = SPMUnit
    label = "Eligible for Colorado Child Care Assistance Program"
    reference = (
        # PDF pages 17, 19, 31
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=11042&fileName=8%20CCR%201403-1#page=17",
        # 8 CCR 1403-1 3.114(B)(1), PDF page 61
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=61",
    )
    definition_period = MONTH
    defined_for = StateCode.CO

    def formula(spm_unit, period, parameters):
        authorized_care = spm_unit.any(
            spm_unit.members("co_ccap_child_has_authorized_care", period)
        )
        in_entry_process, in_re_determination_process = co_ccap_review_flags(
            spm_unit, period, authorized_care
        )
        entry_eligible = spm_unit("co_ccap_entry_eligible", period)
        re_determination_eligible = spm_unit(
            "co_ccap_re_determination_eligible", period
        )

        ongoing = ~(in_entry_process | in_re_determination_process) & authorized_care
        return (
            (in_entry_process & entry_eligible)
            | (in_re_determination_process & re_determination_eligible)
            | ongoing
        )
