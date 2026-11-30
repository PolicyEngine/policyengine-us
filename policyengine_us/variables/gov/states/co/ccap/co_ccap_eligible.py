from policyengine_us.model_api import *


class co_ccap_eligible(Variable):
    value_type = float
    entity = SPMUnit
    label = "Eligible for Colorado Child Care Assistance Program"
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=11042&fileName=8%20CCR%201403-1#page=17",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=11042&fileName=8%20CCR%201403-1#page=19",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=11042&fileName=8%20CCR%201403-1#page=31",
        # 8 CCR 1403-1 3.114(B)(1), PDF page 61
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=61",
    )
    definition_period = MONTH
    defined_for = StateCode.CO

    def formula(spm_unit, period, parameters):
        in_entry_process = spm_unit("co_ccap_is_in_entry_process", period)
        entry_eligible = spm_unit("co_ccap_entry_eligible", period)
        in_re_determination_process = spm_unit(
            "co_ccap_is_in_re_determination_process", period
        )
        re_determination_eligible = spm_unit(
            "co_ccap_re_determination_eligible", period
        )

        authorized_care = spm_unit.any(
            spm_unit.members("co_ccap_child_has_authorized_care", period)
        )
        ongoing = ~(in_entry_process | in_re_determination_process) & authorized_care
        return (
            (in_entry_process & entry_eligible)
            | (in_re_determination_process & re_determination_eligible)
            | ongoing
        )
