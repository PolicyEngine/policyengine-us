from policyengine_us.model_api import *


class vt_ccfap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    defined_for = "vt_ccfap_eligible"
    label = "Vermont Child Care Financial Assistance Program benefit"
    reference = (
        # PDF page 13 covers actual attendance and page 17 the family's remaining fee.
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=13",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=17",
        # PDF pages 1, 6 and 11 cover the effective date, coded days and
        # payment for weeks of submitted attendance.
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/Act76/Memo-Act-76-CCFAP-Rule-Revision.pdf#page=1",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/Act76/Memo-Act-76-CCFAP-Rule-Revision.pdf#page=6",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/Act76/Memo-Act-76-CCFAP-Rule-Revision.pdf#page=11",
        "https://legislature.vermont.gov/statutes/section/33/035/03512",
        "https://legislature.vermont.gov/statutes/section/33/035/03514",
    )

    def formula(spm_unit, period, parameters):
        rates = add(spm_unit, period, ["vt_ccfap_child_rate"])
        family_share = spm_unit("vt_ccfap_family_share", period)
        return max_(rates - family_share, 0)
