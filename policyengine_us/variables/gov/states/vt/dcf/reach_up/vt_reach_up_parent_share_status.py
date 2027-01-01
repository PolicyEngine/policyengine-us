from policyengine_core.holders.helpers import get_input_branch, get_stored_input

from policyengine_us.model_api import *


class VTReachUpParentShareStatus(Enum):
    NOT_STATED = "Not stated"
    RECEIVES = "Receives a parent share"
    DOES_NOT_RECEIVE = "Doesn't receive a parent share"


class vt_reach_up_parent_share_status(Variable):
    value_type = Enum
    possible_values = VTReachUpParentShareStatus
    default_value = VTReachUpParentShareStatus.NOT_STATED
    entity = SPMUnit
    label = "Vermont Reach Up parent share in the month"
    documentation = (
        "Whether the state pays the family a parent share in the month, the part "
        "above the disregard of the child support it collects. If not stated, "
        "the program compares a twelfth of the year's child support with the "
        "disregard. With no yearly entry or with a yearly RECEIVES or "
        "DOES_NOT_RECEIVE, a stated month applies only to that month. With "
        "a yearly NOT_STATED, it applies until the next stated month or "
        "year end. If payments start or stop, enter all twelve months. "
        "These answers do not change the amount of support."
    )
    definition_period = MONTH
    defined_for = StateCode.VT
    reference = (
        # Rule 2242(b) and Rule 2250.2(a).
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=56",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=69",
    )

    def set_input(holder, period, array):
        yearly = holder._to_array(array)
        unanswered = yearly == VTReachUpParentShareStatus.NOT_STATED
        current = yearly.copy()
        branch = get_input_branch(holder)
        for month in period.get_subperiods(MONTH):
            monthly = get_stored_input(holder, month, branch)
            answer = yearly.copy()
            if monthly is not None:
                stated = monthly != VTReachUpParentShareStatus.NOT_STATED
                current[stated] = monthly[stated]
                answer[stated] = monthly[stated]
            answer[unanswered] = current[unanswered]
            holder._set(month, answer, branch)

    # Read the requested month without carrying a previous answer forward.
    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)
