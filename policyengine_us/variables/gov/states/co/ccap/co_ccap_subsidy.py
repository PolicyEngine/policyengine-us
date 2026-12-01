from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.ccap.co_ccap_childcare_charges import (
    co_ccap_eligible_charges,
)


class co_ccap_subsidy(Variable):
    value_type = float
    entity = SPMUnit
    label = "Colorado Child Care Assistance Program"
    unit = USD
    definition_period = MONTH
    defined_for = "co_ccap_eligible"
    reference = (
        # 8 CCR 1403-1 3.103(UU), 3.111(F), 3.114(B)(1), 3.124(K)-(L), 3.132(A), (D)-(E)
        # PDF pages 9-10, 35, 61, 82, 125-126
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=9",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        # The eligibility proxy covers age, custody, care needs and active
        # authorization. Colorado also requires citizenship or legal residence.
        childcare = person("co_ccap_childcare_charges", period)
        expenses = spm_unit.sum(co_ccap_eligible_charges(person, period, childcare))
        parent_fee = spm_unit("co_ccap_parent_fee", period)
        return max_(expenses - parent_fee, 0)
