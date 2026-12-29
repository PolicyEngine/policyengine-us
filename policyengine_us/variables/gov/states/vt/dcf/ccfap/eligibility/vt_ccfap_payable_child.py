from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap.eligibility.vt_ccfap_meets_activity_test import (
    service_need,
)
from policyengine_us.variables.gov.states.vt.dcf.reach_up.income.vt_reach_up_student import (
    entered,
)


class vt_ccfap_payable_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Meets Vermont CCFAP child and asset tests for payment"
    reference = (
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=6",
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD.1105-Asset-Limit.pdf#page=2",
    )

    def formula(person, period):
        # Core pads omitted decisions with False. Only a reported denial binds.
        supplied = entered(person, "vt_ccfap_eligible_child", period)
        child = where(
            supplied,
            person("vt_ccfap_eligible_child", period),
            person("vt_ccfap_child_before_assets", period),
        )
        payable = child & person("vt_ccfap_asset_eligible_child", period)
        if period.start < (2009, 2, 9):
            return payable

        # Only split mixed service needs. The family test still handles
        # uniform outcomes and direct determinations remain authoritative.
        unit = person.spm_unit.reference_entity
        _, blocked = service_need(unit, period)
        if not np.any(blocked):
            return payable
        override = entered(unit, "vt_ccfap_eligible", period) | entered(
            unit, "vt_ccfap_meets_activity_test", period
        )
        return payable & (
            ~blocked
            | supplied
            | unit.project(override | unit("vt_ccfap_categorically_exempt", period))
        )
