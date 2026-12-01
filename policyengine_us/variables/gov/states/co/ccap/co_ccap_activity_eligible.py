from policyengine_us.model_api import *


class co_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets the Colorado Child Care Assistance Program activity requirement"
    definition_period = MONTH
    defined_for = StateCode.CO
    reference = (
        # PDF pages 1-3, 11, 15, 17-21, 24-25, 30, 35, 37-40, 48
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12277&fileName=8%20CCR%201403-1#page=1",
        # PDF pages 2, 31, 33-37, 39-40, 47-49, 63, 68-72
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=2",
        # PDF pages 14-18
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=11042&fileName=8%20CCR%201403-1#page=14",
        "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-A/part-98/subpart-C/section-98.21#p-98.21(a)",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit.any(spm_unit.members("co_ccap_child_activity_eligible", period))
