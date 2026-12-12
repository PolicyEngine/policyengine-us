from policyengine_us.model_api import *


class co_ccap_subsidy(Variable):
    value_type = float
    entity = SPMUnit
    label = "Colorado Child Care Assistance Program"
    unit = USD
    definition_period = MONTH
    defined_for = "co_ccap_eligible"
    reference = (
        # 8 CCR 1403-1 3.111(F) and 3.132(A), PDF pages 35 and 125
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=35",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        child_expenses = add(
            person,
            period,
            ["pre_subsidy_childcare_expenses", "after_school_expenses"],
        )
        eligible = person("co_ccap_child_eligible", period)
        expenses = spm_unit.sum(where(eligible, child_expenses, 0))
        parent_fee = spm_unit("co_ccap_parent_fee", period)
        return max_(expenses - parent_fee, 0)
