from policyengine_us.model_api import *


class co_ccap_after_school_subsidy(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Colorado Child Care Assistance Program payment for after-school care"
    documentation = (
        "The part of co_ccap_subsidy that pays for after-school care. Each "
        "child has one county rate and the family has one parent fee, whatever "
        "the kinds of care. The rule doesn't divide them between kinds of care, "
        "so the model assumes that both go to other child care first."
    )
    defined_for = "co_ccap_eligible"
    reference = (
        # 8 CCR 1403-1 3.124(K) and (L), PDF page 82: the parent fee pays the
        # first dollars of the month's care.
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=82",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        eligible_child = person("co_ccap_child_eligible", period)
        charges = max_(person("co_ccap_childcare_charges", period), 0)
        county_rate = person("co_ccap_maximum_monthly_payment", period)
        reimbursement = spm_unit.sum(min_(charges, county_rate) * eligible_child)
        parent_fee = spm_unit("co_ccap_capped_parent_fee", period)
        other_care_subsidy = max_(reimbursement - parent_fee, 0)
        return max_(spm_unit("co_ccap_subsidy", period) - other_care_subsidy, 0)
