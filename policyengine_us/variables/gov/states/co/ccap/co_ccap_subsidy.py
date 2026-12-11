from policyengine_us.model_api import *


class co_ccap_subsidy(Variable):
    value_type = float
    entity = SPMUnit
    label = "Colorado Child Care Assistance Program"
    unit = USD
    definition_period = MONTH
    defined_for = "co_ccap_eligible"
    # 8 CCR 1403-1 3.132(A), PDF page 69
    reference = "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12277&fileName=8%20CCR%201403-1#page=69"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        charges = add(
            person,
            period,
            ["pre_subsidy_childcare_expenses", "after_school_expenses"],
        )
        eligible_child = person("co_ccap_child_eligible", period)
        activity_eligible = person("co_ccap_child_activity_eligible", period)
        mixed_activity = spm_unit.any(activity_eligible) & spm_unit.any(
            eligible_child & ~activity_eligible
        )
        # Where the activity test splits coverage, pay only the passing
        # children's charges. Other units keep their reported total bill.
        expenses = spm_unit.sum(charges * (~mixed_activity | activity_eligible))
        parent_fee = spm_unit("co_ccap_parent_fee", period)
        return max_(expenses - parent_fee, 0)
