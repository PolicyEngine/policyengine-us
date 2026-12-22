from policyengine_us.model_api import *


class co_ccap_subsidy(Variable):
    value_type = float
    entity = SPMUnit
    label = "Colorado Child Care Assistance Program"
    unit = USD
    definition_period = MONTH
    defined_for = "co_ccap_eligible"
    reference = (
        # 8 CCR 1403-1 3.103(UU), 3.111(F), 3.114(B)(1), 3.124(K)-(L), 3.125(FFF), 3.132(A), (D)-(E)
        # PDF pages 9-10, 35, 61, 82, 101, 125-126
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=9",
    )

    def formula(spm_unit, period, parameters):
        # The county pays the lesser of each eligible child's charges and the
        # county rate for that child's care (3.125(FFF), 3.130), less the
        # parent fee, which pays the first dollars (3.124(K)) and never
        # exceeds the reimbursement (3.124(L)). The eligibility proxy covers
        # age, custody, care needs and active authorization. Colorado also
        # requires citizenship or legal residence.
        reimbursement = spm_unit("co_ccap_reimbursement", period)
        parent_fee = spm_unit("co_ccap_capped_parent_fee", period)
        return max_(reimbursement - parent_fee, 0)
