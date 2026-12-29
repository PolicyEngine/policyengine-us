from policyengine_us.model_api import *


class vt_reach_up_receives_parent_share(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Receives a Vermont Reach Up parent share payment this month"
    documentation = (
        "Enter vt_reach_up_parent_share_status instead of this variable. An entry "
        "here sets every other home in the simulation without one to false."
    )
    definition_period = MONTH
    defined_for = "vt_reach_up_eligible"
    reference = (
        # Rule 2232.1(b), Rule 2242(b) and Rule 2250.2(a).
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=45",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=56",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=69",
    )

    def formula(spm_unit, period, parameters):
        # Families must assign their child support to the state. The state pays
        # them the part above the monthly disregard as a parent share.
        p = parameters(period).gov.states.vt.dcf.reach_up.income.deductions
        child_support = add(spm_unit, period, ["child_support_received"])
        status = spm_unit("vt_reach_up_parent_share_status", period)
        types = status.possible_values
        return where(
            status == types.NOT_STATED,
            child_support > p.child_support,
            status == types.RECEIVES,
        )
